import itertools
import torch
from ccpack.polarity_codes import choose_polarity_codes
from ccpack.collision_codes import NORMALS,pairings


def test_shared_polarity_proxy_matches_exhaustive_matching_and_signs():
    torch.manual_seed(931)
    w,x = torch.randn(5,8),torch.randn(32,8)
    h=x.T@x/len(x)
    inverse=torch.linalg.inv(h+.01*h.diag().mean()*torch.eye(8))
    best=float('inf')
    for pairs in pairings():
        for signs in itertools.product((2,3),repeat=4):
            total=0.
            for (i,j),sign in zip(pairs,signs):
                options=[]
                for code in (0,1,sign):
                    n=torch.tensor(NORMALS[code])
                    options.append((w[:,[i,j]]@n).square()/(n@inverse[[i,j]][:,[i,j]]@n))
                total+=float(torch.stack(options).min(0).values.sum())
            best=min(best,total)
    pairs,codes,info=choose_polarity_codes(w,h)
    assert abs(info['proxy_cost_sum']-best)<1e-5
    assert torch.equal(pairs.flatten().sort().values,torch.arange(8))
    assert torch.all((codes<2)|(codes==info['polarity_code'][None]))


def test_macro_locality_and_three_choices_per_pair():
    torch.manual_seed(932)
    w,x=torch.randn(9,24),torch.randn(64,24)
    pairs,codes,info=choose_polarity_codes(w,x.T@x/len(x))
    assert torch.all(pairs.reshape(-1,8)//8==torch.arange(3)[:,None])
    assert torch.all((codes<2)|(codes==info['polarity_code'][None]))
    assert set(info['polarity_code'].tolist())<={2,3}
