"""Audit all four fixed teacher/CE trajectories before judging the dev gate."""
import json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

def main():
    ledger=ROOT/'validation/results/teacher_recovery.jsonl'
    raw=list(map(json.loads,ledger.read_text().splitlines()))
    complete=[r for r in raw if r['status']=='completed']
    assert len(complete)==4 and not any(r['status']=='failed' for r in raw),'All four arms must finish'
    launch_path=ROOT/'validation/teacher_recovery_launch.json'
    launch=json.loads(launch_path.read_text())
    for path,sha in {**launch['source_sha256'],**launch['asset_sha256']}.items():assert digest(ROOT/path)==sha,path
    by={(r['config']['mode'],r['config']['objective']):r for r in complete}
    assert set(by)=={('cc','kl'),('graph_fine','kl'),('graph_kl','kl'),('cc','ce')}
    dense={'validation':28.8028297551,'c4_development':23.2695885065}
    rows=[];gates=[];pairs=[]
    for key,r in by.items():
        assert r['optimizer_updates']==1024 and r['skipped_updates']==0
        assert r['launch_sha256']==digest(launch_path)
        assert r['dropout_disabled'] and r['microbatch']==2 and r['accumulation']==4
        assert [e['updates'] for e in r['endpoints']]==[256,1024]
        for e in r['endpoints']:
            assert digest(ROOT/e['endpoint_path'])==e['endpoint_sha256']
            assert e['input_tokens']==e['updates']*4096 and e['prediction_positions']==e['updates']*8*511
            assert e['mask_preserved'] and e['frozen_parameters_unchanged'] and e['skipped_updates']==0
            checkpoint=next(x for x in raw if x['status']=='checkpoint' and x['config']==r['config'] and x['endpoint']['updates']==e['updates'])
            assert checkpoint['endpoint']==e
            for result in e['after'].values():
                assert abs(math.log(result['ppl'])-np.mean(result['window_nll']))<2e-7
            rows.append({'mode':key[0],'objective':key[1],'updates':e['updates'],'input_tokens':e['input_tokens'],
                'wt_ppl':e['after']['validation']['ppl'],'c4_ppl':e['after']['c4_development']['ppl'],
                'training_seconds_including_teacher':e['training_seconds_including_teacher'],
                'peak_MiB':e['peak_allocated_MiB'],'endpoint_sha256':e['endpoint_sha256']})
    assert len({r['training_prefix_sha256'] for r in complete})==1
    for index,step in enumerate([256,1024]):
        cc=by[('cc','kl')]['endpoints'][index]['after']
        controls={m:by[(m,'kl')]['endpoints'][index]['after'] for m in ['graph_fine','graph_kl']}
        best=min(controls,key=lambda m:sum(math.log(controls[m][k]['ppl']) for k in dense))
        ratios={k:cc[k]['ppl']/dense[k] for k in dense}
        gm=math.exp(sum(math.log(cc[k]['ppl']/controls[best][k]['ppl']) for k in dense)/2)
        beats=all(cc[k]['ppl']<v[k]['ppl'] for v in controls.values() for k in dense)
        gates.append({'updates':step,'dense_ratios':ratios,'stronger_control_by_gm':best,
            'cc_to_stronger_control_gm_ppl_ratio':gm,'beats_both_each_dataset':beats,
            'development_gate_pass':max(ratios.values())<=1.1 and gm<=.98 and beats})
        for mode,control in controls.items():
            delta=np.array(cc['c4_development']['window_nll'])-np.array(control['c4_development']['window_nll'])
            assert len(delta)==64
            rng=np.random.default_rng(242127)
            draws=np.exp(delta[rng.integers(0,len(delta),(20000,len(delta)))].mean(1))
            pairs.append({'updates':step,'comparator':mode,'c4_ppl_ratio':float(np.exp(delta.mean())),
                'descriptive_development_95pct_interval':np.quantile(draws,[.025,.975]).tolist()})
    summary={'status':'audited','completed_trajectories':4,'endpoint_count':8,'dense_reference':dense,
        'launch_sha256':digest(launch_path),'ledger_sha256':digest(ledger),
        'analysis_source_sha256':snapshot([Path(__file__)]),'rows':rows,'gates':gates,
        'descriptive_c4_pairs':pairs,'confirmation_opened':False,
        'earliest_promoted_updates':next((g['updates'] for g in gates if g['development_gate_pass']),None),
        'main_result_gate_pass':False}
    out=ROOT/'validation/figures/teacher_recovery';out.mkdir(parents=True,exist_ok=True)
    labels={('cc','kl'):'CC + teacher KL',('graph_fine','kl'):'Graph fine + teacher KL',
            ('graph_kl','kl'):'Graph KL allocation + teacher KL',('cc','ce'):'CC + CE (no dropout)'}
    fig,axes=plt.subplots(1,2,figsize=(10.5,4.3))
    for key,label in labels.items():
        rr=[r for r in rows if (r['mode'],r['objective'])==key]
        for ax,metric in zip(axes,['wt_ppl','c4_ppl']):
            ax.plot([r['input_tokens']/2**20 for r in rr],[r[metric] for r in rr],marker='o',label=label)
    for ax,dataset,title in zip(axes,dense,['WikiText-2 validation','C4 development (64 documents)']):
        ax.axhline(dense[dataset],color='gray',ls=':',label='Original dense')
        ax.axhline(dense[dataset]*1.1,color='black',ls='--',label='Dense +10% gate')
        ax.set_xlabel('Unique recovery input tokens (Mi tokens)');ax.set_ylabel('Perplexity')
        ax.set_title(title);ax.set_xticks([1,4]);ax.grid(alpha=.2)
    axes[1].legend(fontsize=6.8);fig.suptitle('Fixed masks and equal updates; all student dropout disabled')
    fig.tight_layout();fig.savefig(out/'teacher_curve.png',dpi=180);fig.savefig(out/'teacher_curve.svg');plt.close(fig)
    table=['| Method | Tokens | WT PPL | C4 PPL | Training seconds incl. teacher |','|---|---:|---:|---:|---:|']
    for r in sorted(rows,key=lambda r:(r['updates'],r['mode'],r['objective'])):
        table.append(f"| {labels[(r['mode'],r['objective'])]} | {r['input_tokens']:,} | {r['wt_ppl']:.5f} | {r['c4_ppl']:.5f} | {r['training_seconds_including_teacher']:.1f} |")
    text='# Equal-data teacher recovery: complete development comparison\n\n'
    text+='Four trajectories and eight endpoints completed. All support, frozen-parameter, data-prefix, source, endpoint-hash and update-count checks passed. Intermediate and final ledger entries describe the same endpoints, not independent replications.\n\n'+'\n'.join(table)+'\n\n## Frozen development gate\n\n'
    for g in gates:
        text+=f"- {g['updates']} updates: dense ratios {g['dense_ratios']}; geometric-mean PPL ratio versus the stronger graph {g['cc_to_stronger_control_gm_ppl_ratio']:.6f}; gate **{g['development_gate_pass']}**.\n"
    text+='''
## Scope

This is gradient recovery with a dense teacher. It is not no-retraining
compression. Distillation, LS/OBS and the existing group/allocator components
are prior art. Comparison with the older dropout-enabled CE run changes both
the objective and dropout; the no-dropout CE arm is the clean objective
control. A better CE arm requires equally trained graph CE controls before
promotion. Both graph labels describe their allocation strategy; both new
graph trajectories train with the same teacher KL objective.

The paired C4 bootstrap intervals are descriptive development intervals,
conditional on these pipelines. They do not establish independent seed
replication. The reserved confirmation remains sealed. Coupled head/FFN
removal and SliceGPT with equal recovery, a second model, downstream behavior
and the actual hardware service boundary remain separate gates. Consequently,
a development pass here alone is not a paper main-result pass.

Training times are observed elapsed times on the local laptop, including
teacher forward passes but excluding endpoint evaluations. CPU circuit tools
also ran during this campaign, so these times are resource diagnostics, not
a controlled benchmark of the runtime overhead of different objectives.

- [Frozen protocol](TEACHER_RECOVERY_PROTOCOL.md)
- [Launch](teacher_recovery_launch.json)
- [Raw results](results/teacher_recovery.jsonl)
- [Audited summary](results/teacher_recovery_summary.json)
- [Curves](figures/teacher_recovery/teacher_curve.png)
'''
    (ROOT/'validation/results/teacher_recovery_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    (ROOT/'validation/TEACHER_RECOVERY_REPORT.md').write_text(text,encoding='utf8')
    print('TEACHER AUDIT',summary['earliest_promoted_updates'],flush=True)

if __name__=='__main__':main()
