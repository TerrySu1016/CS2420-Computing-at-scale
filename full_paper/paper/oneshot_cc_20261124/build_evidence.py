"""CPU-only replay, tables and figures for the completed research manuscript.

Run from any directory with Python, NumPy and Matplotlib. No model inference,
cloud launch, checkpoint mutation or new experimental selection occurs here.
"""
from pathlib import Path
import csv
import hashlib
import json
import math
import sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyArrowPatch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA, FIG, TABLE = [HERE / s for s in ('data', 'figures', 'tables')]
REPORT = ROOT / 'reports/research_complete_20261124'
for p in (DATA, FIG, TABLE, REPORT):
    p.mkdir(parents=True, exist_ok=True)
sources, checks = {}, []


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(name):
    p = ROOT / name
    sources[name] = {'sha256': sha(p), 'bytes': p.stat().st_size}
    return json.loads(p.read_text(encoding='utf-8'))


def check(name, value):
    checks.append({'check': name, 'passed': bool(value)})
    if not value:
        raise AssertionError(name)


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def export(name, rows):
    write_json(DATA / (name + '.json'), rows)
    if not rows:
        return
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with (DATA / (name + '.csv')).open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v) if isinstance(v, (list, dict)) else v for k, v in row.items()})


def verify_evidence(summary, parent):
    for name, expected in summary.get('evidence_sha256', {}).items():
        p = ROOT / name
        if not p.exists():
            p = parent / name
        if not p.exists():
            matches = list(parent.rglob(Path(name).name))
            if len(matches) == 1:
                p = matches[0]
        check('source hash: ' + p.relative_to(ROOT).as_posix(), p.exists() and sha(p) == expected)
        sources[p.relative_to(ROOT).as_posix()] = {'sha256': expected, 'bytes': p.stat().st_size}


def verify_metric(label, m):
    if not isinstance(m, dict):
        return
    if 'window_nll' in m and 'ppl' in m:
        a = np.array(m['window_nll'], dtype=np.float64)
        check(label + ': finite window losses and PPL replay', len(a) > 0 and np.isfinite(a).all() and
              math.isclose(math.exp(a.mean()), m['ppl'], rel_tol=1e-10))
    for k, v in m.items():
        if isinstance(v, dict):
            verify_metric(label + '/' + k, v)


def interval(a, b, seed=20261124):
    d = np.asarray(a) - np.asarray(b)
    rng = np.random.default_rng(seed)
    boot = d[rng.integers(len(d), size=(10000, len(d)))].mean(axis=1)
    return (100 * np.expm1(np.quantile(boot, [.025, .975]))).tolist()


def esc(text):
    return str(text).replace('_', r'\_').replace('%', r'\%').replace('&', r'\&')


def tab(name, cols, headers, rows):
    lines = [r'\begin{tabular}{' + cols + '}', r'\toprule', ' & '.join(headers) + r' \\', r'\midrule']
    lines += [' & '.join(map(str, row)) + r' \\' for row in rows]
    lines += [r'\bottomrule', r'\end{tabular}']
    (TABLE / (name + '.tex')).write_text('\n'.join(lines) + '\n', encoding='utf-8')


base = 'validation/results/'
scale = read(base + 'gcp_scale_20261121/summary.json')
matched = read(base + 'gcp_matched_20261121g/summary.json')
frontier = read(base + 'gcp_frontier_20261121h/summary.json')
rep = read(base + 'gcp_replication_20261121k/summary.json')
piqa = read(base + 'gcp_downstream_20261121m/summary.json')
vision = read(base + 'vision_cc_20261122/summary.json')
hw = read(base + 'buffered_systolic_final_20261124/summary.json')
cycles = read(base + 'buffered_systolic_final_20261124/cycles.json')
analytical = read(base + 'shared_feeder_20261123/cycles.json')
qroot = base + 'gcp_scale_matrix_20261123/qwen-final-20261124/'
q = read(qroot + 'result.json')
qcycles = read(qroot + 'cycles.json')
collection = read(qroot + 'collection.json')
check('Qwen final raw identity', sources[qroot + 'result.json']['sha256'] == collection['raw_sha256'])
check('Qwen campaign completed with zero gradient steps', q['status'] == 'completed' and q['gradient_updates'] == 0)
check('Integrated cycle log identity', sources[base+'buffered_systolic_final_20261124/cycles.json']['sha256'] == hw['cycles_sha256'])
for folder, summary in [('gcp_scale_20261121', scale), ('gcp_matched_20261121g', matched),
                        ('gcp_frontier_20261121h', frontier), ('gcp_replication_20261121k', rep),
                        ('gcp_downstream_20261121m', piqa)]:
    verify_evidence(summary, ROOT / base / folder)
