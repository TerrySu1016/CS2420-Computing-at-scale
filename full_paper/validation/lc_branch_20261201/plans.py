def plans(shard):
    out=[]
    def add(model,seed,rho,method='grid',points=41):
        x=dict(model=model,seed=seed,rho=rho,c_method=method,points=points)
        if x not in out:out.append(x)
    if shard=='large':
        for seed in (0,1,2):
            for rho in (.75,.875,.9):add('1.3b',seed,rho)
    else:
        for model in ('125m','350m'):
            for seed in (0,1,2):
                for rho in (.75,.875):add(model,seed,rho)
        for points in (11,21,81):add('125m',0,.75,points=points)
        for method in ('refine','alternate'):add('125m',0,.75,method)
        for model in ('125m','350m'):
            for rho in (.95,.9,.85,.8):add(model,0,rho)
    return out
