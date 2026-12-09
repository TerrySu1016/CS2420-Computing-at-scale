"""Conditional linear-operator cycle accounting across OPT and gated Qwen."""
from collections import Counter
from functools import lru_cache
import math
import numpy as np
from hardware.cc_systolic_replay import periodic_cost
from hardware.lm_cc_systolic import dense_cost


@lru_cache(maxsize=256)
def packed_cost(rows,inputs,width,tokens,config):
    if width not in (4,8) or inputs%width or config.columns<width-1:
        raise ValueError('Unsupported one-deletion grouping')
    group_capacity=config.columns//(width-1)
    totals=Counter()
    for first in range(0,inputs//width,group_capacity):
        count=min(group_capacity,inputs//width-first)
        active=(width-1)*count
        timing=periodic_cost((2,)*active+(0,)*(config.columns-active),tokens,config)
        slots=config.rows*config.columns
        metadata=slots+2*config.columns+width*count*max(1,(inputs-1).bit_length())
        transport=math.ceil((slots*config.value_bits+metadata)/(config.load_words*config.value_bits))
        row_tiles=math.ceil(rows/config.rows)
        values=dict(tile_count=1,compute_cycles=timing['compute_cycles'],transport_cycles=transport,
                    install_cycles=config.rows,cold_cycles=transport+config.rows+timing['compute_cycles'],
                    weight_payload_bits=slots*config.value_bits,metadata_bits=metadata,
                    activation_words=timing['activation_words'],
                    partial_read_words=timing['partial_read_words'],
                    partial_write_words=timing['partial_write_words'],issued_pe_slots=tokens*slots)
        for key,value in values.items():totals[key]+=row_tiles*value
    totals['useful_macs']=tokens*rows*inputs*(width-1)//width
    return dict(totals)


def architecture(record):
    m=record['model']
    h,f,n=m['hidden_size'],m['intermediate_size'],m['layers']
    if m['family'] not in ('opt','qwen2') or h%m['attention_heads']:
        raise ValueError('Unsupported architecture')
    # Historical Qwen catalog entries contained a stale gated=false field.
    # Use the actual architecture family, with an exact linear inventory check.
    producers=2 if m['family']=='qwen2' else 1
    kv=h*m['kv_heads']//m['attention_heads']
    attention=2*h*h+2*kv*h
    count=record['dense_linear_macs_per_token_including_head']
    head=count-n*(attention+(producers+1)*h*f)
    if head<=0 or head%h:raise ValueError('Linear inventory cannot be reconciled')
    return dict(hidden=h,intermediate=f,layers=n,producers=producers,kv=kv,vocabulary=head//h)


def endpoint_cost(record,method,tokens,config):
    a=architecture(record)
    h,f,n=a['hidden'],a['intermediate'],a['layers']
    totals,components=Counter(),{}
    def add(name,entry,copies=1):
        target=components.setdefault(name,Counter())
        for key,value in entry.items():
            if isinstance(value,int) and not key.startswith(('logical_','physical_')):
                target[key]+=copies*value;totals[key]+=copies*value
    add('attention_q_out',dense_cost(h,h,tokens,config),2*n)
    add('attention_k_v',dense_cost(a['kv'],h,tokens,config),2*n)
    add('vocabulary_head',dense_cost(a['vocabulary'],h,tokens,config))
    details=record['methods'][method]['layers'] if method!='dense' else [None]*n
    if len(details)!=n:raise ValueError('Incomplete layer records')
    for index,d in enumerate(details):
        retained=f
        channel=d is not None and 'removed_columns' in d and 'candidate_blocks' not in d
        if d is not None and (d['shape']!=[h,f] or d['index']!=index):
            raise ValueError('Projection metadata mismatch')
        if channel:
            removed=d['removed_columns'];retained=d['retained_per_row']
            if len(set(removed))!=f-retained or min(removed)<0 or max(removed)>=f:
                raise ValueError('Invalid channel indices')
        add('ffn_producers',dense_cost(retained,h,tokens,config),a['producers'])
        if d is not None and not channel:
            groups=np.asarray(d['candidate_blocks'])
            width=d['width']
            if (groups.shape!=(f//width,width) or d['retained_per_row']!=f*(width-1)//width or
                    not np.array_equal(np.sort(groups.ravel()),np.arange(f))):
                raise ValueError('Invalid learned grouping')
            add('ffn_output',packed_cost(h,f,width,tokens,config))
        else:add('ffn_output',dense_cost(h,retained,tokens,config))
    expected=tokens*record['dense_linear_macs_per_token_including_head']
    if method!='dense':
        expected-=tokens*sum(h*(f-d['retained_per_row'])*(a['producers']+1 if 'removed_columns' in d and 'candidate_blocks' not in d else 1) for d in details)
    if totals['useful_macs']!=expected:raise AssertionError('MAC accounting mismatch')
    return dict(totals,architecture=a,components={k:dict(v) for k,v in components.items()})
