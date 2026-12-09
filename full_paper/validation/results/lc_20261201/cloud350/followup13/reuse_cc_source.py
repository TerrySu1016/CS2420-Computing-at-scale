"""Reuse the identical fitted CC reference in paired LC experiments.

The LC search and joint solve are unchanged. This only avoids recomputing
the already available CC fit used to check the calibration fallback.
"""
import time
import torch
from ccpack.linear_combination import sync,inverse_metric,decode,search_slopes,fit_constraints

@torch.no_grad()
def compress_reusing_cc(w,h,groups,keep,reference,reference_info,points=41,refined=False,batch_rows=8):
    device=w.device;sync(device);started=time.perf_counter()
    pairs=torch.tensor([g for g in groups if len(g)==2],device=device,dtype=torch.long)
    singles=torch.tensor([g[0] for g in groups if len(g)==1],device=device,dtype=torch.long)
    assert torch.equal(reference['pairs'],pairs) and torch.equal(reference['singles'],singles)
    assert torch.all(reference['slopes']==1)
    cc_codes=keep[:,pairs].long().argmax(-1)
    assert torch.equal(reference['codes'].long(),cc_codes)
    a,inverse=inverse_metric(h)
    cc_w=decode(reference);cc_coeff=reference['coefficients']
    error=cc_w-w.float();cc_obj=(error@a*error).sum(-1)
    c,codes,search=search_slopes(w,inverse,pairs,points,refined)
    weight,coefficients,objective,residual=fit_constraints(w,a,inverse,pairs,c,codes,batch_rows)
    revert=objective>cc_obj
    codes[revert],coefficients[revert],weight[revert],objective[revert]=cc_codes[revert],cc_coeff[revert],cc_w[revert],cc_obj[revert]
    sync(device)
    endpoint=dict(pairs=pairs,singles=singles,slopes=c,codes=codes.to(torch.uint8),coefficients=coefficients,
                  singleton_weights=weight[:,singles].to(w.dtype),input_features=w.shape[1],output_features=w.shape[0])
    info=dict(**search,combined_pairs=len(pairs),singleton_columns=len(singles),packed_columns=len(groups),
              fit_seconds=time.perf_counter()-started,cc_objective_sum=float(cc_obj.sum()),selected_objective_sum=float(objective.sum()),
              fallback_rows=int(revert.sum()),output_rows=len(w),
              max_solve_relative_residual=max(residual,reference_info['max_solve_relative_residual']),
              mixed_cells=int((codes>=2).sum()),total_paired_cells=codes.numel(),
              reused_cc_reference=True,cc_reference_source=reference_info['reuse_source'],
              cc_reference_endpoint_sha256=reference_info['reuse_endpoint_sha256'])
    if info['max_solve_relative_residual']>1e-3:raise FloatingPointError(f'Inaccurate LC solve: {info}')
    return endpoint,info
