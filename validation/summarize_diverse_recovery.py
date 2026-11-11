"""Audit complete unique-data trajectories and evaluate the frozen dev gate."""
import json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from validation.prepare_phase3 import digest

ledger=ROOT/'validation/results/diverse_recovery.jsonl'
raw=list(map(json.loads,ledger.read_text().splitlines()))
complete=[r for r in raw if r['status']=='completed']
assert len(complete)==3 and not any(r['status']=='failed' for r in raw)
launch=json.loads((ROOT/'validation/diverse_recovery_launch.json').read_text())
for path,sha in {**launch['source_sha256'],**launch['asset_sha256']}.items():assert digest(ROOT/path)==sha,path
dense={'validation':28.8028297551,'c4_development':23.2695885065}
by={r['config']['mode']:r for r in complete};steps=[256,1024,2560]
rows=[]
for mode,r in by.items():
    assert r['optimizer_updates']==2560 and r['skipped_updates']==0
    assert r['launch_sha256']==digest(ROOT/'validation/diverse_recovery_launch.json')
    assert [e['updates'] for e in r['endpoints']]==steps
    for e in r['endpoints']:
        assert digest(ROOT/e['endpoint_path'])==e['endpoint_sha256']
        assert e['input_tokens']==e['updates']*4096 and e['prediction_targets']==e['updates']*8*511
        assert e['frozen_parameters_unchanged'] and e['masked_weights_remain_zero']
        for result in e['after'].values():
            assert abs(math.log(result['ppl'])-np.mean(result['window_nll']))<2e-7
        rows.append({'mode':mode,'updates':e['updates'],'input_tokens':e['input_tokens'],
                     'wt_ppl':e['after']['validation']['ppl'],'c4_ppl':e['after']['c4_development']['ppl'],
                     'training_seconds':e['training_seconds'],'peak_MiB':e['training_peak_allocated_MiB'],
                     'endpoint_sha256':e['endpoint_sha256']})

gates=[];pairs=[]
for index,step in enumerate(steps):
    cc=by['cc']['endpoints'][index]['after']
    controls={m:by[m]['endpoints'][index]['after'] for m in ['graph_fine','graph_kl']}
    best=min(controls,key=lambda m:sum(math.log(controls[m][k]['ppl']) for k in dense))
    ratios={k:cc[k]['ppl']/dense[k] for k in dense}
    gm=math.exp(sum(math.log(cc[k]['ppl']/controls[best][k]['ppl']) for k in dense)/2)
    beats=all(cc[k]['ppl']<v[k]['ppl'] for v in controls.values() for k in dense)
    passed=max(ratios.values())<=1.1 and gm<=.98 and beats
    gates.append({'updates':step,'dense_ratios':ratios,'stronger_control_by_gm':best,
                  'cc_to_stronger_control_gm_ppl_ratio':gm,'beats_both_each_dataset':beats,
                  'development_gate_pass':passed})
    for mode,control in controls.items():
        delta=np.array(cc['c4_development']['window_nll'])-np.array(control['c4_development']['window_nll'])
        assert len(delta)==64
        rng=np.random.default_rng(242116)
        draws=np.exp(delta[rng.integers(0,len(delta),(20000,len(delta)))].mean(1))
        pairs.append({'updates':step,'comparator':mode,'c4_ppl_ratio':float(np.exp(delta.mean())),
                      'descriptive_development_95pct_interval':np.quantile(draws,[.025,.975]).tolist()})

out=ROOT/'validation/figures/diverse_recovery';out.mkdir(parents=True,exist_ok=True)
fig,axes=plt.subplots(1,2,figsize=(10,4.2))
labels={'cc':'CC, cheap OBS + LS','graph_fine':'Graph, fine sensitivity','graph_kl':'Graph, KL sensitivity'}
for mode in labels:
    rr=sorted([r for r in rows if r['mode']==mode],key=lambda r:r['updates'])
    for ax,key in zip(axes,['wt_ppl','c4_ppl']):ax.plot([r['input_tokens']/2**20 for r in rr],[r[key] for r in rr],marker='o',label=labels[mode])
for ax,key,title in zip(axes,dense,['WikiText-2 validation','C4 development (64 documents)']):
    ax.axhline(dense[key],color='gray',ls=':',label='Original dense')
    ax.axhline(1.1*dense[key],color='black',ls='--',label='Dense +10% gate')
    ax.set_xlabel('Unique recovery input tokens (Mi tokens)');ax.set_ylabel('Perplexity (lower is better)')
    ax.set_title(title);ax.set_xticks([1,4,10]);ax.grid(alpha=.2)
