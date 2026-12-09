"""Explicit input calendars for the shared candidate feeder; no SRAM model."""
from collections import Counter
from functools import lru_cache
import math
import numpy as np
from hardware.weight_stationary_schedule import input_calendar
from hardware.scale_cc_systolic import packed_cost


@lru_cache(maxsize=4096)
def shared_timing(groups, width, tokens, config):
    if width not in (4,8) or not 1<=groups<=config.columns//(width-1) or tokens<1:
        raise ValueError('Invalid shared group schedule')
    arities=[0]*config.columns
    for g in range(groups): arities[g*(width-1)]=width
    if config.input_words<width: raise ValueError('Group exceeds read interface')
    for ii in range(1,max(config.rows,config.columns)+1):
        reads=input_calendar(arities,tokens,ii)
        partials=input_calendar([1]*config.rows,tokens,ii)
        if reads.max()<=config.input_words and partials.max()<=config.partial_words: break
    else: raise RuntimeError('No periodic schedule')
    return dict(initiation_interval=ii,compute_cycles=(tokens-1)*ii+config.rows+config.columns-1,
        activation_words=int(reads.sum()),peak_input_words=int(reads.max()),
        partial_read_words=int(partials.sum()),partial_write_words=int(partials.sum()))


@lru_cache(maxsize=512)
def shared_packed_cost(rows,inputs,width,tokens,config):
    # Reuse exactly the old packing/loading/metadata accounting. Only change
    # candidate read scheduling; pipeline storage is reported separately.
    original=packed_cost(rows,inputs,width,tokens,config)
    result=original.copy();compute=reads=0
    capacity=config.columns//(width-1);row_tiles=math.ceil(rows/config.rows)
    for start in range(0,inputs//width,capacity):
        groups=min(capacity,inputs//width-start)
        timing=shared_timing(groups,width,tokens,config)
        compute+=row_tiles*timing['compute_cycles'];reads+=row_tiles*timing['activation_words']
    result['cold_cycles']+=compute-result['compute_cycles']
    result.update(compute_cycles=compute,activation_words=reads)
    return result


def feeder_register_bits(columns,width,value_bits=16):
    groups=columns//(width-1);active=groups*(width-1)
    # j cycles of pair-data + valid per lane; valid-only padded columns.
    data_and_valid=groups*sum(j*(2*value_bits+1) for j in range(width-1))
    padding=sum(width-1+j-active for j in range(active,columns))
    return data_and_valid+padding


def shared_trace(weight,selections,groups,inputs,initial_bits,width,interval=1):
    """Feed each group once; use the independent FMA oracle for exact outputs."""
    from hardware.cc_systolic_replay import rtl_case
    rows,cols=weight.shape;groups=np.asarray(groups,dtype=int)
    if groups.shape!=(cols//(width-1),width):raise ValueError('Wrong group shape')
    pairs=[list(g[j:j+2]) for g in groups for j in range(width-1)]
    active=len(pairs);x=np.concatenate([inputs,np.zeros((len(inputs),1),dtype=np.float16)],axis=1)
    pairs.extend([[x.shape[1]-1]]*(cols-active))
    if np.any(weight[:,active:]!=0):raise ValueError('Padding must be zero')
    lines,expected,meta=rtl_case(weight,selections,pairs,x,initial_bits,interval,alpha=2)
    words=np.asarray(inputs,dtype=np.float16).view(np.uint16)
    traces=[];external=0
    for index,line in enumerate(lines):
        values=[int(v,16) for v in line.split()];valid=payload=0
        if index>=1+rows:
            cycle=index-1-rows
            for g,group in enumerate(groups):
                age=cycle-g*(width-1)
                if age>=0 and age%interval==0 and age//interval<len(inputs):
                    valid|=1<<g;external+=width
                    for j,original in enumerate(group):
                        payload|=int(words[age//interval,original])<<((g*width+j)*16)
        traces.append(' '.join(format(v,'x') for v in [*values[:4],valid,payload,*values[4:]]))
    return traces,expected,dict(meta,width=width,external_words=external,
        checked_candidate_words=len(inputs)*cols*2,groups=len(groups))
