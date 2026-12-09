import itertools
from ccpack.pareto_allocate import frontier,select


def test_exact_frontier_matches_exhaustive_paths_and_packing_state():
    lists=[[{'id':f'{i}-{j}','cycles':c,'proxy':s,'uses_cc':p} for j,(c,s,p) in enumerate(
        [(11,0.,False),(6,.4+i*.1,False),(7,.2+i*.05,True),(9,.5,True)])] for i in range(3)]
    got=frontier(lists,30)
    exhaustive=[{'cycles':sum(x['cycles'] for x in path),'proxy':sum(x['proxy'] for x in path),
        'uses_cc':any(x['uses_cc'] for x in path)} for path in itertools.product(*lists)]
    for packed in [False,True]:
        for budget in range(15,35):
            actual=select(got,budget,2,1.1 if packed else 1.,packed)
            expected=[p for p in exhaustive if p['cycles']<=30 and p['uses_cc']==packed
                and (p['cycles']+2)*(1.1 if packed else 1.)<=budget]
            if not expected:assert actual is None
            else:
                best=min(expected,key=lambda p:(p['proxy'],p['cycles']))
                assert (actual['proxy'],actual['cycles'])==(best['proxy'],best['cycles'])


def test_global_premium_includes_fixed_work_and_direct_platform_has_no_premium():
    paths=frontier([[{'cycles':10,'proxy':.1,'uses_cc':True},{'cycles':11,'proxy':.2,'uses_cc':False}]],20)
    assert select(paths,22,10,1.2,True) is None
    assert select(paths,22,10,1.,False)['area_times_cycles']==21
