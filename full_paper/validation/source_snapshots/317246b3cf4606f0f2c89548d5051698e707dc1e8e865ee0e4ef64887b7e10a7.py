"""Moderate pair packing and explicit tile-budget controls, not new RIA search."""
import math
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

FAMILIES=['self_attn.k_proj','self_attn.v_proj','self_attn.q_proj','self_attn.out_proj','fc1','fc2']


def matrix_shape(name):
    return (3072,768) if name=='fc1' else (768,3072) if name=='fc2' else (768,768)


@torch.no_grad()
def partial_pairs(score, pairs, count):
    """Retain cheapest full RIA pairs; split the others into singleton groups."""
    m,n=score.shape
    pairs=torch.as_tensor(pairs,dtype=torch.long,device=score.device)
    if pairs.shape!=(n//2,2) or sorted(pairs.flatten().tolist())!=list(range(n)):
        raise ValueError('Expected a partition into pairs')
    if not n//2<=count<=n:raise ValueError('Pair budget outside feasible range')
    cost=score[:,pairs].square().min(dim=-1).values.sum(dim=0)
    selected=torch.argsort(cost,stable=True)[:n-count]
    keep=torch.ones_like(score,dtype=torch.bool)
    chosen=pairs[selected]
    if len(chosen):
        winner=score[:,chosen].argmax(dim=-1)
        loser=chosen[None,:,:].expand(m,-1,-1).gather(-1,(1-winner).unsqueeze(-1)).squeeze(-1)
        keep.scatter_(1,loser,False)
    ids=set(selected.cpu().tolist());groups=[]
    for i,pair in enumerate(pairs.cpu().tolist()):
        groups.extend([pair] if i in ids else [[pair[0]],[pair[1]]])
    assert len(groups)==count and torch.all(keep.sum(1)==count)
    return groups,keep


class InputSelectedLinear(nn.Module):
    """Compact shared-column weight with an explicit, static activation gather."""
    def __init__(self, original, recovered, indices):
        super().__init__()
        indices=torch.as_tensor(indices,dtype=torch.long,device=original.weight.device)
        if len(set(indices.tolist()))!=len(indices):raise ValueError('Duplicate input channel')
        self.original_in_features=original.in_features
        self.in_features=len(indices);self.out_features=original.out_features
        self.register_buffer('indices',indices.clone())
        self.weight=nn.Parameter(recovered[:,indices].detach().clone(),requires_grad=False)
        self.bias=nn.Parameter(original.bias.detach().clone(),requires_grad=False) if original.bias is not None else None

    def forward(self,x):
        return F.linear(x.index_select(-1,self.indices),self.weight,self.bias)


def allocate_units(sensitivity,max_units,target):
    """Exact discrete budget solve for a declared quadratic local-cost proxy."""
    s=np.asarray(sensitivity,dtype=float)
    if not np.isfinite(s).all() or (s<0).any() or not 0<=target<=len(s)*max_units:
        raise ValueError('Invalid allocation inputs')
    dp={0:(0.,[])}
    for value in s:
        nxt={}
        for used,(cost,path) in dp.items():
            for unit in range(min(max_units,target-used)+1):
                total=used+unit;candidate=cost+value*(unit/max_units)**2
                if total not in nxt or candidate<nxt[total][0]-1e-15:
                    nxt[total]=(candidate,path+[unit])
        dp=nxt
    return dp[target][1],dp[target][0]


def allocation(recipe,rho,sensitivity=None):
    if rho not in [.875,.75]:raise ValueError('Only the two declared budgets are supported')
    result={f'{i}.{name}':matrix_shape(name)[1] for i in range(12) for name in FAMILIES}
    if recipe.startswith('uniform'):
        return {key:int(n*rho) for key,n in result.items()}
    if recipe not in ['tile_family_cc','tile_sensitive_cc']:raise ValueError(recipe)
    if rho==.875:
        keys=[f'{i}.fc2' for i in range(12)]
        units=[9]*12 if recipe=='tile_family_cc' else allocate_units([sensitivity[k] for k in keys],12,108)[0]
        for key,unit in zip(keys,units):result[key]-=128*unit
    else:
        for i in range(12):result[f'{i}.fc2']=1536
        keys=[f'{i}.{name}' for i in range(12) for name in ['self_attn.q_proj','self_attn.k_proj','self_attn.out_proj']]
        units=[2]*36 if recipe=='tile_family_cc' else allocate_units([sensitivity[k] for k in keys],3,72)[0]
        for key,unit in zip(keys,units):result[key]-=128*unit
    assert all(v%128==0 for v in result.values())
    return result


def work_record(counts,method):
    layers=[];dense_values=values=selectors=maps=flags=0
    for key,g in counts.items():
        name=key.split('.',1)[1];m,n=matrix_shape(name)
        dense_values+=m*n;values+=m*g
        if g<n:
            if method=='channel':maps+=g*math.ceil(math.log2(n))
            else:
                selectors+=m*(n-g);maps+=n*math.ceil(math.log2(n));flags+=g
        layers.append({'key':key,'original_shape':[m,n],'packed_shape':[m,g],
                       'dense_tiles':math.ceil(m/128)*math.ceil(n/128),
                       'tiles':math.ceil(m/128)*math.ceil(g/128)})
    dense=sum(x['dense_tiles'] for x in layers);actual=sum(x['tiles'] for x in layers)
    return {'layers':layers,'dense_tiles':dense,'tiles':actual,'ideal_block_ratio':dense/actual,
            'ideal_decode_with_head_ratio':(dense+2358)/(actual+2358),'head_tiles':2358,
            'value_slot_ratio':values/dense_values,'value_bits':16*values,
            'selector_bits':selectors,'map_bits':maps,'group_size_flag_bits':flags,
            'encoding_ratio_excluding_alignment':(16*values+selectors+maps+flags)/(16*dense_values),
            'claim':'Conditional equal-tile work and tightly packed encoding only; excludes routing/clock/memory schedule and other operators.'}