verify_metric('Qwen dense', q['dense'])

# Only hashes actually available in the local records are rechecked. This does
# not claim that multi-gigabyte remote tensor payloads were downloaded again.
layer_rows, qrows, contrasts = [], [], []
for method, entry in q['methods'].items():
    check(method + ': all 28 layers completed', entry['status'] == 'completed' and len(entry['layers']) == 28 and
          [a['index'] for a in entry['layers']] == list(range(28)))
    verify_metric(method, entry['compressed'])
    for layer in entry['layers']:
        groups = layer.get('candidate_blocks')
        if groups is not None:
            check(method + f": layer {layer['index']} group partition", sorted(x for g in groups for x in g) == list(range(layer['shape'][1])))
        layer_rows.append(dict(method=method, **{k: v for k, v in layer.items()
            if k != 'method' and not isinstance(v, (list, dict))}, shape=layer['shape']))
    for ds, m in entry['compressed'].items():
        dense = q['dense'][ds]
        ci = interval(m['window_nll'], dense['window_nll'])
        qrows.append(dict(model=q['model']['model_id'], method=method, dataset=ds,
            dense_ppl=dense['ppl'], ppl=m['ppl'], delta_nll=m['nll_nats']-dense['nll_nats'],
            relative_ppl_percent=100*(m['ppl']/dense['ppl']-1), descriptive_relative_ppl_95_interval=ci,
            windows=m['windows'], scored_tokens=m['scored_tokens'], seed=11, role='development',
            parameters=q['actual_parameter_count'], dtype='bfloat16', gradient_updates=0))
for i in range(28):
    ls, no = (q['methods'][m]['layers'][i] for m in ('ria_w4_ls','ria_w4_no_ls'))
    check(f'Layer {i}: identical RIA LS/no-LS masks', ls['mask_sha256'] == no['mask_sha256'] and ls['candidate_blocks'] == no['candidate_blocks'])
    check(f'Layer {i}: identical covariance across all methods', len({m['layers'][i]['covariance_sha256'] for m in q['methods'].values()}) == 1)
for a, b in [('ria_w4_ls','channel_match_w4_ls'),('ria_w8_ls','channel_match_w8_ls'),
             ('ria_w4_ls','ria_w4_no_ls'),('ria_w4_ls','fixed_w4_ls'),('ria_w4_ls','wanda_w4_ls')]:
    for ds in q['dense']:
        x, y = [q['methods'][m]['compressed'][ds] for m in (a,b)]
        contrasts.append(dict(candidate=a,reference=b,dataset=ds,
            relative_ppl_percent=100*(x['ppl']/y['ppl']-1),
            descriptive_paired_95_interval_percent=interval(x['window_nll'],y['window_nll']),
            unit='C4 document / WikiText nonoverlapping window; descriptive only'))

protocol = []
for name in scale['evidence_sha256']:
    raw = read(name)
    verify_metric(name+'/dense', raw['dense'])
    for method in ('nm_ria_lsa_ls','nm_wanda_lsa_ls'):
        verify_metric(name+'/'+method, raw['methods'][method]['compressed'])
    if raw['model']['family'] == 'qwen2':
        equal = {k: raw['data'].get(k) == q['data'].get(k) for k in q['data']}
        check(raw['model']['model_id'] + ': same scale calibration/evaluation token identities', all(equal.values()))
        protocol.append(dict(model=raw['model']['model_id'], comparison_model=q['model']['model_id'], **equal,
                             same_dtype=raw['config']['dtype'] == q['config']['dtype']))
