"""Shared third direction per input pair; an exploratory hardware format."""
import torch
from ccpack.collision_codes import NORMALS, PAIRS, pairings


@torch.no_grad()
def choose_polarity_codes(weights, covariance, eta=.01, macro_batch=16):
    w, h = weights.float(), covariance.float()
    if w.shape[1] % 8 or h.shape != (w.shape[1],)*2:
        raise ValueError('Expected complete eight-input macros')
    damped = h.clone()
    damped.diagonal().add_(eta*h.diagonal().mean())
    inverse = torch.cholesky_inverse(torch.linalg.cholesky(damped))
    normals = torch.tensor(NORMALS,device=w.device)
    candidates = torch.tensor(PAIRS,device=w.device)
    lookup = {pair:i for i,pair in enumerate(PAIRS)}
    matching = torch.tensor([[lookup[p] for p in m] for m in pairings()],device=w.device)
    output_pairs, output_codes, output_polarity = [], [], []
    objective = 0.
    for start in range(0,w.shape[1]//8,macro_batch):
        end = min(start+macro_batch,w.shape[1]//8)
        idx = 8*torch.arange(start,end,device=w.device)[:,None,None]+candidates
        sub = inverse[idx[..., :,None],idx[...,None,:]]
        denominator = torch.einsum('ci,bpij,cj->bpc',normals,sub,normals)
        local = w[:,idx].permute(1,0,2,3)
        cost = torch.einsum('brpi,ci->brpc',local,normals).square()/denominator[:,None]
        plain, plain_choice = cost[...,:2].min(-1)
        # Each input pair has one sign choice shared by all receiver rows.
        alternatives = torch.minimum(plain[...,None],cost[...,2:])
        score, polarity = alternatives.sum(1).min(-1)
        polarity = polarity+2
        rich_cost = cost.gather(-1,polarity[:,None,:,None].expand(-1,len(w),-1,1)).squeeze(-1)
        codes = torch.where(rich_cost < plain,polarity[:,None,:],plain_choice)
        matching_scores = score[:,matching].sum(-1)
        chosen = matching_scores.argmin(-1)
        b = torch.arange(end-start,device=w.device)
        pair_ids = matching[chosen]
        output_pairs.append(idx[b[:,None],pair_ids].reshape(-1,2))
        output_codes.append(codes.gather(2,pair_ids[:,None].expand(-1,len(w),-1)).permute(1,0,2).reshape(len(w),-1))
        output_polarity.append(polarity.gather(1,pair_ids).reshape(-1))
        objective += float(matching_scores[b,chosen].sum())
    return torch.cat(output_pairs),torch.cat(output_codes,1),{
        'polarity_code':torch.cat(output_polarity),'proxy_cost_sum':objective,
        'shared_preadds_per_eight':4,'mux2_equivalents_per_row_eight':8,
        'selector_bits_per_row_eight':8,'novelty_established':False}
