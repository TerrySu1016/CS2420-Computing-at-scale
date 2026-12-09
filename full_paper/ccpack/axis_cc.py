"""Axis-only control with the same isolated constraint score used by LC."""
import time
import torch
from ccpack.linear_combination import inverse_metric,fit_constraints,sync

@torch.no_grad()
def compress_axis(w,h,groups,keep,batch_rows=8):
    sync(w.device);start=time.perf_counter()
    pairs=torch.tensor([g for g in groups if len(g)==2],device=w.device,dtype=torch.long)
    singles=torch.tensor([g[0] for g in groups if len(g)==1],device=w.device,dtype=torch.long)
    a,inv=inverse_metric(h);ia,ib=pairs.T
    costs=torch.stack((w[:,ib].float().square()/inv[ib,ib],w[:,ia].float().square()/inv[ia,ia]),-1)
    codes=costs.argmin(-1);c=torch.ones(len(pairs),device=w.device)
    weight,coeff,obj,residual=fit_constraints(w,a,inv,pairs,c,codes,batch_rows)
    if residual>1e-3:raise FloatingPointError('Axis-only solve residual too large')
    mask=keep.clone();mask[:,pairs]=torch.nn.functional.one_hot(codes,2).bool()
    endpoint=dict(pairs=pairs,singles=singles,slopes=c.to(w.dtype),codes=codes.to(torch.uint8),coefficients=coeff,
        singleton_weights=weight[:,singles].to(w.dtype),input_features=w.shape[1],output_features=w.shape[0])
    sync(w.device)
    info=dict(combined_pairs=len(pairs),singleton_columns=len(singles),packed_columns=len(groups),
        fit_seconds=time.perf_counter()-start,search_seconds=0.,cc_objective_sum=float(obj.sum()),
        selected_objective_sum=float(obj.sum()),fallback_rows=0,output_rows=len(w),max_solve_relative_residual=residual,
        mixed_cells=0,total_paired_cells=codes.numel(),selection_rule='Minimum isolated inverse-metric cost, restricted to the two coordinate axes',
        changed_axis_cells=int((codes!=keep[:,pairs].long().argmax(-1)).sum()))
    return endpoint,info,mask