for name in rep['evidence_sha256']:
    raw = read(name)
    verify_metric(name+'/dense', raw['dense'])
    for method,m in raw['methods'].items():
        verify_metric(name+'/'+method, m.get('compressed', m.get('evaluation',{})))

for file, expected in vision['audit']['raw_endpoint_sha256'].items():
    p = ROOT / base / 'vision_cc_20261122' / file
    check('Vision endpoint identity: '+file, sha(p) == expected)
    sources[p.relative_to(ROOT).as_posix()] = {'sha256': expected,'bytes': p.stat().st_size}
check('Vision complete zero-gradient endpoints', vision['audit']['completed_endpoints'] == 26 and vision['audit']['zero_gradient_steps'])
for pair in hw['pairs']:
    check(f"Cycle pair {pair['id']}: ratio and stronger dense control", math.isclose(pair['cycle_speedup'], pair['dense_cycles']/pair['cc_cycles']) and
          pair['optimistic_dense_no_index_install_cycles'] == pair['dense_cycles']-48)
check('Physical setup and hold at target clock', all(float(p['physical']['worst_slack_ns']) >= 0 and float(p['physical']['hold_slack_ns']) >= 0 for p in hw['physical']))

seqrows = []
seq_audit = read(base+'gcp_sequential_20261122a/summary_audit.json')
for rec in seq_audit['records']:
    name = base+'gcp_sequential_20261122a/'+rec['file']
    raw = read(name)
    check('Sequential raw identity: '+rec['file'], sources[name]['sha256'] == rec['sha256'])
    for method,m in raw['methods'].items():
        verify_metric(rec['file']+'/'+method,m['evaluation'])
        for ds, v in m['evaluation'].items():
            if isinstance(v, dict) and 'ppl' in v:
                seqrows.append(dict(source=name,model=raw['model']['model_id'],method=method,dataset=ds,ppl=v['ppl'],
                                    role='development; distinct all-linear directional-code protocol'))

scale_rows = list(scale['rows'])
for row in qrows:
    if row['method'] in ('ria_w4_ls','wanda_w4_ls'):
        scale_rows.append(dict(row, family='qwen2',method={'ria_w4_ls':'nm_ria_lsa_ls','wanda_w4_ls':'nm_wanda_lsa_ls'}[row['method']]))
exports = dict(scale_quality=scale_rows,qwen7b_ablations=qrows,qwen7b_contrasts=contrasts,
    qwen7b_layer_audit=layer_rows,scale_protocol_identity=protocol,
    matched_static_work=matched['rows'],quality_frontier=frontier['points'],quality_frontier_gates=frontier['quality_gates'],
    opt13b_confirmation=rep['rows'],piqa=piqa['rows'],piqa_contrasts=piqa['contrasts'],
    vision_quality=vision['rows'],vision_contrasts=vision['contrasts'],rtl_cycles=cycles,rtl_pairs=hw['pairs'],
    physical_estimates=[dict(cc=p['cc'],**p['physical']) for p in hw['physical']],
    analytical_six_model_cycles=analytical,analytical_qwen7b_cycles=qcycles,sequential_negative_screen=seqrows)
for name, rows in exports.items():
    export(name, rows)

