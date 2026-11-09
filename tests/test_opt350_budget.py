import math
from validation.run_opt350 import allocation,tile_cap,NAMES

def test_second_model_real_shapes_match_every_common_cap():
    values={'graph':{str(i):.01*(i+1) for i in range(24)},
            'cc':{f'{i}.{name}':.01*(i+1) for i in range(24) for name in NAMES}}
    for rho in [.95,.9,.875,.85,.8,.75]:
        for method in ['cc_fixed','cc_sensitive','graph_sensitive']:
            a=allocation(method,rho,values);tiles=0
            for i in range(24):
                if method=='graph_sensitive':
                    width=a[str(i)]
                    matrices=[(1024,1024)]*4+[(width,1024),(1024,width)]
                else:matrices=[(4096 if n=='fc1' else 1024,a[f'{i}.{n}']) for n in NAMES]
                tiles+=sum(math.ceil(m/128)*math.ceil(n/128) for m,n in matrices)
            assert tiles==tile_cap(rho)
