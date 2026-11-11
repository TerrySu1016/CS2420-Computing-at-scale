"""Audit and report every declared trajectory/redistribution development run."""
import json, math, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import torch
torch.set_num_threads(4)
from validation.prepare_phase3 import digest
from validation.run_opt import digest_tensor

LABELS = {'mean':'Mean bias', 'dense_affine':'Dense affine LS',
          'propagated_local':'Compressed-input local LS', 'teacher_block':'Teacher block / 32',
          'teacher_dense_01':'Teacher / 128 / dense / .01',
          'teacher_dense_10':'Teacher / 128 / dense / .1',
          'teacher_parent_01':'Teacher / 128 / parent / .01',
          'teacher_parent_10':'Teacher / 128 / parent / .1',
          'ffn_balanced':'FFN balanced', 'ffn_input_heavy':'FFN input heavy'}


def audit():
    parent = json.loads((ROOT/'validation/trajectory_screen_launch.json').read_text())['parents']['opt125:0:0.75']
    original = torch.load(ROOT/parent['endpoint_path'],map_location='cpu',weights_only=True)
    assert digest(ROOT/parent['endpoint_path']) == parent['endpoint_sha256']
    records, checked, launch_hashes = [], {}, {}
    for stem in ['trajectory_screen','trajectory_extension','ffn_redistribution']:
        lp = ROOT/f'validation/{stem}_launch.json'
        launch = json.loads(lp.read_text()); launch_hashes[stem] = digest(lp)
        for name,sha in {**launch['source_sha256'],**launch['asset_sha256']}.items():
            if name not in checked:
                checked[name] = digest(ROOT/name)
            assert checked[name] == sha, name
        for name,sha in launch['source_sha256'].items():
            snap = ROOT/'validation/source_snapshots'/f'{sha}{Path(name).suffix}'
            assert digest(snap) == sha
        rows = [json.loads(s) for s in (ROOT/launch['ledger']).read_text().splitlines()]
        assert len(rows) == len(launch['plans'])
        assert sorted(json.dumps(r['config'],sort_keys=True) for r in rows) == sorted(json.dumps(p,sort_keys=True) for p in launch['plans'])
        for r in rows:
            assert r['status'] == 'completed', r['config']
            assert r['launch_sha256'] == digest(lp)
            assert r['source_sha256'] == launch['source_sha256']
            assert r['validation_sha256'] == parent['validation_sha256']
            assert r.get('development_c4_sha256',r.get('c4_sha256')) == parent['c4_sha256']
            for field,windows in [('validation',122),('development_c4',64)]:
                v = r[field]
                assert v['windows']==windows and len(v['window_nll'])==windows
                assert abs(math.log(v['ppl'])-sum(v['window_nll'])/windows)<1e-10
                assert all(math.isfinite(x) for x in v['window_nll'])
            assert digest(ROOT/r['endpoint_path']) == r['endpoint_sha256']
            state = torch.load(ROOT/r['endpoint_path'],map_location='cpu',weights_only=True)
            for key,item in state.items():
                assert torch.isfinite(item['weights']).all()
                assert torch.all(item['weights'][~item['keep']]==0)
                if stem != 'ffn_redistribution':
                    assert torch.equal(item['keep'],original[key]['keep'])
                    layer = r['layers'][int(key.split('.')[0])]
                    assert digest_tensor(item['weights']) == layer['weight_sha256']
                    assert digest_tensor(item['bias']) == layer['bias_sha256']
                    assert digest_tensor(item['keep']) == layer['mask_sha256']
                    assert torch.isfinite(item['bias']).all()
                else:
                    groups = item['groups']; m,n = item['weights'].shape
                    assert sorted(j for g in groups for j in g)==list(range(n))
                    for g in groups:
                        assert len(g) in (1,2) and torch.all(item['keep'][:,g].sum(1)==1)
            assert r['hardware']['tiles']==3888 and r['hardware']['head_tiles']==2358
            ratios = [r[f]['ppl']/parent[f]['ppl'] for f in ['validation','development_c4']]
            gm = math.sqrt(math.prod(ratios))
            records.append({'family':stem, 'method':r['config']['method'],
                'label':LABELS[r['config']['method']],
                'calibration_sequences':r['config'].get('calibration_sequences',128),
                'wt_ppl':r['validation']['ppl'],'c4_ppl':r['development_c4']['ppl'],
                'wt_ratio':ratios[0],'c4_ratio':ratios[1], 'geometric_ratio':gm,
                'improvement_percent':100*(1-gm),
                'promoted':all(x<1 for x in ratios) and gm<=.98,
                'stage_seconds':r.get('additional_recovery_seconds',r.get('compression_seconds')),
                'stage_kind':'additional recovery' if stem!='ffn_redistribution' else 'full construction from cache',
                'peak_MiB':r['peak_MiB'], 'selector_bits':r['hardware']['selector_bits'],
                'map_bits':r['hardware']['map_bits'],
                'within_block_error_ratio':sum(x['block_error_after'] for x in r['layers'])/sum(x['block_error_before'] for x in r['layers']) if stem!='ffn_redistribution' else None,
                'ledger':launch['ledger'],'endpoint_sha256':r['endpoint_sha256']})
    return parent,records,checked,launch_hashes


