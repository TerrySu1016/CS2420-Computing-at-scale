"""Batched alpha=2 RIA-style LSA scores, with explicit numerical provenance.

The retained sum for a pair is sum_r max(score[r,a],score[r,b]). Computing it
directly avoids the official generic N:M implementation's sort/mask/index
temporaries. Reduction layout can change FP32 rounding and tied assignments.
This is the same mathematical objective, not a bitwise official-code claim.
"""
import numpy as np
import torch
from scipy.optimize import linear_sum_assignment


@torch.no_grad()
def pair_scores(left,right,batch=4):
    """Entry (i,j) is the retained score pairing left[:,i] with right[:,j]."""
    assert left.ndim==right.ndim==2 and left.shape[0]==right.shape[0]
    a=left.T.contiguous();b=right.T.contiguous()
    result=torch.empty((len(a),len(b)),device=a.device,dtype=a.dtype)
    for start in range(0,len(a),batch):
        result[start:start+batch]=torch.maximum(a[start:start+batch,None,:],b[None,:,:]).sum(-1)
    return result


@torch.no_grad()
def ria_pair_groups(score,batch=4,return_diagnostics=False):
    if score.ndim!=2 or score.shape[1]%2:raise ValueError('An even input width is required')
    if not torch.isfinite(score).all() or (score<0).any():raise ValueError('Scores must be finite and nonnegative')
    count=score.shape[1]//2
    sorted_idx=torch.sort(score.sum(dim=0))[1]
    index=torch.empty_like(sorted_idx)
    index[0::2]=sorted_idx[:count];index[1::2]=sorted_idx[count:].flip(0)
    objective=lambda idx:float(score[:,idx].reshape(score.shape[0],count,2).max(-1).values.sum())
    diagnostics={'initial_retained_score':objective(index),'rounds':[],
                 'implementation':'Batched maximum for alpha=2; FP32 reduction layout may differ from official generic N:M scoring'}
    rows=torch.arange(count,device=score.device)
    for selected_column in [0,1]:
        # Official matrix[row,j] holds the fixed companion at row paired with
        # the movable column j. LSA returns one movable j for each fixed row.
        fixed=score[:,index[(1-selected_column)::2]]
        movable=score[:,index[selected_column::2]]
        matrix=pair_scores(fixed,movable,batch=batch)
        row_indices,col_indices=linear_sum_assignment(matrix.cpu().numpy(),maximize=True)
        assert np.array_equal(row_indices,np.arange(count))
        permutation=torch.arange(score.shape[1],device=score.device)
        permutation[rows*2+selected_column]=torch.as_tensor(col_indices,device=score.device)*2+selected_column
        index=index[permutation]
        diagnostics['rounds'].append({'column':selected_column,'retained_score':objective(index)})
    pairs=index.reshape(-1,2).cpu().tolist()
    return (pairs,diagnostics) if return_diagnostics else pairs
