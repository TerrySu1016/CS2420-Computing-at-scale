import itertools
import pytest
from validation.run_head_ffn_baseline import choose


@pytest.mark.parametrize('cap',[3,5,7,9])
def test_integer_allocator_matches_exhaustive_candidate_oracle(cap):
    lists=[[{'decoder_tiles':c,'proxy':v,'block':i} for c,v in [(1,3.+i/10),(2,1.+i/20),(3,.2+i/30)]] for i in range(3)]
    feasible=[(sum(x['proxy'] for x in path),sum(x['decoder_tiles'] for x in path))
              for path in itertools.product(*lists) if sum(x['decoder_tiles'] for x in path)<=cap]
    best=min(feasible);actual=choose(lists,cap)
    assert actual['proxy']==pytest.approx(best[0],rel=0,abs=1e-12)
    assert actual['decoder_tiles']==best[1]
