import torch
from cluster.gcp.scale_matrix_methods import candidates,channel_count,METHODS
from ccpack.nm_assignment import projection_candidates


def fixture():
    g=torch.Generator().manual_seed(46)
    w=torch.randn(5,32,generator=g)
    x=torch.randn(100,32,generator=g)
    return w,x.T@x/len(x)


def test_ria_and_wanda_preserve_existing_construction():
    w,h=fixture()
    new={m:(q,k,d) for m,q,k,d in candidates(w,h,('ria_w4_ls','wanda_w4_ls'))}
    old={m:(q,k,d) for m,q,k,d in projection_candidates(w,h,methods=('nm_ria_lsa_ls','nm_wanda_lsa_ls'))}
    for a,b in [('ria_w4_ls','nm_ria_lsa_ls'),('wanda_w4_ls','nm_wanda_lsa_ls')]:
        torch.testing.assert_close(new[a][0],old[b][0],rtol=2e-5,atol=2e-6)
        assert torch.equal(new[a][1],old[b][1])
        assert new[a][2]['candidate_blocks']==old[b][2]['candidate_blocks']


def test_all_ls_outputs_satisfy_independent_normal_equations():
    w,h=fixture();a=h+.01*h.diag().mean()*torch.eye(32)
    rows=list(candidates(w,h,producer_count=2))
    assert len(rows)==len(METHODS)
    for method,q,keep,d in rows:
        assert (q[~keep]==0).all()
        if d['fits']:
            # Independent primal solve, rather than the removed-column identity.
            for r in range(len(w)):
                selected=keep[r].nonzero().flatten()
                expected=torch.linalg.solve(a[selected[:,None],selected[None,:]],(a@w[r])[selected])
                torch.testing.assert_close(q[r,selected],expected,rtol=3e-5,atol=3e-6)
        else:assert torch.equal(q,w.masked_fill(~keep,0))


def test_compensation_ablation_uses_identical_support():
    w,h=fixture();v={m:(q,k,d) for m,q,k,d in candidates(w,h,('ria_w4_ls','ria_w4_no_ls'))}
    assert torch.equal(v['ria_w4_ls'][1],v['ria_w4_no_ls'][1])
    assert v['ria_w4_ls'][2]['candidate_blocks']==v['ria_w4_no_ls'][2]['candidate_blocks']


def test_qwen_channel_credit_has_three_matrices_and_records_rounding():
    assert channel_count(18944,4,2)==1578
    assert channel_count(16384,4,1)==2048
    w,h=fixture()
    for _,_,_,d in candidates(w,h,('channel_match_w4_ls','channel_match_w8_ls'),producer_count=2):
        assert d['actual_coupled_saved_macs']<=d['target_cc_saved_macs']
        assert d['target_cc_saved_macs']-d['actual_coupled_saved_macs']<3*w.shape[0]
