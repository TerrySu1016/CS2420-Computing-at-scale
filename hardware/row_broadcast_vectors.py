"""Exact arithmetic oracle for cluster-delayed activation broadcasts."""
import math, random
from fma_vectors import fma_bits
from ws_tile_vectors import bits
from aperiodic_ws_vectors import starts_for


def write_vectors(path,alpha,cluster,rows=8,cols=4):
    assert 1 <= cluster <= rows
    stages=math.ceil(rows/cluster)
    rng=random.Random(242135);lines=[];checked=forwarded=0;cases=[]
    special=[0,0x8000,1,0x8001,0x03ff,0x0400,0x3c00,0xbc00,0x3555,0x7bff,0x7c00,0xfc00,0x7e00]
    def half():return rng.choice(special) if rng.random()<.35 else rng.randrange(65536)
    def emit(*fields):lines.append(' '.join(format(int(x),'x') for x in fields))
    for capacity in [1,2,3,4]:
        for tokens in [1,17,33]:
            bw=capacity*alpha;starts,peak=starts_for([alpha]*cols,tokens,bw)
            lookup={t:i for i,t in enumerate(starts)}
            cases.append({'tokens':tokens,'input_words_per_cycle':bw,'issue_cycles':starts,'peak_input_words':peak})
            weights=[[half() for _ in range(cols)] for _ in range(rows)]
            selectors=[[rng.randrange(alpha) for _ in range(cols)] for _ in range(rows)]
            x=[[[half() for _ in range(alpha)] for _ in range(cols)] for _ in range(tokens)]
            incoming=[[rng.randrange(2**32) for _ in range(rows)] for _ in range(tokens)]
            expected=[]
            for token in range(tokens):
                out=[]
                for row in range(rows):
                    value=incoming[token][row]
                    for col in range(cols):value=fma_bits(x[token][col][selectors[row][col]],weights[row][col],value)
                    out.append(value)
                expected.append(out)
            emit(1,0,0,0,0,0,0,0,0,0,0)
            for row in reversed(range(rows)):
                emit(0,1,bits(weights[row],16),bits(selectors[row],max(1,(alpha-1).bit_length())),0,0,0,0,0,0,0)
            for cycle in range(starts[-1]+stages+cols+2):
                bottom=[];bv=[];top=[];tv=[];right=[];rv=[];left=[];words=0
                for col in range(cols):
                    token=lookup.get(cycle-col);live=token is not None
                    bv.append(live);bottom.extend(x[token][col] if live else [0]*alpha);words+=int(live)*alpha
                    token=lookup.get(cycle-col-stages+1);live=token is not None
                    tv.append(live);top.extend(x[token][col] if live else [0]*alpha);forwarded+=int(live)*alpha
                assert words<=bw
                for row in range(rows):
                    token=lookup.get(cycle-row//cluster);left.append(incoming[token][row] if token is not None else 0)
                    token=lookup.get(cycle-row//cluster-cols+1);live=token is not None
                    rv.append(live);right.append(expected[token][row] if live else 0);checked+=int(live)
                emit(0,0,0,0,bits(bv,1),bits(bottom,16),bits(left,32),bits(rv,1),bits(right,32),bits(tv,1),bits(top,16))
    path.write_text('\n'.join(lines)+'\n')
    assert checked==1632 and forwarded==816*alpha
    return {'cycles':len(lines),'checked_fp32_outputs':checked,'checked_forwarded_fp16_words':forwarded,
        'cluster':cluster,'row_pipeline_stages':stages,'cases':cases}
