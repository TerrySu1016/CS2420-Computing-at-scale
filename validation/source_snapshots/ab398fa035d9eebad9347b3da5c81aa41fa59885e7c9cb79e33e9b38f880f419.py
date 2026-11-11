"""Exact additive cost/proxy frontier with a global packing-presence state."""


def frontier(candidate_lists, cap):
    """Return nondominated paths separately for direct and packing platforms.

    Costs are positive integers. Scores are nonnegative additive calibration
    proxies, not predictions of held-out loss. No cost binning is performed.
    """
    states={(0,False):(0.,[])}
    for choices in candidate_lists:
        updated={}
        for (used,packed),(score,path) in states.items():
            for candidate in choices:
                cost=candidate['cycles'];proxy=candidate['proxy']
                if not isinstance(cost,int) or cost<=0 or proxy<0:
                    raise ValueError('Expected positive integer cost and nonnegative score')
                total=used+cost
                if total>cap:continue
                key=(total,packed or candidate['uses_cc']);value=score+proxy
                if key not in updated or value<updated[key][0]:
                    updated[key]=(value,path+[candidate])
        states={}
        for packed in [False,True]:
            best=float('inf')
            for (cost,present),value in sorted(updated.items()):
                if present==packed and value[0]<best:
                    states[(cost,present)]=value;best=value[0]
    return [{'cycles':cost,'uses_cc':packed,'proxy':value[0],'choices':value[1]}
        for (cost,packed),value in sorted(states.items())]


def select(paths, total_budget, fixed_cycles, area_ratio, uses_cc):
    """Charge the platform premium to every cycle, including unchanged work."""
    eligible=[p for p in paths if p['uses_cc']==uses_cc
        and (p['cycles']+fixed_cycles)*area_ratio<=total_budget]
    if not eligible:return None
    p=min(eligible,key=lambda p:(p['proxy'],p['cycles']))
    return {**p,'total_cycles':p['cycles']+fixed_cycles,'platform_area_ratio':area_ratio,
        'area_times_cycles':(p['cycles']+fixed_cycles)*area_ratio}