# Readable tables used directly by the manuscript.
model_order = ['facebook/opt-125m','facebook/opt-1.3b','facebook/opt-2.7b','Qwen/Qwen2.5-0.5B','Qwen/Qwen2.5-1.5B','Qwen/Qwen2.5-3B','Qwen/Qwen2.5-7B']
short = {m:m.split('/')[-1].replace('opt-','OPT-').replace('Qwen2.5-','Qwen-') for m in model_order}
scale_tab=[]
for model in model_order:
    rr={r['dataset']:r for r in scale_rows if r['model']==model and r['method']=='nm_ria_lsa_ls'}
    a,b=rr['wikitext_validation'],rr['c4_development']
    scale_tab.append([short[model],f"{a['dense_ppl']:.3f}",f"{a['ppl']:.3f}",f"{a['relative_ppl_percent']:+.2f}",
                      f"{b['dense_ppl']:.3f}",f"{b['ppl']:.3f}",f"{b['relative_ppl_percent']:+.2f}"])
tab('scale','lrrrrrr',['Model',r'WT dense',r'WT CC',r'$\Delta\%$',r'C4 dense',r'C4 CC',r'$\Delta\%$'],scale_tab)
qlabel={'ria_w4_ls':'RIA + LS, 3:4','wanda_w4_ls':'Wanda + LS, 3:4','fixed_w4_ls':'Fixed + LS, 3:4',
        'ria_w4_no_ls':'RIA, no LS, 3:4','ria_w8_ls':'RIA + LS, 7:8',
        'channel_match_w4_ls':'Channel + LS (3:4 work)','channel_match_w8_ls':'Channel + LS (7:8 work)'}
qt=[]
for method in q['methods']:
    a,b=[next(r for r in qrows if r['method']==method and r['dataset']==ds) for ds in ('wikitext_validation','c4_development')]
    qt.append([qlabel[method],f"{a['ppl']:.4f}",f"{a['relative_ppl_percent']:+.3f}",f"{b['ppl']:.4f}",f"{b['relative_ppl_percent']:+.3f}"])
tab('qwen7b','lrrrr',['Method','WT PPL',r'$\Delta\%$','C4 PPL',r'$\Delta\%$'],qt)
tab('replication','lrrrr',['Seed','Dense','CC + LS','Channel','Wider channel'],[[r['seed'],f"{r['dense_ppl']:.4f}",f"{r['cc_ppl']:.4f}",f"{r['matched_channel_ppl']:.4f}",f"{r['wider_channel_ppl']:.4f}"] for r in rep['rows'] if r['dataset']=='c4_confirmation'])
tab('piqa','lrrr',['Method','Correct',r'Raw (\%)',r'Normalized (\%)'],[[{'dense':'Dense','nm_ria_lsa_ls':'CC + LS','channel_obs_w8_ls':'Channel','channel_obs_w16_ls':'Wider channel'}[r['method']],f"{r['correct']['acc']}/1838",f"{r['accuracy_percent']['acc']:.3f}",f"{r['accuracy_percent']['acc_norm']:.3f}"] for r in piqa['rows']])
vt=[]
for r in vision['rows']:
    ci=next(c['descriptive_95_interval_pp'] for c in vision['contrasts'] if c['kind']=='dense_minus_method' and c['seed']=='mean' and c['model']==r['model'] and c['method']==r['method'] and c['budget']==r['target_mac_saving'])
    vt.append(['ConvNeXt' if r['model'].startswith('convnext') else 'DeiT',f"{100*r['actual_mac_saving']:.3f}",{'cc_wanda':'CC','cc_wanda_ls':'CC + LS','channel_wanda_ls':'Channel + LS'}[r['method']],f"{100*r['mean_accuracy']:.3f}",f"{r['drop_pp']:.3f}",f'[{ci[0]:.3f}, {ci[1]:.3f}]'])
tab('vision','lrlrrl',['Model',r'MAC saved (\%)','Method',r'Top-1 (\%)','Loss (pp)',r'95\% interval (pp)'],vt)
rt=[]
for n in (1,8,32):
    p=next(r for r in hw['pairs'] if r['tokens']==n and r['issue_interval']==1 and not r['source_stalls'])
    rt.append([n,p['dense_run_cycles'],p['cc_run_cycles'],p['dense_cycles'],p['cc_cycles'],f"{p['cycle_speedup']:.4f}",f"{p['speedup_vs_dense_no_index_install']:.4f}"])
