"""Exact fixed-support anchored LS through removed-column constraints.

Standard inverse-Hessian identity, not a proposed new pruning algorithm.
Useful when each row deletes substantially fewer entries than it retains.
"""
import torch

@torch.no_grad()
def row_ls_dual(weights,covariance,keep,eta=.01,batch_rows=8,return_diagnostics=False):
    w,h=weights.float(),covariance.float()
    if keep.shape!=w.shape or h.shape!=(w.shape[1],)*2 or eta<=0:
        raise ValueError('Invalid dimensions or ridge')
    counts=(~keep).sum(1)
    if not torch.all(counts==counts[0]):raise ValueError('Equal removed count per row required')
    if int(counts[0])==0:
        out=weights.clone()
        return (out,{'removed':0}) if return_diagnostics else out
    if int(counts[0])==w.shape[1]:raise ValueError('Cannot remove every input')
    removed=torch.nonzero(~keep,as_tuple=False)[:,1].reshape(w.shape[0],int(counts[0]))
    a=h.clone();diagonal=torch.arange(h.shape[0],device=h.device)
    damping=eta*h.diag().mean();a[diagonal,diagonal]+=damping
    inverse=torch.cholesky_inverse(torch.linalg.cholesky(a))
    result=torch.empty_like(w);max_residual=0.
    for start in range(0,len(w),batch_rows):
        end=min(start+batch_rows,len(w));rr=removed[start:end]
        sub=inverse[rr[:,:,None],rr[:,None,:]]
        rhs=w[start:end].gather(1,rr).unsqueeze(-1)
        z=torch.cholesky_solve(rhs,torch.linalg.cholesky(sub))
        # inverse[rr] are rows of the symmetric inverse; z^T C_R,:.
        delta=torch.bmm(z.transpose(1,2),inverse[rr]).squeeze(1)
        result[start:end]=w[start:end]-delta
        result[start:end].scatter_(1,rr,0.)
        if return_diagnostics:
            residual=(sub@z-rhs).norm()/rhs.norm().clamp_min(1e-20)
            max_residual=max(max_residual,float(residual))
    if not torch.isfinite(result).all():raise FloatingPointError('Non-finite constrained LS')
    output=result.to(weights.dtype)
    if not torch.isfinite(output).all():raise FloatingPointError('LS result overflows weight dtype')
    if return_diagnostics:
        gradient=(result-w)@a
        rel=gradient[keep].norm()/((w@a)[keep].norm().clamp_min(1e-20))
        return output,{'removed':int(counts[0]),'damping':float(damping),
                       'max_constraint_solve_relative_residual':max_residual,
                       'kept_kkt_relative_residual':float(rel),'precision':'FP32 solve; cast to input weight dtype'}
    return output
