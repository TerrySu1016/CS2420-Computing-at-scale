"""Build the six-slide final presentation from audited research records."""
import csv, hashlib, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = Path(__file__).resolve().parent
NEW = ROOT / 'validation/results/lc_branch_20261201'
OLD = ROOT / 'validation/results/lc_20261201'
NAVY, BLUE, TEAL = '#17263B', '#2164AD', '#147D69'
INK, GRAY, LIGHT, PALE = NAVY, '#566171', '#F8F7F4', '#EAF0F6'
ORANGE, WHITE, GRID = '#C96B3C', '#FFFFFF', '#D8DDE3'


def text(value, x, y, w, h, size=18, bold=False, color=INK, **kw):
    return dict(type='text', text=value, x=x, y=y, w=w, h=h, size=size,
                bold=bold, color=color, **kw)


def table(values, x, y, widths, row_h=32, size=16, highlight_cols=None, highlight_rows=None):
    return dict(type='table', values=values, x=x, y=y, w=sum(widths),
                h=row_h*len(values), widths=widths, row_h=row_h, size=size,
                highlight_cols=highlight_cols or [], highlight_rows=highlight_rows or [])


def slide(kicker, title, subtitle='', bg=LIGHT):
    return dict(background=bg, elements=[
        text(kicker, 64, 49, 830, 22, 14, True, BLUE),
        text(title, 64, 78, 836, 61, 31, True),
        *([text(subtitle, 64, 143, 835, 32, 17, False, GRAY)] if subtitle else [])
    ])