tab('rtl','rrrrrrr',['Tokens','Dense run','CC run','Dense total','CC total','Speedup',r'Free-index dense$^{*}$'],rt)
tab('physical','lrrr',['Design',r'Cell area ($\mu$m$^2$)','Setup (ns)','Hold (ns)'],[['Indexed dense' if not p['cc'] else 'CC',f"{p['physical']['cell_area_um2']:.1f}",f"{float(p['physical']['worst_slack_ns']):.3f}",f"{float(p['physical']['hold_slack_ns']):.3f}"] for p in hw['physical']])

# Consistent, vector, colorblind-friendly publication figures.
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.spines.top':False,'axes.spines.right':False,
                     'pdf.fonttype':42,'ps.fonttype':42,'savefig.bbox':'tight'})
blue, orange, green, gray = '#0072B2','#D55E00','#009E73','#6B7280'


def save(fig, name):
    fig.savefig(FIG/(name+'.pdf'))
    fig.savefig(FIG/(name+'.png'), dpi=200)
    plt.close(fig)


fig,axes=plt.subplots(1,2,figsize=(7.1,2.7),sharey=False)
for ax,family in zip(axes,('opt','qwen2')):
    for method,color,marker,label in [('nm_ria_lsa_ls',blue,'o','RIA grouping + LS'),('nm_wanda_lsa_ls',orange,'s','Wanda grouping + LS')]:
        rr=sorted([r for r in scale_rows if r['family']==family and r['dataset']=='c4_development' and r['method']==method],key=lambda r:r['parameters'])
        xs=np.array([r['parameters']/1e9 for r in rr]);ys=np.array([r['relative_ppl_percent'] for r in rr]);cis=np.array([r['descriptive_relative_ppl_95_interval'] for r in rr])
        ax.errorbar(xs,ys,yerr=np.vstack((ys-cis[:,0],cis[:,1]-ys)),fmt=marker+'-',color=color,lw=1.5,capsize=3,label=label)
    ax.set_xscale('log');ax.set_xticks(xs, [f'{x:.2g}' for x in xs]);ax.set_xlabel('Parameters (billions; log spacing)');ax.set_title('OPT (FP16)' if family=='opt' else 'Qwen2.5 (BF16)');ax.grid(axis='y',alpha=.2)
    ax.set_ylabel('C4 PPL increase vs own dense (%)')
axes[0].legend(fontsize=7,loc='upper right');fig.tight_layout();save(fig,'scale_quality')

fig,ax=plt.subplots(figsize=(7.1,3.1))
methods=list(q['methods']);y=np.arange(len(methods))
for offset,ds,color,label in [(-.17,'wikitext_validation',blue,'WikiText validation'),(.17,'c4_development',orange,'C4 development')]:
    rr=[next(r for r in qrows if r['method']==m and r['dataset']==ds) for m in methods]
    vals=np.array([r['relative_ppl_percent'] for r in rr]);ci=np.array([r['descriptive_relative_ppl_95_interval'] for r in rr])
    ax.barh(y+offset,vals,height=.3,color=color,label=label,alpha=.88)
    ax.errorbar(vals,y+offset,xerr=np.vstack((vals-ci[:,0],ci[:,1]-vals)),fmt='none',ecolor='#222222',capsize=2,lw=.7)
ax.set_yticks(y,[qlabel[m] for m in methods]);ax.invert_yaxis();ax.set_xlabel('PPL increase vs dense (%)');ax.grid(axis='x',alpha=.2);ax.legend(fontsize=8);fig.tight_layout();save(fig,'qwen7b_ablations')

