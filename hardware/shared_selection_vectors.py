"""Independent group selectors, shared within groups, distinct receiver operands."""
import random
from fma_vectors import fma_bits
from broadcast_vectors import packed

def write_vectors(path,alpha,rows,k,random_cycles=2048):
    rng=random.Random(242062);groups=(rows+k-1)//k
    half=[0,0x8000,1,0x8001,0x03ff,0x0400,0x3c00,0xbc00,0x3c01,0x3555,0x7bff,0xfbff,0x7c00,0xfc00,0x7e00,0x7c01]
    single=[0,0x80000000,1,0x007fffff,0x00800000,0x3f800000,0xbf800000,0x7f7fffff,0xff7fffff,0x7f800000,0xff800000,0x7fc00000]
    lines=[]
    for cycle in range(64+random_cycles):
        edge=cycle<64
        words=[half[(cycle+i)%len(half)] if edge else rng.randrange(1<<16) for i in range(alpha)]
        selectors=[((cycle//groups) if g==cycle%groups else 0)%alpha if edge else rng.randrange(alpha) for g in range(groups)]
        weights=[half[(3*cycle+j)%len(half)] if edge else rng.randrange(1<<16) for j in range(rows)]
        sums=[single[(cycle+5*j)%len(single)] if edge else rng.randrange(1<<32) for j in range(rows)]
        expected=[fma_bits(words[selectors[j//k]],weights[j],sums[j]) for j in range(rows)]
        lines.append(' '.join(f'{packed(v,b):x}' for v,b in [(words,16),(selectors,max(1,(alpha-1).bit_length())),(weights,16),(sums,32),(expected,32)]))
    path.write_text('\n'.join(lines)+'\n');return len(lines)