def main():
    summary=json.loads((NEW/'summary.json').read_text())
    assert summary['status']=='completed' and len(summary['records'])==34
    rows=summary['main75'];assert sum(r['gates'] for r in rows)==9
    def data(model):return next(r for r in rows if r['model']==model)
    inputs=[NEW/'summary.json',NEW/'downstream/summary.json',
            OLD/'REPORT.md',OLD/'bandwidth_area_time.csv',
            ROOT/'paper/lc_20261201/table_fixed.tex']
    with (OLD/'bandwidth_area_time.csv').open(newline='') as f:
        hardware=next(r for r in csv.DictReader(f) if r['tokens']=='128' and r['activation_words_per_cycle']=='24')
    cycles=[int(hardware[k]) for k in ['dense_array_run_cycles','lc_array_run_cycles','lc_fixed_array_run_cycles']]
    assert cycles==[568,438,435]
    cover=dict(background=NAVY,elements=[
        text('Linear-Combination Column Combining',64,65,835,72,37,True,'#F4F5F8'),
        text('One-shot Transformer compression for systolic arrays',64,145,835,40,22,False,'#BCC8D9'),
        text('Team 5  ·  CS 2420 Computing at Scale  ·  Final presentation',64,192,835,31,18,True,'#F4F5F8'),
        text('Results through December 1, 2026',64,232,835,26,15,False,'#BCC8D9'),
        text('Near-dense quality with 25% fewer decoder-block tiles',64,287,835,44,23,True,'#8CDBC8')])
    for i,(name,email,asset) in enumerate([
        ('Terry Su','terrysu@g.harvard.edu','terry'),
        ('Simon Kang','skang2@g.harvard.edu','simon'),
        ('Kyle Wang','kylewang@g.harvard.edu','kyle'),
        ('Mark Hu','markhu@g.harvard.edu','mark')]):
        x=64+214*i
        cover['elements'] += [dict(type='image',path=f'assets/{asset}.png',x=x,y=366,w=100,h=118),
                              text(name,x,493,208,22,17,True,'#F4F5F8'),
                              text(email,x,516,208,21,12.5,False,'#BCC8D9')]
    # Leave a clear bottom margin while retaining the supplied four-person cover.
    for e in cover['elements']:
        if e['y']>=366:e['y']-=28
    cover['notes']=(
        'About 25 seconds. We study linear-combination column combining for Transformer systolic arrays. '
        'Our goal is to remove scheduled decoder-block tiles while retaining language-model quality, using calibration '
        'but no gradient recovery training. We now have completed results on OPT-125M, OPT-350M and OPT-1.3B. '
        'The 25% number refers to decoder-block linear tile work, not whole-model wall time.\n\n'
        'Source: validation/results/lc_branch_20261201/REPORT.md. Portraits, names and emails come from the supplied '
        'Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu-3 (1).pdf. The presentation date is not inferred from the Canvas screenshot.')

    s2=slide('Problem and method','LC keeps mixed input contributions',
             'Goal: remove 25% of decoder-block tiles using calibration only')
    s2['elements'] += [
        text('Ordinary CC',64,193,204,27,20,True),
        text('Linear-combination CC',284,193,228,27,20,True),
        table([['Row','Chosen input'],['1','x₁'],['2','x₂'],['3','x₁']],64,232,[55,145],32,17),
        table([['Row','Chosen input'],['1','x₁ + c x₂'],['2','x₁ − c x₂'],['3','x₁']],284,232,[55,173],32,17,highlight_cols=[1]),
        text('Both store one coefficient per row and pair',64,378,452,30,18,True),
        text('Example: 2x₁ + 2x₂ = 2(x₁ + x₂)',64,419,452,30,19,True,TEAL),
        text('LC uses a 2-bit selector and shared precomputation',64,463,452,32,13.5,False,GRAY),
        text('1. Match the packing',558,194,336,27,20,True),
        text("Reuse CC's groups and per-layer\ntile budgets.",558,227,336,58,18),
        text('2. Fit once on calibration',558,300,336,27,20,True),
        text('Search one shared c per pair, then\nsolve joint constrained least squares.',558,333,336,58,18),
        text('3. Execute the stored format',558,406,336,27,20,True),
        text('FP16 coefficients, scales and pre-adds.\nNo gradient recovery.',558,440,336,58,18)
    ]
    s2['notes']=(
        'About 65 seconds. In our tiled array schedule, isolated zeros do not remove a scheduled tile. '
        'Column combining packs input columns so fewer tiles remain. Ordinary CC retains one member of a pair in each output row. '
        'LC also allows a shared sum or difference stream. For example, 2xa plus 2xb is represented by one coefficient 2 multiplying xa plus xb. '
        'The choice is row-specific, but c and its input arithmetic are shared across rows. '
        'We preserve RIA-style groups, the combined pair subset and CC layer allocation, then solve all selected constraints jointly. '
        'The fitted format has one FP16 coefficient and two selector bits per paired cell. Learned c adds one FP16 scale per pair. '
        'The primary evaluator includes FP16 scale and pre-add rounding. One-shot means calibration and one-time reconstruction with zero gradient updates.\n\n'
        'Sources: ccpack/lc.py; validation/lc_branch_20261201/PROTOCOL.md; paper/lc_branch_20261201/paper.tex, Sections 3.1-3.6. '
        'Original CC: Kung, McDanel and Zhang, ASPLOS 2019, https://www.eecs.harvard.edu/~htk/publication/2019-asplos-kung-mcdanel-zhang.pdf')

    s3=slide('Final model results','LC stays close to dense at 75% tile retention',
             'Three-seed means; matched groups and per-layer tile budgets')
    cc=[100*(data(m)['cc_wt']/data(m)['dense_wt']-1) for m in ['125m','350m','1.3b']]
    lc=[100*(data(m)['branch_wt']/data(m)['dense_wt']-1) for m in ['125m','350m','1.3b']]
    s3['elements'] += [dict(type='chart',x=56,y=188,w=525,h=236,
                           title='WikiText-2 PPL increase over dense (%)',kind='column',
                           categories=['OPT-125M','OPT-350M','OPT-1.3B'],
                           series=[dict(name='CC + LS',values=cc,color='#89939F'),
                                   dict(name='LC',values=lc,color=BLUE),
                                   dict(name='+10% gate',values=[10,10,10],color=ORANGE,line=True)],
                           minimum=-10,maximum=40,major=10,format='0.0',legend=True),
        text('9/9',635,184,257,72,52,True,TEAL),
        text('model / seed runs pass\nboth +10% PPL gates',635,260,263,60,20,True),
        text('≤ 4.02%',635,335,263,46,32,True,BLUE),
        text('largest PPL increase\non either corpus',635,383,263,54,18),
        text('OPT-350M task gains vs CC',635,448,263,24,15,True),
        text('PIQA +2.01 pp\nARC-Easy +2.48 pp',635,477,263,39,15,False,TEAL),
        table([['LC C4 PPL','125M','350M','1.3B'],
               ['3-seed mean',*[f"{data(m)['branch_c4']:.2f}" for m in ['125m','350m','1.3b']]]],
              64,448,[180,111,111,111],27,14.5,highlight_rows=[1])
    ]
    s3['footnote']='WikiText validation and a reused C4 development holdout. Tasks: full PIQA / ARC-Easy splits, seed 0.'
    s3['notes']=(
        'About 70 seconds. These are the supplied activation-normalized LC implementation, evaluated in its explicit packed FP16 format. '
        'The chart shows mean WikiText perplexity increase relative to dense across three calibration seeds. '
        'Ordinary CC increases perplexity by 23.95%, 32.48% and 14.34%; LC changes it by 1.62%, 3.67% and minus 0.72%. '
        'The corresponding mean WikiText PPL triples, dense / CC / LC, are 28.803 / 35.700 / 29.270 for 125M; '
        '22.788 / 30.190 / 23.625 for 350M; and 15.126 / 17.295 / 15.017 for 1.3B. '
        'Every one of the nine model/seed runs passes the predeclared +10% gate on both WikiText and C4. '
        'The largest observed individual PPL increase is 4.015%. Slightly lower PPL than dense is not evidence of improved general intelligence. '
        'The C4 holdout is 64 calibration-disjoint documents from a pinned training shard, not the official C4 validation set. '
        'On full PIQA and ARC-Easy at seed 0, 350M gains 2.013 and 2.483 percentage points over CC, with paired 95% intervals '
        '[0.707,3.373] and [1.221,3.746]. These are secondary development measurements, not an equivalence test against dense.\n\n'
        'Sources: validation/results/lc_branch_20261201/summary.json, main75; downstream/summary.json. '
        'All 34 supplemental fits and all 136 corpus/representation PPL measurements are included in the report. '
        'Error bars are omitted on this overview chart; all seed values and paired bootstrap intervals are in the report.')

    s4=slide('Mechanism and ablation','Simple shared directions retain most of the gain',
             'Fixed c = 1 removes the scale multiplier')
    s4['elements'] += [
        text('Matched reference LC ablation',64,192,420,28,20,True),
        table([['Model','Learned c','Fixed c = 1'],['125M','29.381','29.113'],
               ['350M','23.570','23.581'],['1.3B','15.115','15.015']],64,233,[115,135,155],35,17,highlight_cols=[2]),
        text('WikiText PPL, means of 3 seeds',64,384,405,25,15,False,GRAY),
        text('All 9 fixed-c runs pass both gates',64,420,425,31,19,True,TEAL),
        text('Same inverse-metric selection and joint fit.\nOnly c is fixed in this ablation.',64,464,425,38,14,False,GRAY),
        text('How many c candidates?',527,192,370,28,20,True)
    ]
    search=[]
    for method,points,label in [('grid',11,'11'),('grid',21,'21'),('grid',41,'41'),('grid',81,'81'),('refine',41,'Refined'),('alternate',41,'Alternating')]:
        r=next(r for r in summary['records'] if r['model']=='125m' and r['seed']==0 and r['rho']==.75 and r['c_method']==method and r['points']==points)
        search.append([label,f"{r['wt_ppl']:.3f}",f"{r['search_seconds']:.2f}"])
    s4['elements'] += [table([['Search','WT PPL','Search (s)']]+search,527,232,[114,112,142],25,14.5,highlight_rows=[3]),
                       text('41-point proxy: 0.119% above\nlocal refinement',527,418,368,48,17,True,BLUE),
                       text('Search takes 2.63% of fit time\nwith calibration moments cached',527,471,368,41,15)]
    s4['footnote']='Right: imported LC, OPT-125M, 75% retention, seed 0. Local refinement does not certify a global optimum.'
    s4['notes']=(
        'About 65 seconds. Two checks explain the gain. On the left, a matched ablation of our earlier inverse-metric reference '
        'fixes c to one while keeping the selector, groups, allocation and reconstruction protocol unchanged. '
        'Its perplexity remains very close to learned c, and all nine endpoints still pass both quality gates. '
        'This isolates the value of the mixed directions from the value of learning the scale. This ablation belongs to the earlier reference, '
        'not a claim that the imported branch itself used c=1. The right table tests the actual imported implementation: '
        '11,21,41,81 grid points, local golden-section refinement and alternating direction fitting. '
        'The 41-point proxy is 0.118567% above local refinement, and search is 0.9686 seconds out of a 36.7961-second fit '
        'with moments cached, or 2.6323%. More search does not consistently improve held-out PPL, so we keep the predeclared 41-point setting. '
        'A stronger axis-only control also fails the dual gate on all three 125M and 350M seeds, supporting the effect of mixed directions.\n\n'
        'Sources: paper/lc_20261201/table_fixed.tex; validation/results/lc_20261201/AXIS_CONTROL.md; '
        'validation/results/lc_branch_20261201/c_search.csv and summary.json.')

    s5=slide('Implemented systolic array','The array saves about 23% of compute cycles',
             '4 × 12 FP16/FP32 array, 128 tokens, 24 original input words per clock')
    s5['elements'] += [dict(type='chart',x=52,y=203,w=506,h=234,
                           title='Array-run cycles (lower is better)',kind='bar',
                           categories=['Dense','LC, learned c','LC, c = 1'],
                           series=[dict(name='Cycles',values=cycles,color=BLUE,
                                        point_colors=['#89939F',BLUE,TEAL])],
                           minimum=0,maximum=650,major=200,format='0',legend=False),
        text('Area and cycle tradeoff',591,198,308,28,20,True),
        table([['vs dense','Learned c','c = 1'],['Speedup','1.297×','1.306×'],
               ['Area ratio','1.275×','1.183×'],['Area-time gain','1.65%','9.37%']],591,241,[124,91,90],33,14.5,highlight_cols=[2]),
        text('Bandwidth determines the gain',591,393,308,28,17,True,BLUE),
        text('At 12 words/clock:\nLC takes 565 / 562 cycles\nversus 568 for dense.',591,427,308,68,17),
        text('Actual model operands: 56,784 outputs checked\nat RTL and again through the physical netlist',64,455,502,46,15.5)
    ]
    s5['footnote']='Clocked macro simulation + Nangate45 area estimates. External memory service, clock-tree synthesis and energy excluded.'
    s5['notes']=(
        'About 70 seconds. These are hardware simulation results, not GPU timing. We implemented a 4-by-12 weight-stationary '
        'FP16 multiply/FP32 accumulate systolic macro. At a common input cap of 24 original FP16 words per clock and 128 tokens, '
        'dense takes 568 array-run cycles, variable-c LC takes 438, and fixed-c LC takes 435. '
        'Those are 1.297x and 1.306x speedups. The same global-route compute-macro areas are 1.2754x and 1.1835x dense, '
        'so area-time improves by 1.65% and 9.37%, respectively. The fixed-scale result is a separate, quality-tested variant. '
        'Imported variable-c weights, selectors, scales and actual dense-model C4 activations pass 56,784 independent arithmetic-oracle '
        'output checks at RTL and again through the physical netlist. These cover six layer patches from two 125M seeds, four token counts '
        'and two issue intervals. At only 12 original words/clock, cycles become 565 and 562, versus 568 dense, and area-time is worse. '
        'The result therefore requires sufficient original-input bandwidth. Netlist replay is zero delay. This is not full-model silicon '
        'latency or energy, and it excludes external memory, bank conflicts and clock-tree synthesis.\n\n'
        'Sources: validation/results/lc_20261201/bandwidth_area_time.csv and HARDWARE_REPORT.md; '
        'validation/results/lc_branch_20261201/array/result.json and array/postphysical.json.')

    s6=slide('Conclusion and contribution','One-shot LC preserves quality on three OPT scales',bg=PALE)
    s6['elements'] += [
        text('More expressive packing',64,175,284,27,20,True,BLUE),
        text('Four shared input streams retain much more quality\nthan selecting only one original input per cell.',365,175,532,59,19),
        text('A low-cost implementation',64,248,286,27,20,True,BLUE),
        text('Fixed sum/difference streams retain the main gain\nwhile removing the scale multiplier.',365,248,532,59,19),
        text('A measured operating boundary',64,321,287,49,19,True,BLUE),
        text('The implemented array benefits when its feeder\ncan supply the original inputs fast enough.',365,321,532,59,19),
        text('Closest prior work',64,393,832,25,17,True),
        text('Kung et al., ASPLOS 2019\nCC for CNNs with retraining',64,428,255,43,14.5),
        text('SparseGPT, ICML 2023\nOne-shot weight reconstruction',350,428,258,43,14.5),
        text('LUT-GEMM, Park et al.\nShared input precomputation',642,428,257,43,14.5),
        text('Next: a second model family, fresh evaluation and memory-inclusive simulation',64,486,836,27,16,True,TEAL)
    ]
    s6['notes']=(
        'About 45 seconds. The conclusion is that a small input-direction dictionary can make one-shot column combining substantially '
        'more accurate on the tested OPT models. The fixed sum/difference form retains most of this improvement with lower circuit cost. '
        'The hardware study identifies the required input bandwidth rather than treating reduced tile counts as automatic system speedup. '
        'CC, least-squares reconstruction and shared precomputation all have prior art. Our contribution is the concrete four-stream CC '
        'execution format together with controlled quality experiments and an implemented cost boundary. We do not claim a new least-squares '
        'principle, universal Transformer superiority to CNNs, a monotonic scaling law or end-to-end accelerator speedup. '
        'The next confirmation should freeze the chosen format and test another model family on fresh evaluation data, then include memory '
        'and interconnect costs.\n\nReferences:\n'
        'Kung, McDanel and Zhang (ASPLOS 2019), Packing Sparse Convolutional Neural Networks for Efficient Systolic Array Implementations: '
        'Column Combining Under Joint Optimization. https://www.eecs.harvard.edu/~htk/publication/2019-asplos-kung-mcdanel-zhang.pdf\n'
        'Frantar and Alistarh (ICML 2023), SparseGPT. https://proceedings.mlr.press/v202/frantar23a.html\n'
        'Park et al., LUT-GEMM. https://arxiv.org/abs/2206.09557v4\n'
        'Additional boundaries discussed in the paper: GPTVQ, AQLM and RIA. The present study does not establish superiority over all of them.')

    slides=[cover,s2,s3,s4,s5,s6]
    for index,s in enumerate(slides,1):
        if index>1:
            s['elements'].append(text(s.get('footnote','Team 5 · CS 2420 Computing at Scale'),64,521,817,15,10.5,False,GRAY))
            s['elements'].append(text(str(index),896,520,24,15,11,False,GRAY,align='right'))
    deck=dict(title='Team 5 Final Presentation: One-Shot Linear-Combination Column Combining',
              width=960,height=540,font='Calibri',slides=slides,
              source_pdf='C:/Users/86138/Downloads/Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu-3 (1).pdf',
              source_sha256={str(p.relative_to(ROOT)).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs})
    (DEST/'deck_content.json').write_text(json.dumps(deck,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    (DEST/'Presenter_Notes.txt').write_text('\n\n'.join(f'SLIDE {i}\n{s["notes"]}' for i,s in enumerate(slides,1))+'\n',encoding='utf-8')
    print('Prepared six slides from audited results.')


if __name__=='__main__':main()