fig,axes=plt.subplots(1,2,figsize=(7.1,2.9),sharey=True)
for ax,model in zip(axes,['convnext_base.fb_in1k','deit_base_patch16_224.fb_in1k']):
    for j,(method,color,label) in enumerate([('cc_wanda',gray,'CC without LS'),('cc_wanda_ls',blue,'CC + LS'),('channel_wanda_ls',orange,'Channel + LS')]):
        rr=[r for r in vision['rows'] if r['model']==model and r['method']==method];rr.sort(key=lambda r:r['target_mac_saving'])
        ci=np.array([next(c['descriptive_95_interval_pp'] for c in vision['contrasts'] if c['kind']=='dense_minus_method' and c['seed']=='mean' and c['model']==model and c['method']==method and c['budget']==r['target_mac_saving']) for r in rr]);vals=np.array([r['drop_pp'] for r in rr]);xs=np.arange(2)+(j-1)*.24
        ax.bar(xs,vals,width=.22,color=color,label=label);ax.errorbar(xs,vals,yerr=np.vstack((vals-ci[:,0],ci[:,1]-vals)),fmt='none',ecolor='#333333',capsize=2,lw=.7)
    ax.set_xticks([0,1],['5%','10%']);ax.set_title('ConvNeXt-Base' if model.startswith('convnext') else 'DeiT-Base');ax.set_xlabel('Whole-model static MAC saving');ax.grid(axis='y',alpha=.2)
axes[0].set_ylabel('Top-1 accuracy loss (percentage points)');axes[0].legend(fontsize=7);fig.tight_layout();save(fig,'vision_quality')

fig,axes=plt.subplots(1,2,figsize=(7.1,2.9),sharey=True)
for ax,family in zip(axes,('opt','qwen')):
    for k,model in enumerate(m for m in model_order if ('opt' in m)==(family=='opt')):
        rr=[r for r in analytical+qcycles if r['model']==model and r['method'] in ('nm_ria_lsa_ls','ria_w4_ls') and r['layout']=='shared' and r['config']['rows']==128 and r['tokens']==2048 and r['config']['input_words'] in (128,192,256)]
        rr.sort(key=lambda r:r['config']['input_words']);ax.plot([r['config']['input_words'] for r in rr],[-r['cycle_change_percent'] for r in rr],'o-',label=short[model])
    ax.axhline(0,color='black',lw=.7);ax.grid(alpha=.2);ax.set_xticks([128,192,256]);ax.set_xlabel('Input service (16-bit words / clock)');ax.set_title('OPT' if family=='opt' else 'Qwen2.5');ax.legend(fontsize=7,loc='lower right')
axes[0].set_ylabel('Conditional linear-cycle reduction (%)');fig.tight_layout();save(fig,'bandwidth_boundary')

fig,(ax,bx)=plt.subplots(1,2,figsize=(7.1,3.0),gridspec_kw={'width_ratios':[1.45,1]})
rr=[next(r for r in cycles if r['tokens']==32 and r['issue_interval']==1 and not r['source_stalls'] and r['cc']==cc) for cc in (False,True)]
bottom=np.zeros(2)
for fields,label,color in [(['source_word_cycles'],'Input fill',gray),(['initial_psum_cycles','output_cycles'],'Partial sums',green),(['map_cycles','weight_cycles','fill_control_cycles'],'Installation','#CC79A7'),(['run_cycles'],'Systolic run',blue)]:
    vals=np.array([sum(r[f] for f in fields) for r in rr]);ax.bar(['Indexed dense','CC'],vals,bottom=bottom,label=label,color=color,width=.55);bottom+=vals
for i,total in enumerate(bottom):ax.text(i,total+20,str(int(total)),ha='center',fontsize=8)
ax.set_ylim(0,2050);ax.set_ylabel('Measured simulated cycles (32 tokens)');ax.legend(fontsize=7,loc='center left',bbox_to_anchor=(0,.43));ax.grid(axis='y',alpha=.15)
xx=[1,8,32]
pp=[next(r for r in hw['pairs'] if r['tokens']==n and r['issue_interval']==1 and not r['source_stalls']) for n in xx]
bx.plot(xx,[p['cycle_speedup'] for p in pp],'o-',color=blue,label='Indexed dense / CC')
bx.plot(xx,[p['speedup_vs_dense_no_index_install'] for p in pp],'s--',color=orange,label='Free-index dense / CC*');bx.axhline(1,color='black',lw=.7);bx.set_xticks(xx);bx.set_xlabel('Tokens');bx.set_ylabel('Common-clock total speedup');bx.legend(fontsize=7,loc='upper right');bx.grid(alpha=.2);fig.tight_layout();save(fig,'rtl_boundary')

