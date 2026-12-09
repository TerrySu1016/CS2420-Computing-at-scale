"""Require all structural controls before describing a recovery comparison."""
import argparse,json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

DENSE={'validation':28.8028297551,'c4_development':23.2695885065}
CONTROLS=['graph_fine','graph_kl','graph_heads','slice512']
LABELS={'cc_kl':'CC + teacher','cc_ce':'CC + CE','graph_fine_kl':'FFN fine + teacher',
    'graph_kl_kl':'FFN KL allocation + teacher','graph_heads_kl':'Heads + FFN + teacher',
    'slice512_kl':'SliceGPT 512 + teacher'}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--suite',choices=['teacher','context'],required=True)
    args=parser.parse_args();suite=args.suite;provenance={};trajectories=[]
    def read(path):
        p=ROOT/path;provenance[path]=digest(p)
        return json.loads(p.read_text())
    def collect(ledger,launch_name,required):
        p=ROOT/ledger;provenance[ledger]=digest(p)
        raw=list(map(json.loads,p.read_text().splitlines()))
        complete=[r for r in raw if r['status']=='completed']
        assert len(complete)==required and not any(r['status']=='failed' for r in raw)
        launch=read(launch_name)
        for name,sha in {**launch['source_sha256'],**launch['asset_sha256']}.items():
            assert digest(ROOT/name)==sha,name
        for r in complete:
            assert r['launch_sha256']==digest(ROOT/launch_name)
            assert r['dropout_disabled'] and r['skipped_updates']==0
            expected=[s for s in [256,1024] if s<=r['optimizer_updates']]
            assert [e['updates'] for e in r['endpoints']]==expected
            assert r['optimizer_updates'] in [256,1024]
            for e in r['endpoints']:
                assert digest(ROOT/e['endpoint_path'])==e['endpoint_sha256']
                if 'training_state_path' in e:
                    assert digest(ROOT/e['training_state_path'])==e['training_state_sha256']
                assert e['input_tokens']==e['updates']*4096
                assert e['prediction_positions']==e['updates']*4088
                assert e['mask_preserved'] and e['frozen_parameters_unchanged'] and e['skipped_updates']==0
                checkpoints=[x['endpoint'] for x in raw if x['status']=='checkpoint' and x['config']==r['config']
                    and x['endpoint']['updates']==e['updates']]
                assert checkpoints==[e]
                for result in e['after'].values():
                    assert abs(math.log(result['ppl'])-float(np.mean(result['window_nll'])))<2e-7
            trajectories.append(r)
    if suite=='teacher':
        collect('validation/results/teacher_recovery.jsonl','validation/teacher_recovery_launch.json',4)
        collect('validation/results/head_recovery.jsonl','validation/head_recovery_launch.json',1)
        collect('validation/results/slice_recovery.jsonl','validation/slice_recovery_launch.json',1)
        steps=[256,1024]
        assert len({r['training_prefix_sha256'] for r in trajectories})==1
    else:
        decision=read('validation/results/context_recovery_summary.json')
        selected=decision['selected_for_equal_control_branch'];assert selected is not None
        collect('validation/results/context_recovery.jsonl','validation/context_recovery_launch.json',2)
        trajectories=[r for r in trajectories if r['config']['context']==selected['context']]
        collect('validation/results/context_controls.jsonl','validation/context_control_launch.json',2)
        collect('validation/results/context_controls_memory.jsonl','validation/context_control_memory_launch.json',2)
        equivalence=read('validation/results/checkpointed_context_loss_gpu.json')
        assert equivalence['status']=='passed'
        assert all(r['bitwise_loss_and_gradient_equal'] for r in equivalence['records'])
        review=read('validation/results/context_memory_interruption_review.json')
        assert review['status']=='reviewed_execution_interruption'
        steps=[selected['updates']]
        assert all(r['config']['context']==selected['context'] for r in trajectories)
        assert len({r['training_token_sha256'] for r in trajectories})==1
    assert len({r['validation_sha256'] for r in trajectories})==1
    assert len({r['development_c4_sha256'] for r in trajectories})==1
    assert len({(r['microbatch'],r['accumulation']) for r in trajectories})==1
    by={(r['config']['mode'],r['config']['objective']):r for r in trajectories}
    required={('cc','kl'),*((m,'kl') for m in CONTROLS)}
    assert set(by)==(required|{('cc','ce')} if suite=='teacher' else required)
    rows=[];comparisons=[];gates=[]
    for step in steps:
        endpoints={key:next(e for e in r['endpoints'] if e['updates']==step) for key,r in by.items()}
        cc=endpoints[('cc','kl')]['after']
        for (mode,objective),e in endpoints.items():
            ratios={k:e['after'][k]['ppl']/DENSE[k] for k in DENSE}
            rows.append({'mode':mode,'objective':objective,'updates':step,'input_tokens':e['input_tokens'],
                'quality':{k:e['after'][k]['ppl'] for k in DENSE},'dense_ratios':ratios,
                'quality_gate_pass':max(ratios.values())<=1.1,'endpoint_sha256':e['endpoint_sha256'],
                'endpoint_path':e['endpoint_path'],'training_seconds':e['training_seconds_including_teacher']})
        gm=[];dominates=True
        for mode in CONTROLS:
            control=endpoints[(mode,'kl')]['after']
            ratios={k:cc[k]['ppl']/control[k]['ppl'] for k in DENSE}
            gm.append((math.exp(sum(map(math.log,ratios.values()))/2),mode))
            dominates=dominates and max(ratios.values())<1
            delta=np.array(cc['c4_development']['window_nll'])-np.array(control['c4_development']['window_nll'])
            assert len(delta)==64
            rng=np.random.default_rng(242127)
            draws=np.exp(delta[rng.integers(0,64,(20000,64))].mean(1))
            comparisons.append({'updates':step,'control':mode,'ppl_ratios':ratios,
                'descriptive_c4_95pct_interval':np.quantile(draws,[.025,.975]).tolist(),
                'independent_pipeline_confirmation':False})
        worst_ratio,strongest=max(gm)
        quality_pass=all(cc[k]['ppl']/DENSE[k]<=1.1 for k in DENSE)
        gates.append({'updates':step,'quality_gate_pass':quality_pass,'beats_every_control_on_both_datasets':dominates,
            'strongest_control_by_geometric_mean':strongest,'cc_to_strongest_geometric_mean_ratio':worst_ratio,
            'two_percent_geometric_mean_advantage':worst_ratio<=.98,
            'complete_development_evidence_for_promotion':quality_pass and dominates and worst_ratio<=.98})
    out={'status':'audited','suite':suite,'source_records_sha256':provenance,'source_sha256':snapshot([Path(__file__)]),
        'rows':rows,'comparisons':comparisons,'gates':gates,'confirmation_opened':False,'main_result_gate_pass':False}
    figdir=ROOT/f'validation/figures/{suite}_strong_controls';figdir.mkdir(parents=True,exist_ok=True)
    fig,axes=plt.subplots(1,2,figsize=(11,4.8))
    for key in by:
        rr=[r for r in rows if (r['mode'],r['objective'])==key]
        for ax,dataset in zip(axes,DENSE):
            ax.plot([r['input_tokens']/2**20 for r in rr],[r['quality'][dataset] for r in rr],
                marker='o',label=LABELS['_'.join(key)])
    for ax,dataset,title in zip(axes,DENSE,['WikiText-2 validation','C4 development (64 documents)']):
        ax.axhline(DENSE[dataset]*1.1,color='black',ls='--',label='Dense +10% limit')
        ax.set(title=title,xlabel='Unique recovery input tokens (Mi tokens)',ylabel='Perplexity')
        ax.set_xticks([s/256 for s in steps]);ax.grid(alpha=.2)
    handles,labels=axes[0].get_legend_handles_labels()
    fig.legend(handles,labels,loc='lower center',ncol=4,fontsize=8)
    fig.suptitle('All structural controls use equal data, targets and updates')
    fig.tight_layout(rect=[0,.12,1,.96]);fig.savefig(figdir/'comparison.png',dpi=180);fig.savefig(figdir/'comparison.svg');plt.close(fig)
    text=f'# {suite.title()} recovery with all four structural controls\n\n'
    text+='All required trajectories completed. Sources, data identities, endpoints, masks, frozen parameters, update counts and checkpoint records passed audit. The comparison is development evidence from one compression pipeline per method.\n\n'
    text+='| Method | Tokens | WT PPL | C4 PPL | Both within dense +10% |\n|---|---:|---:|---:|---|\n'
    for r in sorted(rows,key=lambda r:(r['updates'],r['mode'],r['objective'])):
        text+=f"| {LABELS[r['mode']+'_'+r['objective']]} | {r['input_tokens']:,} | {r['quality']['validation']:.5f} | {r['quality']['c4_development']:.5f} | {r['quality_gate_pass']} |\n"
    text+='\n## Complete comparison\n\n'
    for g in gates:
        text+=f"- {g['updates']} updates: CC quality gate {g['quality_gate_pass']}; better on both datasets than every control {g['beats_every_control_on_both_datasets']}; geometric-mean ratio to strongest control ({g['strongest_control_by_geometric_mean']}) {g['cc_to_strongest_geometric_mean_ratio']:.6f}.\n"
    text+='\nTwo percent geometric-mean advantage and strict two-dataset dominance are descriptive screens inherited from the teacher pilot; they do not replace the matched-quality cost comparison. Baselines that achieve the quality target using less work must be allowed to do so. No graph-versus-CC conclusion can exclude the head/FFN control or use unrecovered SliceGPT against a recovered candidate.\n\n'
    text+='C4 paired intervals are conditional development bootstraps over 64 documents, not confidence intervals over independently compressed models. The reserved confirmation data remain unopened. The 8-by-4 connected macro and logical workload costs are reported separately; legacy hardware fields in recovery records are provenance only. Training times include teacher forward passes and concurrent laptop load, and are not a controlled runtime benchmark.\n\n'
    text+='The head/FFN and SliceGPT runs use recomputed KL intermediates after a preserved, unnecessarily interrupted native attempt. Exact full-vocabulary loss/gradient tests pass. The two completed original controls are explicitly reused; see the [execution extension](CONTEXT_MEMORY_EXECUTION_EXTENSION.md).\n\n'
    text+=f'- [Numerical audit](results/{suite}_strong_controls_summary.json)\n- [Quality figure](figures/{suite}_strong_controls/comparison.png)\n- [Corrected execution costs](STRONG_CONTROL_SCHEDULE_REPORT.md)\n- [Paper evidence gates](PAPER_MAIN_RESULT_GATES.md)\n'
    (ROOT/f'validation/results/{suite}_strong_controls_summary.json').write_text(json.dumps(out,indent=2)+'\n')
    (ROOT/f'validation/{suite.upper()}_STRONG_CONTROLS_REPORT.md').write_text(text,encoding='utf8')
    print('COMPLETE CONTROL AUDIT',suite,gates,flush=True)


if __name__=='__main__':main()