axes[1].legend(fontsize=7)
fig.suptitle('Fixed masks, equal unique data and optimizer updates',fontsize=13)
fig.tight_layout();fig.savefig(out/'unique_data_curve.png',dpi=180);fig.savefig(out/'unique_data_curve.svg');plt.close(fig)

table=['| Method | Input tokens | WT PPL | C4 development PPL | Training seconds |',
       '|---|---:|---:|---:|---:|']
for r in sorted(rows,key=lambda r:(r['updates'],r['mode'])):
    table.append(f"| {labels[r['mode']]} | {r['input_tokens']:,} | {r['wt_ppl']:.5f} | {r['c4_ppl']:.5f} | {r['training_seconds']:.1f} |")
summary={'status':'audited','completed_trajectories':3,'fixed_endpoint_count':9,
         'launch_sha256':digest(ROOT/'validation/diverse_recovery_launch.json'),'ledger_sha256':digest(ledger),
         'rows':rows,'gates':gates,'descriptive_c4_pairs':pairs,
         'earliest_promoted_updates':next((g['updates'] for g in gates if g['development_gate_pass']),None),
         'confirmation_opened':False}
(ROOT/'validation/results/diverse_recovery_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
text='''# Unique-data recovery: completed comparison

Three complete trajectories and nine fixed endpoints were audited. All methods
use the same unique data prefix, batch size, optimizer schedule and update
count. This is development evidence; the reserved confirmation remains sealed.

'''+ '\n'.join(table)+ '\n\n## Frozen gate\n\n'
for g in gates:
    text+=f"- {g['updates']} updates: dense ratios {g['dense_ratios']}; CC / stronger graph geometric-mean PPL ratio {g['cc_to_stronger_control_gm_ppl_ratio']:.6f}; development gate **{g['development_gate_pass']}**.\n"
text+='''
## Interpretation

The old 4M repeated-data experiment and this unique-data experiment have
different exposure schedules. The new trajectories extend the original 1M
prefix with fresh unique documents; they do not repeat documents. Nevertheless,
more unique data need not improve the fixed recovery recipe. This experiment
does not isolate the cause: optimizer settings, dropout, 512-token training
contexts, domain distribution and parameters outside decoder linear weights all remain
possible contributors. Do not infer that all recovery training is ineffective.

The two graph controls receive LS compensation and their own sensitivity
allocations at 6,366 static-linear tiles. CC uses 6,246 tiles; multiplying by
the previous 1.02105924 macro premium approximately matches that static cost.
The [new schedule study](ARRAY_SCHEDULE_REPORT.md) shows that this proxy is
insufficient for a latency or whole-array efficiency claim. These comparisons
establish quality under the stated static budget, not measured acceleration.

All nine endpoint files, frozen source/assets, token counts, masks and frozen
parameters passed audit. Per-window NLL reproduces each PPL. The C4 intervals
in the numerical summary are descriptive paired document bootstrap intervals
(20,000 draws, seed 242116), conditioned on these development pipelines. They
are not confirmatory significance tests and do not cover new random seeds.

The microbatch-4 implementation differs from older microbatch-1 historical
runs, so all controls were rerun here. A CPU test and actual-model resource
probe verify that intermediate FP16 deployment evaluation restores FP32
training weights and RNG. An initial preflight bookkeeping error (missing
detach before a tensor hash) is preserved; it occurred after resource-test
updates, before any quality evaluation, and was fixed before the study launch.

- [Frozen protocol](DIVERSE_RECOVERY_PROTOCOL.md)
- [Data and exclusions](diverse_recovery_data.json)
- [Launch and exact control records](diverse_recovery_launch.json)
- [Raw endpoint ledger](results/diverse_recovery.jsonl)
- [Audited numerical summary](results/diverse_recovery_summary.json)
- [Quality curves](figures/diverse_recovery/unique_data_curve.png)
- [Separately declared teacher-recovery follow-up](TEACHER_RECOVERY_PROTOCOL.md)
'''
(ROOT/'validation/DIVERSE_RECOVERY_REPORT.md').write_text(text,encoding='utf8')
print('AUDITED UNIQUE DATA',summary['earliest_promoted_updates'],flush=True)