def main():
    parent,rows,checked,launches = audit()
    # The final narrative must be revisited if a declared recipe earns promotion.
    promoted = [r['method'] for r in rows if r['promoted']]
    summary = {'created_utc':datetime.now(timezone.utc).isoformat(),
               'parent':{k:parent[k] for k in ['config','endpoint_sha256','compression_seconds']},
               'parent_wt_ppl':parent['validation']['ppl'],
               'parent_c4_ppl':parent['development_c4']['ppl'],
               'promotion_rule':'both improve and geometric PPL ratio <= .98',
               'promoted':promoted,'runs':rows,'launch_sha256':launches,
               'verified_source_and_asset_count':len(checked),
               'ledger_sha256':{s:digest(ROOT/s) for s in {r['ledger'] for r in rows}},
               'scope':'Adaptive development, one fixed OPT-125M pipeline at 75% decoder tiles; no new confirmation claim'}
    diagnostic = ROOT/'validation/results/trajectory_diagnostic.json'
    if diagnostic.exists():
        d = json.loads(diagnostic.read_text())
        assert d['launch_sha256']==digest(ROOT/'validation/trajectory_diagnostic_launch.json')
        ds = {}
        for name,v in d['endpoints'].items():
            ds[name] = {}
            for dataset,r in v.items():
                base = d['endpoints']['parent'][dataset]
                ds[name][dataset] = {'final_block_nmse':r['block_nmse'][-1],
                    'final_block_mse_ratio_to_parent':r['block_nmse'][-1]/base['block_nmse'][-1],
                    'teacher_kl':r['teacher_kl'], 'ppl':r['student_ppl'],
                    'ppl_ratio_to_parent':r['student_ppl']/base['student_ppl']}
        summary['diagnostic'] = ds
        summary['diagnostic_sha256'] = digest(diagnostic)
    out = ROOT/'validation/results/trajectory_followup_summary.json'
    out.write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps({'runs':len(rows),'promoted':promoted,
                      'best':min(rows,key=lambda r:r['geometric_ratio']),
                      'audited_files':len(checked)},indent=2))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    fig,ax = plt.subplots(figsize=(9.6,6.0))
    y = np.arange(len(rows))
    ax.barh(y,[r['improvement_percent'] for r in rows],color=['#247b9d' if r['improvement_percent']>0 else '#b9574d' for r in rows])
    ax.set_yticks(y,[r['label'] for r in rows]); ax.invert_yaxis()
    ax.axvline(0,color='#555555',lw=.8); ax.axvline(2,color='#444444',ls='--',label='2% promotion threshold; both datasets must improve')
    ax.set_xlabel('Geometric-mean PPL improvement over current CC parent (%)')
    ax.set_title('Declared development recipes at the same decoder tile budget')
    ax.grid(axis='x',alpha=.2); ax.set_axisbelow(True); ax.legend(loc='lower right',fontsize=8)
    fig.tight_layout()
    folder=ROOT/'validation/figures/trajectory_followup'; folder.mkdir(parents=True,exist_ok=True)
    fig.savefig(folder/'screen.png',dpi=170); fig.savefig(folder/'screen.svg'); plt.close(fig)


if __name__=='__main__':
    main()