fig,ax=plt.subplots(figsize=(7.1,2.4));ax.set_xlim(0,12);ax.set_ylim(0,4);ax.axis('off')
ax.text(.05,3.8,'Dense calibration',weight='bold',fontsize=10);ax.text(.05,3.25,'Group columns\nChoose one deletion / row\nFit retained weights once',fontsize=8,va='top')
ax.text(3.35,3.8,'Four logical inputs',weight='bold',fontsize=9)
for i in range(4):
    for j in range(4):
        dead=j==i;ax.add_patch(Rectangle((3.5+j*.48,1+i*.45),.42,.38,facecolor='#EEEEEE' if dead else blue,edgecolor='white'))
        ax.text(3.71+j*.48,1.19+i*.45,'0' if dead else 'w',color=gray if dead else 'white',ha='center',va='center',fontsize=8)
ax.text(3.45,.65,'Row-dependent deletions',fontsize=7)
ax.add_patch(FancyArrowPatch((5.65,2),(6.5,2),arrowstyle='->',mutation_scale=15))
ax.text(6.5,3.8,'Three physical lanes',weight='bold',fontsize=9)
for i in range(4):
    for lane in range(3):
        select=lane>=i;logical=lane+int(select)
        ax.add_patch(Rectangle((6.65+lane*.66,1+i*.45),.59,.38,facecolor=green,edgecolor='white'))
        ax.text(6.945+lane*.66,1.19+i*.45,f'w{logical}',color='white',ha='center',va='center',fontsize=8)
ax.text(6.5,.62,'Lane j selects input j or j+1',fontsize=7)
ax.text(9.15,3.15,'Quality: GPU PPL / tasks\n\nCost: schedule + RTL cycles\n\nNo gradient recovery',fontsize=8,va='top')
ax.add_patch(FancyArrowPatch((2.5,2),(3.25,2),arrowstyle='->',mutation_scale=15));save(fig,'method')

inventory=[]
for folder in ('validation','reports','hardware','cluster'):
    for p in sorted((ROOT/folder).rglob('*.md')):
        if REPORT in p.parents or p.name.lower()=='skill.md':
            continue
        inventory.append(dict(path=p.relative_to(ROOT).as_posix(),kind='existing report or protocol',bytes=p.stat().st_size,sha256=sha(p)))
export('report_protocol_inventory',inventory)
write_json(DATA/'source_manifest.json',sources)
audit={'status':'passed','checks':checks,'count':len(checks),'source_files':len(sources),
       'new_model_inference':False,'new_gpu_jobs':False,'bootstrap_replicates':10000,'bootstrap_seed':20261124,
       'scope':'Saved numeric evidence replay; raw tensor payloads and full external EDA archive are not re-downloaded by this script.',
       'generator_sha256':sha(Path(__file__))}
write_json(DATA/'audit.json',audit)
write_json(DATA/'headline_facts.json',{'qwen7b':qrows,'qwen7b_runtime_seconds':q['seconds'],'qwen7b_peak_mib':q['peak_allocated_MiB'],
    'qwen7b_gradient_updates':q['gradient_updates'],'opt_confirmation':rep['rows'],
    'hardware_evidence_level':hw['hardware_evidence_level'],'physical_area_ratio':hw['area_ratio'],
    'unrun_model':'facebook/opt-6.7b; A100 80 GB capacity stockout; no endpoint'})
print(json.dumps({'audit_checks':len(checks),'source_files':len(sources),'tables':len(list(TABLE.glob('*.tex'))),
    'figures':len(list(FIG.glob('*.pdf'))),'exports':len(exports),'status':'passed'}))
