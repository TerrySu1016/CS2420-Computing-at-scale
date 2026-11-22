import numpy as np
from hardware.collision_vectors import add16


def test_integer_oracle_matches_fp16_rne_on_edges_and_random_pairs():
    edge = np.array([0,0x8000,1,0x8001,0x03ff,0x0400,0x3c00,0xbc00,
        0x3c01,0x3555,0x7bff,0xfbff,0x7c00,0xfc00,0x7e00,0x7c01], dtype=np.uint16)
    rng = np.random.default_rng(2761)
    pairs = [(int(a),int(b)) for a in edge for b in edge]
    pairs.extend(map(tuple,rng.integers(0,65536,(10000,2))))
    with np.errstate(all='ignore'):
        for a,b in pairs:
            a,b = int(a),int(b)
            x,y = np.array([a,b],dtype=np.uint16).view(np.float16).astype(np.float32)
            for subtract in (False,True):
                value = np.array([x-y if subtract else x+y],dtype=np.float16)
                expected = 0x7e00 if np.isnan(value[0]) else int(value.view(np.uint16)[0])
                assert add16(a,b,subtract) == expected
