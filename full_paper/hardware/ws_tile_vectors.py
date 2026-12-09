"""Independent ordered-dot-product oracle, independent of link simulation."""
import random
from fma_vectors import fma_bits


def bits(words,width):
    return sum(int(v)<<(i*width) for i,v in enumerate(words))


def write_vectors(path,alpha,rows=8,cols=4):
    rng=random.Random(242117);lines=[];checked=forwarded=0
    special=[0,0x8000,1,0x8001,0x03ff,0x0400,0x3c00,0xbc00,0x3555,0x7bff,0x7c00,0xfc00,0x7e00]
    def half():return rng.choice(special) if rng.random()<.35 else rng.randrange(65536)
    def emit(*fields):lines.append(' '.join(format(int(x),'x') for x in fields))
    for interval in [1,2,3]:
        for tokens in [1,17,33]:
            weights=[[half() for _ in range(cols)] for _ in range(rows)]
            selected=[[rng.randrange(alpha) for _ in range(cols)] for _ in range(rows)]
            x=[[[half() for _ in range(alpha)] for _ in range(cols)] for _ in range(tokens)]
            incoming=[[rng.randrange(2**32) for _ in range(rows)] for _ in range(tokens)]
            expected=[]
            for n in range(tokens):
                out=[]
                for r in range(rows):
                    value=incoming[n][r]
                    for c in range(cols):value=fma_bits(x[n][c][selected[r][c]],weights[r][c],value)
                    out.append(value)
                expected.append(out)
            # Reset and shift from the furthest output row to the input row.
            emit(1,0,0,0,0,0,0,0,0,0,0)
            for r in reversed(range(rows)):
                emit(0,1,bits(weights[r],16),bits(selected[r],max(1,(alpha-1).bit_length())),0,0,0,0,0,0,0)
            for cycle in range((tokens-1)*interval+rows+cols+2):
                bottom=[];bv=[];top=[];tv=[];right=[];rv=[];left=[]
                for c in range(cols):
                    age=cycle-c;live=age>=0 and age%interval==0 and age//interval<tokens
                    bv.append(live);bottom.extend(x[age//interval][c] if live else [0]*alpha)
                    age=cycle-c-rows+1;live=age>=0 and age%interval==0 and age//interval<tokens
                    tv.append(live);top.extend(x[age//interval][c] if live else [0]*alpha)
                    forwarded+=int(live)*alpha
                for r in range(rows):
                    age=cycle-r;live=age>=0 and age%interval==0 and age//interval<tokens
                    left.append(incoming[age//interval][r] if live else 0)
                    age=cycle-r-cols+1;live=age>=0 and age%interval==0 and age//interval<tokens
                    rv.append(live);right.append(expected[age//interval][r] if live else 0);checked+=int(live)
                emit(0,0,0,0,bits(bv,1),bits(bottom,16),bits(left,32),bits(rv,1),bits(right,32),bits(tv,1),bits(top,16))
    path.write_text('\n'.join(lines)+'\n')
    return {'cycles':len(lines),'checked_fp32_outputs':checked,'checked_forwarded_fp16_words':forwarded}
