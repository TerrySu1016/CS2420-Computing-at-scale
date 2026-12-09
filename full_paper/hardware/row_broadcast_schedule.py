"""Register-transfer model of independent selectors with clustered forwarding."""
import math
import numpy as np
from hardware.aperiodic_schedule import schedule


def execute(packed,selections,groups,inputs,bandwidth,cluster,incoming_sums=None):
    packed=np.asarray(packed,dtype=np.float64);inputs=np.asarray(inputs,dtype=np.float64)
    rows,cols=packed.shape;tokens=len(inputs);stages=math.ceil(rows/cluster)
    assert cluster>=1 and selections.shape==packed.shape and len(groups)==cols
    incoming_sums=np.zeros((tokens,rows)) if incoming_sums is None else np.asarray(incoming_sums,dtype=np.float64)
    assert incoming_sums.shape==(tokens,rows)
    plan=schedule([len(g) for g in groups],stages,tokens,bandwidth)
    lookup={t:i for i,t in enumerate(plan['issue_cycles'])};alpha=max(map(len,groups))
    lanes=np.zeros((stages,cols,alpha));labels=np.full((stages,cols),-1,dtype=int)
    sums=np.zeros((rows,cols));sum_labels=np.full((rows,cols),-1,dtype=int)
    output=np.full((tokens,rows),np.nan);macs=peak=peak_outputs=0
    row_stages=np.arange(rows)//cluster
    for cycle in range(plan['compute_cycles']):
        received=np.zeros_like(lanes);ids=np.full_like(labels,-1)
        received[1:]=lanes[:-1];ids[1:]=labels[:-1];reads=0
        for c,group in enumerate(groups):
            token=lookup.get(cycle-c)
            if token is not None:
                received[0,c,:len(group)]=inputs[token,group];ids[0,c]=token;reads+=len(group)
        assert reads<=bandwidth;peak=max(peak,reads)
        row_ids=ids[row_stages];active=row_ids>=0
        left=np.zeros_like(sums);left_ids=np.full_like(sum_labels,-1)
        left[:,1:]=sums[:,:-1];left_ids[:,1:]=sum_labels[:,:-1]
        left_ids[:,0]=row_ids[:,0]
        for r in np.flatnonzero(active[:,0]):left[r,0]=incoming_sums[row_ids[r,0],r]
        assert np.array_equal(left_ids,row_ids),'Clustered activation/partial-sum misalignment'
        chosen=np.take_along_axis(received[row_stages],selections[...,None],axis=2)[...,0]
        new=np.where(active,left+packed*chosen,0.)
        for r in np.flatnonzero(active[:,-1]):
            token=row_ids[r,-1];assert np.isnan(output[token,r]);output[token,r]=new[r,-1]
        peak_outputs=max(peak_outputs,int(active[:,-1].sum()));macs+=int(active.sum())
        lanes,labels,sums,sum_labels=received,ids,new,row_ids.copy()
    assert np.isfinite(output).all() and macs==tokens*rows*cols
    assert peak==plan['peak_input_words_per_cycle']
    return output,{**plan,'row_pipeline_stages':stages,'multiply_accumulates':macs,
        'peak_output_words_per_cycle':peak_outputs,'token_alignment_verified':True}
