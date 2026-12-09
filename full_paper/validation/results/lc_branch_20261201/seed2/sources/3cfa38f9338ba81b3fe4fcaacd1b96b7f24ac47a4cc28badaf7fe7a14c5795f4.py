"""Encode the unmodified team LC fit in the established physical LC format."""
import time
import torch
from ccpack.lc import combined_pairs, lc_shapes, lc_ls


@torch.no_grad()
def fit(w,h,groups,method='grid',points=41,batch_rows=4):
    def sync():
        if w.is_cuda: torch.cuda.synchronize(w.device)
    pairs=combined_pairs(groups).to(w.device)
    singles=torch.tensor([g[0] for g in groups if len(g)==1],device=w.device,dtype=torch.long)
    assert sorted(x for g in groups for x in g)==list(range(w.shape[1]))
    sync();started=time.perf_counter()
    da,db,codes,search=lc_shapes(w,h,pairs,method=method,grid_points=points,return_info=True)
    sync();search_seconds=time.perf_counter()-started
    exact,diag=lc_ls(w.double(),h,pairs,da,db,batch_rows=batch_rows,return_diagnostics=True)
    assert diag['max_constraint_solve_relative_residual']<1e-6
    # db is +/-c on mixed rows and 0/1 on axis-only rows. A pair with no mixed
    # cells never uses c, so its canonical encoded value is 1.
    mixed=codes>=2
    slope=torch.where(mixed,db.abs(),torch.zeros_like(db)).amax(0)
    slope=torch.where(mixed.any(0),slope,torch.ones_like(slope))
    assert torch.allclose(torch.where(mixed,db.abs(),slope[None]),slope[None].expand_as(db))
    coeff=torch.where(codes==1,exact[:,pairs[:,1]],exact[:,pairs[:,0]]).to(w.dtype)
    endpoint=dict(pairs=pairs,singles=singles,slopes=slope.to(w.dtype),codes=codes.to(torch.uint8),
                  coefficients=coeff,singleton_weights=exact[:,singles].to(w.dtype),
                  input_features=w.shape[1],output_features=w.shape[0])
    for k in ('slopes','coefficients','singleton_weights'):
        if not torch.isfinite(endpoint[k]).all():raise FloatingPointError('Nonfinite encoded '+k)
    if not (endpoint['slopes']>0).all():raise FloatingPointError('Scale underflow')
    sync()
    info=dict(**search,**diag,search_seconds=search_seconds,fit_seconds=time.perf_counter()-started,
              mixed_cells=int(mixed.sum()),total_paired_cells=codes.numel(),
              scale_min=float(slope.min()),scale_max=float(slope.max()),
              combined_pairs=len(pairs),packed_columns=len(groups),
              scale_quantization_max_relative=float(((endpoint['slopes'].double()-slope)/slope).abs().max()))
    return exact.to(w.dtype),endpoint,info
