import itertools
import torch
from ccpack.ls_selection import _constraint_state, _replacement, _apply, select_with_ls


def oracle(w, x, keep, eta):
    """Independent augmented rectangular least squares, including deleted penalty."""
    h = x.T @ x / len(x)
    lam = eta * h.diag().mean()
    values, losses = [], []
    for row, mask in zip(w, keep):
        k = mask.nonzero().flatten()
        design = torch.cat([x[:, k] / len(x)**.5, lam.sqrt()*torch.eye(len(k), dtype=x.dtype)])
        target = torch.cat([x @ row / len(x)**.5, lam.sqrt()*row[k]])
        fitted = torch.zeros_like(row)
        fitted[k] = torch.linalg.lstsq(design, target, driver='gelsd').solution
        d = fitted-row
        values.append(fitted)
        losses.append((x @ d).square().mean() + lam*d.square().sum())
    return torch.stack(values), torch.stack(losses)


def test_exact_swap_matches_rectangular_oracle_and_fresh_inverse():
    torch.set_num_threads(2)
    gen = torch.Generator().manual_seed(729)
    x = torch.randn(45, 6, generator=gen, dtype=torch.float64) @ torch.randn(6, 10, generator=gen, dtype=torch.float64)
    w = torch.randn(3, 10, generator=gen, dtype=torch.float64)
    h = x.T @ x / len(x); eta=.01
    a = h + eta*h.diag().mean()*torch.eye(10, dtype=h.dtype)
    c = torch.linalg.inv(a)
    removed = torch.tensor([[0, 2, 4], [1, 3, 4], [0, 3, 5]])
    q, z, loss = _constraint_state(c, w, removed)
    mask = torch.ones_like(w, dtype=torch.bool).scatter_(1, removed, False)
    _, reference = oracle(w, x, mask, eta)
    torch.testing.assert_close(loss, reference, rtol=1e-10, atol=1e-10)
    for j in range(3):
        position = torch.full((3,), j)
        incoming = (4*j+1)-removed[:, j]
        proposal = _replacement(c, w, removed, q, z, position, incoming)
        rr = removed.clone(); rr[:, j] = incoming
        candidate = torch.ones_like(mask).scatter_(1, rr, False)
        _, actual = oracle(w, x, candidate, eta)
        torch.testing.assert_close(loss+proposal[0], actual, rtol=1e-9, atol=1e-10)
        q1, z1 = _apply(q, z, position, proposal)
        q2, z2, _ = _constraint_state(c, w, rr)
        torch.testing.assert_close(q1, q2, rtol=1e-9, atol=1e-10)
        torch.testing.assert_close(z1, z2, rtol=1e-9, atol=1e-10)


def test_search_is_monotone_feasible_and_uses_other_groups():
    gen = torch.Generator().manual_seed(730)
    x = torch.randn(80, 8, generator=gen, dtype=torch.float64)
    x[:, 0] = x[:, 4] + .1*x[:, 0]  # Input 0 is replaceable by a retained singleton.
    w = torch.zeros(2, 8, dtype=torch.float64)
    w[:, 0], w[:, 1], w[:, 2], w[:, 3] = 2., 1., 1., .2
    h=x.T@x/len(x)
    groups=[[0,1],[2,3],[4],[5],[6],[7]]
    initial=torch.ones_like(w,dtype=torch.bool);initial[:,[1,3]]=False
    found, audit=select_with_ls(w,h,groups,initial,proposals_per_row=2,passes=3,batch_rows=1)
    _, before=oracle(w,x,initial,.01);_, after=oracle(w,x,found,.01)
    assert torch.all(after<=before+1e-10)
    assert torch.all(found[:,1]) and not torch.any(found[:,0])
    assert audit['changed_choices']>0 and not audit['global_optimum_claimed']
    # Exhaustive tiny oracle provides an independent optimum for this fixture.
    all_losses=[]
    for choices in itertools.product([0,1],repeat=2):
        keep=torch.ones_like(initial)
        for p,choice in enumerate(choices):keep[:,groups[p][1-choice]]=False
        all_losses.append(oracle(w,x,keep,.01)[1])
    torch.testing.assert_close(after,torch.stack(all_losses).min(0).values)
    same,_=select_with_ls(w,h,groups,initial,proposals_per_row=0)
    assert torch.equal(same,initial)


def test_fp32_search_handles_different_row_choices():
    gen=torch.Generator().manual_seed(731)
    x=torch.randn(120,16,generator=gen)@torch.randn(16,24,generator=gen)
    w=torch.randn(9,24,generator=gen);h=x.T@x/len(x)
    groups=[[2*i,2*i+1] for i in range(8)]+[[i] for i in range(16,24)]
    initial=torch.ones_like(w,dtype=torch.bool)
    for group in groups[:8]:
        loser=w[:,group].abs().argmin(1)
        initial[torch.arange(len(w)),torch.tensor(group)[loser]]=False
    found,audit=select_with_ls(w,h,groups,initial,proposals_per_row=8,passes=2,batch_rows=4)
    _,before=oracle(w.double(),x.double(),initial,.01)
    _,after=oracle(w.double(),x.double(),found,.01)
    assert torch.all(after<=before+1e-5)
    assert torch.all(found.sum(1)==16)
    assert audit['anchored_objective_after']<=audit['anchored_objective_before']+1e-4
