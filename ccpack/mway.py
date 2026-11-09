"""Partial 1:alpha packing on a supplied fixed partition, without new search claims."""
import itertools
import torch
from ccpack.moderate import partial_pairs

@torch.no_grad()
def partial_mway(score,partition,count):
    m,n=score.shape;p=torch.as_tensor(partition,device=score.device,dtype=torch.long)
    if p.ndim!=2 or p.numel()!=n or sorted(p.flatten().tolist())!=list(range(n)):
        raise ValueError('Expected a complete fixed-size partition')
    alpha=p.shape[1]
    if alpha==2:return partial_pairs(score,partition,count)
    if alpha not in [4,8] or not n//alpha<=count<=n:raise ValueError('Invalid maximum group/budget')
    deleted=n-count;full,remainder=divmod(deleted,alpha-1)
    v=score[:,p].square();cost=(v.sum(-1)-v.max(-1).values).sum(0)
    order=torch.argsort(cost,stable=True);selected=set(order[:full].cpu().tolist());partial_id=None;partial_members=None
    if remainder:
        candidates=order[full:];best=float('inf')
        for subset in itertools.combinations(range(alpha),remainder+1):
            vv=score[:,p[candidates][:,list(subset)]].square()
            costs=(vv.sum(-1)-vv.max(-1).values).sum(0);position=int(costs.argmin());value=float(costs[position])
            if value<best:
                best=value;partial_id=int(candidates[position]);partial_members=p[partial_id,list(subset)].tolist()
    groups=[]
    for i,group in enumerate(p.cpu().tolist()):
        if i in selected:groups.append(group)
        elif i==partial_id:
            groups.append(partial_members);groups.extend([[c] for c in group if c not in partial_members])
        else:groups.extend([[c] for c in group])
    keep=torch.ones_like(score,dtype=torch.bool)
    for size in range(2,alpha+1):
        gg=[g for g in groups if len(g)==size]
        if not gg:continue
        gg=torch.as_tensor(gg,device=score.device);keep[:,gg.flatten()]=False
        winner=score[:,gg].argmax(-1);columns=gg[None,:,:].expand(m,-1,-1).gather(-1,winner.unsqueeze(-1)).squeeze(-1)
        keep.scatter_(1,columns,True)
    assert len(groups)==count and torch.all(keep.sum(1)==count)
    return groups,keep
