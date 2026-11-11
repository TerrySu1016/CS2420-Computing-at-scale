"""Clocked tile execution with explicit partial-sum read/write interfaces.

This extends the separately frozen first schedule model. It does not edit its
source or revise its raw measurements. Ports are ideal independently banked
word interfaces; SRAM area, bank conflicts and physical timing are unmeasured.
"""
import numpy as np
from hardware.weight_stationary_schedule import input_calendar, pack_matrix


def execute_tile(packed, selections, groups, inputs, initial_partial,
                 input_ports=128, partial_read_ports=128, partial_write_ports=128,
                 accumulator_dtype=np.float64):
    dtype=np.dtype(accumulator_dtype)
    w=np.asarray(packed,dtype=dtype);x=np.asarray(inputs,dtype=dtype)
    rows,cols=w.shape;tokens=len(x);initial=np.asarray(initial_partial,dtype=dtype)
    assert initial.shape==(tokens,rows) and selections.shape==w.shape
    arities=list(map(len,groups));assert input_ports>=max(arities)
    for ii in range(1,max(rows,cols)+1):
        demand=input_calendar(arities,tokens,ii)
        partial=input_calendar([1]*rows,tokens,ii)
        if demand.max()<=input_ports and partial.max()<=min(partial_read_ports,partial_write_ports):break
    else:raise ValueError('No feasible issue interval')
    cycles=(tokens-1)*ii+rows+cols-1;alpha=max(arities)
    lanes=np.zeros((rows,cols,alpha),dtype=dtype);ids=np.full((rows,cols),-1,dtype=int)
    sums=np.zeros((rows,cols),dtype=dtype);sum_ids=ids.copy()
    output=np.full((tokens,rows),np.nan,dtype=dtype)
    reads=writes=macs=0;peak_reads=peak_writes=peak_inputs=0
    for cycle in range(cycles):
        incoming=np.zeros_like(lanes);labels=np.full_like(ids,-1)
        incoming[1:]=lanes[:-1];labels[1:]=ids[:-1]
        supplied=0
        for c,g in enumerate(groups):
            age=cycle-c
            if age>=0 and age%ii==0 and age//ii<tokens:
                n=age//ii;incoming[0,c,:len(g)]=x[n,g];labels[0,c]=n;supplied+=len(g)
        left=np.zeros_like(sums);left_ids=np.full_like(sum_ids,-1)
        left[:,1:]=sums[:,:-1];left_ids[:,1:]=sum_ids[:,:-1]
        active_rows=np.flatnonzero(labels[:,0]>=0)
        for r in active_rows:
            n=labels[r,0];left[r,0]=initial[n,r];left_ids[r,0]=n
        assert np.array_equal(labels,left_ids),'Partial sum token misalignment'
        active=labels>=0
        selected=np.take_along_axis(incoming,selections[...,None],axis=2)[...,0]
        updated=np.where(active,left+w*selected,0).astype(dtype)
        finished=np.flatnonzero(active[:,-1])
        for r in finished:
            n=labels[r,-1];assert np.isnan(output[n,r]);output[n,r]=updated[r,-1]
        assert supplied<=input_ports and len(active_rows)<=partial_read_ports and len(finished)<=partial_write_ports
        reads+=len(active_rows);writes+=len(finished);macs+=int(active.sum())
        peak_inputs=max(peak_inputs,supplied);peak_reads=max(peak_reads,len(active_rows));peak_writes=max(peak_writes,len(finished))
        lanes,ids,sums,sum_ids=incoming,labels,updated,labels.copy()
    assert np.isfinite(output).all() and reads==writes==tokens*rows and macs==tokens*rows*cols
    return output,{'cycles':cycles,'initiation_interval':ii,'partial_sum_reads':reads,'partial_sum_writes':writes,
                   'peak_input_words':peak_inputs,'peak_partial_reads':peak_reads,'peak_partial_writes':peak_writes,
                   'arithmetic_macs':macs,'accumulator_dtype':str(dtype)}


def execute_matrix(weight,keep,groups,inputs,bias=None,row_tile=128,column_tile=128,
                   input_ports=128,partial_ports=128,accumulator_dtype=np.float64):
    packed,selections=pack_matrix(weight,groups,keep)
    tokens=len(inputs);output=np.empty((tokens,len(weight)),dtype=accumulator_dtype);records=[]
    for r0 in range(0,len(weight),row_tile):
        r=min(row_tile,len(weight)-r0)
        base=np.zeros(r,dtype=accumulator_dtype) if bias is None else np.asarray(bias[r0:r0+r],dtype=accumulator_dtype)
        partial=np.broadcast_to(base,(tokens,r)).copy()
        for c0 in range(0,len(groups),column_tile):
            subgroups=groups[c0:c0+column_tile]
            partial,record=execute_tile(packed[r0:r0+r,c0:c0+column_tile],
                selections[r0:r0+r,c0:c0+column_tile],subgroups,inputs,partial,
                input_ports,partial_ports,partial_ports,accumulator_dtype)
            records.append({'row_start':r0,'column_start':c0,**record})
        output[:,r0:r0+r]=partial
    return output,records
