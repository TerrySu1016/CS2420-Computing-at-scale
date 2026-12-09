"""Greedy feasible wavefront starts with a periodic fallback and metadata charge."""
import math
import numpy as np
from hardware.weight_stationary_schedule import schedule_cost,input_calendar

def explicit_calendar(arities,starts):
    arities=np.asarray(arities,dtype=np.int64)
    assert len(starts)>=1 and starts[0]>=0 and all(a<b for a,b in zip(starts,starts[1:]))
    demand=np.zeros(starts[-1]+len(arities),dtype=np.int64)
    for t in starts:demand[t:t+len(arities)]+=arities
    return demand

def greedy_starts(arities,tokens,bandwidth):
    arities=np.asarray(arities,dtype=np.int64)
    if tokens<1 or len(arities)<1 or np.any(arities<1) or max(arities)>bandwidth:
        raise ValueError('Invalid schedule shape or port limit')
    # Nonoverlapping starts are always feasible; this also bounds the buffer.
    demand=np.zeros(tokens*len(arities),dtype=np.int64);starts=[];candidate=0
    for _ in range(tokens):
        while np.any(demand[candidate:candidate+len(arities)]+arities>bandwidth):candidate+=1
        starts.append(candidate);demand[candidate:candidate+len(arities)]+=arities;candidate+=1
    return starts

def schedule(arities,rows,tokens,bandwidth,metadata_port=128):
    old=schedule_cost(arities,rows,tokens,bandwidth)
    periodic=[i*old['initiation_interval'] for i in range(tokens)]
    greedy=greedy_starts(arities,tokens,bandwidth)
    cycles=greedy[-1]+rows+len(arities)-1
    bits=greedy[-1]+1;words=math.ceil(bits/16);preload=math.ceil(words/metadata_port)
    # A periodic candidate is already implementable by the old counter logic.
    if len(greedy)<=2 or len(set(np.diff(greedy)))<=1:bits=words=preload=0
    use_greedy=cycles+preload<old['compute_cycles']
    starts=greedy if use_greedy else periodic
    demand=explicit_calendar(arities,starts)
    assert demand.max()<=bandwidth and int(demand.sum())==tokens*sum(arities)
    return {'issue_cycles':starts,'issue_policy':'greedy' if use_greedy else 'periodic',
        'compute_cycles':starts[-1]+rows+len(arities)-1,
        'calendar_bits':bits if use_greedy else 0,'calendar_words':words if use_greedy else 0,
        'calendar_preload_cycles':preload if use_greedy else 0,
        'periodic_compute_cycles':old['compute_cycles'],
        'peak_input_words_per_cycle':int(demand.max()),'activation_words':int(demand.sum()),
        'required_internal_candidate_lanes':sum(arities)}

def execute(packed,selections,groups,inputs,bandwidth):
    packed=np.asarray(packed,dtype=np.float64);inputs=np.asarray(inputs,dtype=np.float64)
    rows,cols=packed.shape;tokens=len(inputs)
    cost=schedule([len(g) for g in groups],rows,tokens,bandwidth)
    lookup={t:i for i,t in enumerate(cost['issue_cycles'])};alpha=max(map(len,groups))
    lanes=np.zeros((rows,cols,alpha));labels=np.full((rows,cols),-1,dtype=int)
    sums=np.zeros((rows,cols));sum_labels=np.full((rows,cols),-1,dtype=int)
    output=np.full((tokens,rows),np.nan);macs=0;peak=0
    for cycle in range(cost['compute_cycles']):
        incoming=np.zeros_like(lanes);ids=np.full_like(labels,-1)
        incoming[1:]=lanes[:-1];ids[1:]=labels[:-1];reads=0
        for c,group in enumerate(groups):
            token=lookup.get(cycle-c)
            if token is not None:
                incoming[0,c,:len(group)]=inputs[token,group];ids[0,c]=token;reads+=len(group)
        assert reads<=bandwidth;peak=max(peak,reads)
        left=np.zeros_like(sums);left_ids=np.full_like(sum_labels,-1)
        left[:,1:]=sums[:,:-1];left_ids[:,1:]=sum_labels[:,:-1];left_ids[:,0]=ids[:,0]
        assert np.array_equal(ids,left_ids),'Token alignment failure'
        active=ids>=0;chosen=np.take_along_axis(incoming,selections[...,None],axis=2)[...,0]
        new=np.where(active,left+packed*chosen,0.)
        for r in np.flatnonzero(active[:,-1]):
            token=ids[r,-1];assert np.isnan(output[token,r]);output[token,r]=new[r,-1]
        macs+=int(active.sum());lanes,labels,sums,sum_labels=incoming,ids,new,ids.copy()
    assert np.isfinite(output).all() and macs==tokens*rows*cols and peak==cost['peak_input_words_per_cycle']
    return output,{**cost,'token_alignment_verified':True,'multiply_accumulates':macs}
