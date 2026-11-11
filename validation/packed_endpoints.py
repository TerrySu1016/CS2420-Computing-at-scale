"""Restore original-basis packed endpoints without silently changing topology."""
import torch


@torch.no_grad()
def restore_packed_linears(model, saved):
    if not saved:raise ValueError('Empty packed endpoint')
    audit=[]
    for key,item in saved.items():
        if item.get('rotated') is not None:raise ValueError('An input-basis transform needs its own operator')
        module=model.get_submodule('model.decoder.layers.'+key)
        if not isinstance(module,torch.nn.Linear):raise ValueError('Expected a decoder linear')
        weight,keep,groups=item['weights'],item['keep'],item['groups']
        if weight.shape!=module.weight.shape or weight.dtype!=module.weight.dtype:
            raise ValueError('Endpoint shape/precision differs from the base model')
        if keep.shape!=weight.shape or keep.dtype!=torch.bool:raise ValueError('Invalid support tensor')
        if not torch.isfinite(weight).all() or torch.any(weight[~keep]!=0):raise ValueError('Invalid deployment weights')
        flat=[j for group in groups for j in group]
        if any(len(g)<1 for g in groups) or sorted(flat)!=list(range(weight.shape[1])):
            raise ValueError('Groups must partition input columns')
        order=torch.tensor(flat,device=keep.device)
        lengths=torch.tensor([len(g) for g in groups],device=keep.device)
        ends=lengths.cumsum(0);starts=ends-lengths
        prefix=torch.nn.functional.pad(keep[:,order].to(torch.int32).cumsum(1),(1,0))
        if not torch.all(prefix[:,ends]-prefix[:,starts]==1):raise ValueError('One survivor per row/group is required')
        module.weight.copy_(weight)
        audit.append({'key':key,'rows':weight.shape[0],'original_columns':weight.shape[1],
            'packed_columns':len(groups),'selected_slots':int(keep.sum()),
            'deployed_nonzeros':int(torch.count_nonzero(weight))})
    return audit
