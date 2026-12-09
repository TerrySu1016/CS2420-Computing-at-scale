"""Established CC controls and coupled-channel baselines, with no SGD."""
import torch
from ccpack.nm_assignment import assign_groups

METHODS=('ria_w4_ls','wanda_w4_ls','fixed_w4_ls','ria_w4_no_ls',
         'ria_w8_ls','channel_match_w4_ls','channel_match_w8_ls')


def channel_count(inputs,width,producer_count):
    if inputs%width or producer_count not in (1,2):raise ValueError('Invalid architecture budget')
    return (inputs//width)//(producer_count+1)


@torch.no_grad()
def candidates(weight,covariance,methods=METHODS,producer_count=1,batch_rows=4):
    if not methods or len(set(methods))!=len(methods) or any(x not in METHODS for x in methods):
        raise ValueError('Invalid method selection')
    if batch_rows<1:raise ValueError('Invalid solve batch')
    w,h=weight.float(),covariance.float()
    a=h.clone();a.diagonal().add_(.01*h.diag().mean())
    inverse=torch.cholesky_inverse(torch.linalg.cholesky(a))
    obs=w.square()/inverse.diag()
    magnitude=w.abs()
    scores=dict(wanda=magnitude*h.diag().clamp_min(0).sqrt(),
        ria=(magnitude/magnitude.sum(0).clamp_min(1e-20)+
             magnitude/magnitude.sum(1,keepdim=True).clamp_min(1e-20))*h.diag().clamp_min(0).pow(.25))
    groups_cache={}
    for method in methods:
        width=8 if '_w8_' in method else 4
        channel=method.startswith('channel_')
        if w.shape[1]%width:raise ValueError('Incomplete groups')
        detail=dict(method=method,width=width,fits=0 if method.endswith('_no_ls') else 1,
                    producer_count=producer_count,ridge_mean_diagonal_fraction=.01,
                    precision='FP32 solve; cast to model dtype',solve_batch_rows=batch_rows)
        if channel:
            count=channel_count(w.shape[1],width,producer_count)
            if count<1:raise ValueError('No removable channel at this budget')
            removed=obs.sum(0).argsort(stable=True)[:count]
            keep=torch.ones_like(w,dtype=torch.bool);keep[:,removed]=False
            sub=inverse[removed[:,None],removed[None,:]]
            z=torch.cholesky_solve(w[:,removed].T,torch.linalg.cholesky(sub))
            fitted=w-z.T@inverse[removed];fitted[:,removed]=0
            detail.update(removed_columns=removed.tolist(),retained_per_row=w.shape[1]-count,
                          target_cc_saved_macs=w.shape[0]*(w.shape[1]//width),
                          actual_coupled_saved_macs=w.shape[0]*count*(producer_count+1),
                          exact_useful_mac_match=(count*(producer_count+1)==w.shape[1]//width))
        else:
            style=method.split('_')[0];key=(style,width)
            if key not in groups_cache:
                if style=='fixed':
                    groups=torch.arange(w.shape[1],device=w.device).reshape(-1,width);search=[]
                else:groups,search=assign_groups(scores[style],width)
                groups_cache[key]=(groups,search)
            groups,search=groups_cache[key]
            removed=groups[None].expand(len(w),-1,-1).gather(-1,obs[:,groups].argmin(-1,keepdim=True)).squeeze(-1)
            keep=torch.ones_like(w,dtype=torch.bool).scatter_(1,removed,False)
            if detail['fits']==0:fitted=w.masked_fill(~keep,0)
            else:
                fitted=torch.empty_like(w)
                for start in range(0,len(w),batch_rows):
                    rr=removed[start:start+batch_rows]
                    sub=inverse[rr[:,:,None],rr[:,None,:]]
                    rhs=w[start:start+batch_rows].gather(1,rr).unsqueeze(-1)
                    z=torch.cholesky_solve(rhs,torch.linalg.cholesky(sub))
                    fitted[start:start+batch_rows]=w[start:start+batch_rows]-torch.bmm(z.transpose(1,2),inverse[rr]).squeeze(1)
                    fitted[start:start+batch_rows].scatter_(1,rr,0)
            detail.update(candidate_blocks=groups.tolist(),assignment=search,
                          support_selection='minimum singleton OBS score within each group',
                          retained_per_row=w.shape[1]*(width-1)//width)
        fitted=fitted.to(weight.dtype)
        if not torch.isfinite(fitted).all() or not torch.all(fitted[~keep]==0):
            raise FloatingPointError('Invalid compensated endpoint')
        if not torch.all(keep.sum(1)==detail['retained_per_row']):raise RuntimeError('Support budget changed')
        delta=fitted.float()-w
        detail['calibration_nmse']=float(((delta@h)*delta).sum()/((w@h)*w).sum().clamp_min(1e-20))
        yield method,fitted,keep,detail
