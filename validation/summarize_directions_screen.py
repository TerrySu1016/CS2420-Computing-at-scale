"""Read-only analysis of every declared A-D pilot; never choose a checkpoint."""
import argparse, hashlib, json, math, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
R=ROOT/'validation/results';FIG=ROOT/'validation/figures/directions'
SPLITS=['validation','c4_heldout']

def read(name):
    p=R/(name+'.jsonl')
    return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []

def latest(rows):
    return list({json.dumps(r['config'],sort_keys=True):r for r in rows}.values())

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def check_eval(q):
    x=np.asarray(q['window_nll'],dtype=float)
    assert len(x)==q['windows'] and np.isfinite(x).all()
    assert math.isclose(math.exp(float(x.mean())),q['ppl'],rel_tol=1e-10)
    assert q['scored_tokens']==len(x)*2047

def paired(a,b):
    x=np.asarray(a['window_nll'])-np.asarray(b['window_nll'])
    assert x.shape==(64,)
    draws=np.random.default_rng(242066).integers(0,64,size=(10000,64))
    lo,hi=np.exp(np.quantile(x[draws].mean(1),[.025,.975]))
    return {'ppl_ratio':float(np.exp(x.mean())),'ci95':[float(lo),float(hi)],
            'scope':'Paired C4 document bootstrap, conditional on one fixed pipeline pair. Development intervals are descriptive, not selection-corrected.'}

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--require-complete',action='store_true');args=parser.parse_args()
    FIG.mkdir(parents=True,exist_ok=True)
    raw={d:read('direction_'+d) for d in [*'abcd','c4']}
    allrows={d:latest(rr) for d,rr in raw.items()}
    rows={d:[r for r in rr if r['status']=='completed'] for d,rr in allrows.items()}
    expected={'a':14,'b':6,'c':3,'d':9,'c4':3}
    counts={d:sum(r['status'] in ['completed','infeasible'] for r in rr) for d,rr in allrows.items()}
    fine_raw=read('direction_d_fine_graph')
    fine=[r for r in latest(fine_raw) if r['status']=='completed']
    cost_graph=[r for r in latest(read('direction_c_cost')) if r['status']=='completed']
    kl_graph=[r for r in latest(read('direction_c_kl')) if r['status']=='completed']
    complete=counts==expected and len(fine)==3 and len(cost_graph)==len(kl_graph)==1
    if args.require_complete:assert complete,(counts,expected,len(fine),len(cost_graph),len(kl_graph))
    d125=next(r for r in read('phase3') if r['status']=='completed' and r['config']['recipe']=='dense')
    d350=next(r for r in read('opt350_phase4') if r['status']=='completed' and r['config']['recipe']=='dense')
    dense={'opt125':d125,'opt350':d350}
    for r in rows['b']:
        if r['config']['recipe']=='dense':dense['opt13']=r
    audits=[]
    for direction,rr in {**rows,'d_fine':fine}.items():
        for r in rr:
            for name,h in r['source_sha256'].items():
                archive=ROOT/'validation/source_snapshots'/(h+Path(name).suffix)
                assert (archive.exists() and sha(archive)==h) or sha(ROOT/name)==h,name
            if direction=='b' and r['config']['recipe']=='prepare':continue
            for outcome in ([r['before'],r['after']] if direction in ['c','c4'] else [r]):
                for split in SPLITS:check_eval(outcome[split])
            model=r['config'].get('model','opt13' if direction=='b' else 'opt125')
            if model in dense:
                assert r['validation_sha256']==dense[model]['validation_sha256']
                assert r['heldout_sha256']==dense[model]['heldout_sha256']
            audits.append({'direction':direction,'config':r['config'],'passed':True})
    hardware=[json.loads(p.read_text()) for p in (R/'shared_selection_hw').glob('*/record.json')]
    physical=[r for r in hardware if r['status']=='completed']
    predecode=[json.loads(p.read_text()) for p in (R/'predecode_control_hw').glob('*/record.json')]
    predecode_complete=sum(r['status']=='completed' for r in predecode)
    base=next((r for r in physical if r['alpha']==1),None)
    hw=[]
    for r in physical:
        hw.append({'alpha':r['alpha'],'k':r['k'],'area_um2':r['physical']['cell_area_um2'],
                   'area_ratio':r['physical']['cell_area_um2']/base['physical']['cell_area_um2'] if base else None,
                   'slack_ns':float(r['physical']['worst_slack_ns']),
                   'rtl_pass':r['rtl_simulation']=='passed','mapped_pass':r['mapped_simulation']=='passed'})
    summary={'created_utc':datetime.now(timezone.utc).isoformat(),'complete':complete,'counts':counts,
             'expected':expected,'hardware_completed':len(physical),'predecode_controls_completed':predecode_complete,
             'audit_count':len(audits),'hardware':hw,'c_cost_graph_completed':len(cost_graph),'c_kl_graph_completed':len(kl_graph),
             'failures':[{**r,'direction':d} for d,rr in {**raw,'d_fine_graph':fine_raw}.items() for r in rr if r['status']=='failed'],
             'execution_cancellations':[{**r,'direction':d} for d,rr in {**raw,'d_fine_graph':fine_raw}.items() for r in rr if r['status'].startswith('cancelled')],
             'ledger_sha256':{d:sha(R/('direction_'+d+'.jsonl')) for d in [*'abcd','c4','d_fine_graph'] if (R/('direction_'+d+'.jsonl')).exists()},
             'a':[],'b':[],'c':[],'c4':[],'d':[],'d_fine':[],'paired_development':[]}
    lines=['# Four-direction development screen','',
           'All outcomes below are development results. The fresh confirmation documents are excluded from direction selection.',
           f"Numerical queue completed: {counts}; expected: {expected}. Additional fine-graph controls: {len(fine)}/3. Hardware profiles completed: {len(physical)}/6.",'',
           '## A: fixed-group shared selection','',
           'FC2-only, seed 0, fixed k=1 merged pairs and staged allocation. This isolates strict sharing; it does not reject all possible regrouping or vector-wise formats.',
           'Parent block-work budgets: 87.5% for OPT-125M and 90% for OPT-350M. Support cleanup is applied to every point, so actual compiled work can differ with k.',
           'The clustered result restores original output order numerically; scatter hardware cost is unmeasured.','',
           '| Model | k | Cluster | WT PPL | C4 PPL | Both within +10% | Block tiles | Selector bits |',
           '|---|---:|---|---:|---:|---|---:|---:|']
    for r in rows['a']:
        c=r['config'];q={s:r[s]['ppl'] for s in SPLITS};ratios={s:q[s]/dense[c['model']][s]['ppl'] for s in SPLITS}
        item={**c,**q,'rho':r['rho'],'ratios_to_dense':ratios,'gate10':max(ratios.values())<=1.1,
              'tiles':r['hardware']['tiles'],'selector_bits':r['hardware']['selector_bits'],
              'sum_layer_relative_calibration_error':sum(x['local_nmse'] for x in r['layers'])}
        summary['a'].append(item)
        lines.append(f"| {c['model']} | {c['k']} | {c['cluster']} | {q['validation']:.4f} | {q['c4_heldout']:.4f} | {item['gate10']} | {item['tiles']} | {item['selector_bits']} |")
    fig,axs=plt.subplots(1,2,figsize=(10,4),sharey=True)
    for ax,model in zip(axs,['opt125','opt350']):
        for cluster,style in [(False,'-o'),(True,'--s')]:
            rr=sorted([r for r in summary['a'] if r['model']==model and r['cluster']==cluster],key=lambda r:r['k'])
            ax.plot([r['k'] for r in rr],[r['ratios_to_dense']['validation'] for r in rr],style,label='Clustered' if cluster else 'Contiguous')
        ax.axhline(1.,color='lightgray',lw=.8)
        ax.axhline(1.1,color='gray',ls=':',label='+10% gate');ax.set_xscale('log',base=2);ax.set_xticks([1,4,8,16,32],[1,4,8,16,32])
        ax.set_title(('OPT-125M; 87.5% parent budget' if model=='opt125' else 'OPT-350M; 90% parent budget'))
        ax.set_xlabel('Shared rows k (calibration seed 0)');ax.legend(fontsize=8)
    axs[0].set_ylabel('WT PPL / dense PPL');fig.tight_layout()
    for ext in ['png','pdf']:fig.savefig(FIG/('a_quality.'+ext),dpi=180)
    plt.close(fig)
    lines+=['','## B: OPT-1.3B','',
            'The two budgets compare each method with its own calibration sensitivity under the same tile cap. This is a scale point, not a scaling law.','',
            '| Method | Block budget | WT PPL | C4 PPL | Full tiles, parent to compiled | Both within +10% |',
            '|---|---:|---:|---:|---:|---|']
    for r in rows['b']:
        if r['config']['recipe']=='prepare':continue
        gate=max(r[s]['ppl']/dense['opt13'][s]['ppl'] for s in SPLITS)<=1.1
        item={**r['config'],**{s:r[s]['ppl'] for s in SPLITS},'tiles':r['hardware']['linear_total_tiles'],'gate10':gate,
              'parent_full_tiles':r.get('allocated_parent_tiles',r['hardware']['tiles'])+r['hardware']['head_tiles'],
              'removed_producers':sum(x.get('compact',{}).get('removed_producers',0) for x in r['layers'])}
        summary['b'].append(item)
        lines.append(f"| {item['recipe']} | {item['rho']:.1%} | {item['validation']:.4f} | {item['c4_heldout']:.4f} | {item['parent_full_tiles']} to {item['tiles']} | {gate} |")
    lines+=['','## C: matched recovery','',
            'Fixed masks; retained block weights only; 1,048,576 input tokens, 1,046,528 targets, 256 updates. All methods use the same tokens, order and optimizer schedule. No best-checkpoint selection.',
            'This is recovery training. Thresholds use the original dense model, not a separately recovered dense control.','',
            '| Method | WT before | WT after | C4 before | C4 after | Both within +10% after |',
            '|---|---:|---:|---:|---:|---|']
    for r in rows['c']:
        assert r['optimizer_updates']==256 and r['skipped_updates']==0
        assert r['input_tokens']==1048576 and r['prediction_targets']==1046528
        assert r['frozen_parameters_unchanged'] and r['masked_weights_remain_zero']
        item={**r['config'],'before':{s:r['before'][s]['ppl'] for s in SPLITS},'after':{s:r['after'][s]['ppl'] for s in SPLITS},
              'gate10':max(r['after'][s]['ppl']/d125[s]['ppl'] for s in SPLITS)<=1.1}
        summary['c'].append(item)
        lines.append(f"| {item['mode']} | {item['before']['validation']:.4f} | {item['after']['validation']:.4f} | {item['before']['c4_heldout']:.4f} | {item['after']['c4_heldout']:.4f} | {item['gate10']} |")
    lines+=['','### C extension: four equal passes over the 1M-token corpus','',
            'Declared after all three one-epoch endpoints, before any four-epoch result. This is adaptive development. All methods restart from their original LS recipe with fresh optimizer state and train for 1,024 updates: 4,194,304 processed input tokens, 1,048,576 unique input tokens. Gates and optimizer settings are unchanged; all three fixed endpoints must complete.',
            'See [the extension protocol](DIRECTION_C4_PROTOCOL.md).','',
            '| Method | WT before | WT after four epochs | C4 before | C4 after four epochs | Both within +10% |',
            '|---|---:|---:|---:|---:|---|']
    for r in rows['c4']:
        assert r['optimizer_updates']==1024 and r['skipped_updates']==0
        assert r['input_tokens']==4194304 and r['prediction_targets']==4186112
        assert r['unique_input_tokens']==1048576 and r['epochs']==4
        assert r['frozen_parameters_unchanged'] and r['masked_weights_remain_zero']
        original=next(x for x in rows['c'] if x['config']==r['config'])
        for split in SPLITS:assert r['before'][split]['window_nll']==original['before'][split]['window_nll']
        assert [x['loss'] for x in r['training_history'][:16]]==[x['loss'] for x in original['training_history']]
        item={**r['config'],'before':{s:r['before'][s]['ppl'] for s in SPLITS},'after':{s:r['after'][s]['ppl'] for s in SPLITS},
              'gate10':max(r['after'][s]['ppl']/d125[s]['ppl'] for s in SPLITS)<=1.1}
        summary['c4'].append(item)
        lines.append(f"| {item['mode']} | {item['before']['validation']:.4f} | {item['after']['validation']:.4f} | {item['before']['c4_heldout']:.4f} | {item['after']['c4_heldout']:.4f} | {item['gate10']} |")
    lines+=['','A stronger graph baseline receives the packing macro area budget and the same one-pass training schedule. See [the matched-cost recovery control](DIRECTION_C_COST_REPORT.md); this control must finish before finalist selection.','',
            '## D: actual compiled candidates and global area','',
            'Same candidate grid, proxy and solver for mixed and pure restrictions. Area is charged globally; storage is bounded separately. A proxy optimum is not a held-out quality guarantee.','',
            'Before any D candidates were generated, the proxy was strengthened to isolated-layer whole-model KL on four calibration sequences for every restriction; see [the scoring addendum](DIRECTION_D_SCORING_ADDENDUM.md).','',
            'The predeclared activation-predecode control is included, using the strongest valid direct-input baseline on the common floorplan; see [the hardware addendum](DIRECTION_D_HARDWARE_ADDENDUM.md). The predecoded direct control failed routing; it is retained and excluded without imputed area. D v5 reuses unchanged v4 candidates after this reviewed failure, before any D quality evaluation; see [the eligibility addendum](DIRECTION_D_ROUTING_FAILURE_ADDENDUM.md).','',
            '| Mode | Cost budget | Architecture k | Circuit | WT PPL | C4 PPL | Full tiles | Area-adjusted tiles |',
            '|---|---:|---:|---|---:|---:|---:|---:|']
    for r in allrows['d']:
        if r['status']=='infeasible':
            lines.append(f"| {r['config']['mode']} | {r['config']['rho']:.1%} | Infeasible | - | - | - | - | - |");continue
        if r['status']!='completed':continue
        c=r['choice'];item={**r['config'],**{s:r[s]['ppl'] for s in SPLITS},**{n:c[n] for n in ['architecture_k','architecture_implementation','tiles','area_adjusted_tiles','area_ratio','linear_storage_bits']}}
        item['gate10']=max(r[s]['ppl']/d125[s]['ppl'] for s in SPLITS)<=1.1;summary['d'].append(item)
        lines.append(f"| {item['mode']} | {item['rho']:.1%} | {c['architecture_k']} | {c['architecture_implementation']} | {item['validation']:.4f} | {item['c4_heldout']:.4f} | {c['tiles']} | {c['area_adjusted_tiles']:.2f} |")
    lines+=['','Architecture k=0 denotes direct input. The additional existing fine-grid graph allocator is evaluated at the same direct-area caps; these points are required before promoting D. See [the control protocol](DIRECTION_D_FINE_GRAPH_CONTROL.md).','',
            '| Fine-graph cost budget | WT PPL | C4 PPL | Full linear tiles |','|---:|---:|---:|---:|']
    for r in fine:
        item={**r['config'],**{s:r[s]['ppl'] for s in SPLITS},'tiles':r['hardware']['linear_total_tiles']}
        summary['d_fine'].append(item)
        lines.append(f"| {item['rho']:.1%} | {item['validation']:.4f} | {item['c4_heldout']:.4f} | {item['tiles']} |")
        for a in rows['d']:
            if a['config']['mode']=='mixed' and a['config']['rho']==r['config']['rho']:
                summary['paired_development'].append({'direction':'d_vs_fine_graph','candidate':a['config'],'baseline':r['config'],**paired(a['c4_heldout'],r['c4_heldout'])})
    for direction in ['b','c','c4','d']:
        rr=rows[direction]
        for a in rr:
            if direction=='b' and a['config']['recipe']!='cc':continue
            if direction in ['c','c4','d'] and a['config']['mode'] not in ['cc','hybrid','mixed']:continue
            key='recipe' if direction=='b' else 'mode'
            b=next((b for b in rr if b['config'][key]=='graph' and b['config'].get('rho')==a['config'].get('rho')),None)
            if b is None:continue
            aq=a['after'] if direction in ['c','c4'] else a;bq=b['after'] if direction in ['c','c4'] else b
            summary['paired_development'].append({'direction':direction,'candidate':a['config'],'baseline':b['config'],**paired(aq['c4_heldout'],bq['c4_heldout'])})
    for direction in ['b','d']:
        if not summary[direction]:continue
        fig,axs=plt.subplots(1,2,figsize=(10,4),layout='constrained')
        model='opt13' if direction=='b' else 'opt125'
        denominator=dense[model]['hardware']['linear_total_tiles'] if direction=='b' else 7542
        key='recipe' if direction=='b' else 'mode'
        cost='tiles' if direction=='b' else 'area_adjusted_tiles'
        for ax,split,title in zip(axs,SPLITS,['WT validation','C4 development']):
            for method,marker in [('graph','o'),('cc','s'),('mixed','^')]:
                rr=sorted([x for x in summary[direction] if x[key]==method],key=lambda x:x[cost])
                if rr:ax.plot([x[cost]/denominator for x in rr],[x[split]/dense[model][split]['ppl'] for x in rr],marker+'-',label=method)
            if direction=='d' and summary['d_fine']:
                rr=sorted(summary['d_fine'],key=lambda x:x['tiles'])
                ax.plot([x['tiles']/denominator for x in rr],[x[split]/dense[model][split]['ppl'] for x in rr],'x--',label='fine graph')
            ax.axhline(1.1,color='gray',ls=':',label='+10% gate')
            ax.set(title=title+'; seed 0',ylabel='PPL / dense PPL',xlabel='Full tile work / dense' if direction=='b' else 'Global area x full tile work / dense')
            ax.legend(fontsize=8)
        for ext in ['png','pdf']:fig.savefig(FIG/(direction+'_curves.'+ext),dpi=180)
        plt.close(fig)
    for recovery_key in ['c','c4']:
        if not summary[recovery_key]:continue
        fig,axs=plt.subplots(1,2,figsize=(10,4),layout='constrained')
        for ax,split,title in zip(axs,SPLITS,['WT validation','C4 development']):
            x=np.arange(len(summary[recovery_key]));ref=d125[split]['ppl']
            ax.bar(x-.18,[r['before'][split]/ref for r in summary[recovery_key]],.36,label='Before recovery',color='#adbecf')
            ax.bar(x+.18,[r['after'][split]/ref for r in summary[recovery_key]],.36,label='Fixed 1M-token endpoint' if recovery_key=='c' else 'Four passes; 1M unique tokens',color='#3478a5')
            ax.axhline(1.1,color='gray',ls=':');ax.set_xticks(x,[r['mode'] for r in summary[recovery_key]])
            ax.set(title=title+'; seed 0',ylabel='PPL / original dense PPL');ax.legend(fontsize=8)
        for ext in ['png','pdf']:fig.savefig(FIG/(recovery_key+'_recovery.'+ext),dpi=180)
        plt.close(fig)
    lines+=['','## Shared selector hardware','',
            '32 receivers, alpha=2, shared activation bank, validated FP16/FP32 FMA, common 10 ns target and floorplan. Global-route area and timing are screening measurements; no CTS, detailed route, SRAM, power or full-array speedup is measured.','',
            '| alpha | k | Area (um2) | Ratio to direct | Slack (ns) |', '|---:|---:|---:|---:|---:|']
    for r in sorted(hw,key=lambda r:(r['alpha'],r['k'])):
        lines.append(f"| {r['alpha']} | {r['k']} | {r['area_um2']:.2f} | {r['area_ratio']:.6f} | {r['slack_ns']:.4f} |")
    lines+=['','## Scope and provenance','',
            f"Additional activation-predecode controls completed: {predecode_complete}/2. Their common-baseline cost comparison is in [the circuit control report](PREDECODE_CONTROL_REPORT.md).",
            f"Retained numerical execution failures: {len(summary['failures'])}. Source and per-window NLL consistency checks passed for {len(audits)} full-model records.",
            f"Deliberately cancelled executions retained: {len(summary['execution_cancellations'])}. The generic B calibration was replaced before quality evaluation by validated batched pair scoring; see [the execution note](DIRECTION_B_BATCHED_PAIRING.md).",
            'Pilot results use one calibration seed. Development comparisons and their document intervals do not correct for choosing among directions. The finalist requires a separately frozen comparison on fresh documents.',
            'Prior-work boundaries are recorded in [literature notes](literature/directions_screen_boundaries.md).',
            'The exact protocol is [DIRECTIONS_SCREEN_PROTOCOL.md](DIRECTIONS_SCREEN_PROTOCOL.md).',
            'Cost units and omitted work are explained in [DIRECTIONS_COST_INTERPRETATION.md](DIRECTIONS_COST_INTERPRETATION.md).',
            'Raw ledgers and hashes are retained in [the machine-readable summary](results/directions_screen_summary.json).','']
    (R/'directions_screen_summary.json').write_text(json.dumps(summary,indent=2))
    (ROOT/'validation/DIRECTIONS_SCREEN_REPORT.md').write_text('\n'.join(lines),encoding='utf8')
    print(json.dumps({'complete':complete,'counts':counts,'hardware_completed':len(physical),'audited_full_model_records':len(audits)}))

if __name__=='__main__':main()
