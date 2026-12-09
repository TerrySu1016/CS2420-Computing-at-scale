"""Audit the one fixed recovery combination against frozen historical controls."""
import json, math, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch
torch.set_num_threads(4)
from validation.prepare_phase3 import digest
from validation.run_opt import digest_tensor

lp=ROOT/'validation/cheap_recovery_launch.json'; launch=json.loads(lp.read_text())
for name,sha in {**launch['source_sha256'],**launch['asset_sha256']}.items():
    assert digest(ROOT/name)==sha,name
rows=[json.loads(s) for s in (ROOT/'validation/results/cheap_recovery.jsonl').read_text().splitlines()]
assert len(rows)==1 and rows[0]['status']=='completed'
r=rows[0]
assert r['launch_sha256']==digest(lp) and r['source_sha256']==launch['source_sha256']
assert r['optimizer_updates']==256 and r['skipped_updates']==0
assert r['input_tokens']==1048576 and r['prediction_targets']==1046528
assert r['frozen_parameters_unchanged'] and r['masked_weights_remain_zero']
assert digest(ROOT/r['endpoint_path'])==r['endpoint_sha256']
saved=torch.load(ROOT/r['endpoint_path'],map_location='cpu',weights_only=True)
assert sum(int(m.sum()) for m in saved['masks'].values())==r['trainable_retained_weights']
for name,m in saved['masks'].items():
    assert torch.all(saved['state_dict'][name][~m]==0)
    key=name.removeprefix('model.decoder.layers.').removesuffix('.weight')
    expected=next(v for v in r['layers'] if v['key']==key)['mask_sha256']
    assert digest_tensor(m)==expected
for phase in ['before','after']:
    for split in ['validation','c4_heldout']:
        q=r[phase][split]
        assert abs(math.log(q['ppl'])-sum(q['window_nll'])/q['windows'])<1e-10
dense=next(x for x in map(json.loads,(ROOT/'validation/results/phase3.jsonl').read_text().splitlines())
           if x['status']=='completed' and x['config']['recipe']=='dense')
assert dense['validation_sha256']==r['validation_sha256'] and dense['heldout_sha256']==r['heldout_sha256']
comparisons={}
for label,ref in launch['historical_comparators'].items():
    assert ref['training_token_sha256']==r['training_token_sha256']
    assert ref['validation_sha256']==r['validation_sha256'] and ref['heldout_sha256']==r['heldout_sha256']
    ratios=[r['after'][s]['ppl']/ref['after'][s]['ppl'] for s in ['validation','c4_heldout']]
    comparisons[label]={'wt_ratio':ratios[0],'c4_ratio':ratios[1],
                        'geometric_ratio':math.sqrt(math.prod(ratios)),
                        'improves_both':all(v<1 for v in ratios)}
gate={s:r['after'][s]['ppl']/dense[s]['ppl'] for s in ['validation','c4_heldout']}
promote=(comparisons['old_cc']['improves_both'] and comparisons['old_cc']['geometric_ratio']<=.98
         and comparisons['graph_fine']['improves_both'] and comparisons['graph_kl']['improves_both']
         and all(v<=1.1 for v in gate.values()))
result={'complete':True,'promoted':promote,'comparisons':comparisons,'dense_ratios':gate,
        'before':{s:r['before'][s]['ppl'] for s in gate},'after':{s:r['after'][s]['ppl'] for s in gate},
        'training_seconds':r['training_seconds'],'training_peak_MiB':r['training_peak_allocated_MiB'],
        'input_tokens':r['input_tokens'],'prediction_targets':r['prediction_targets'],
        'optimizer_updates':r['optimizer_updates'],'launch_sha256':digest(lp),
        'endpoint_sha256':r['endpoint_sha256'],
        'ledger_sha256':digest(ROOT/'validation/results/cheap_recovery.jsonl'),
        'same_training_loop_ast':launch['identical_training_loop_ast'],
        'fixed_parameters_and_masks_verified':True,
        'scope':'One pipeline, historical protocol-matched development controls, no fresh confirmation'}
(ROOT/'validation/results/cheap_recovery_summary.json').write_text(json.dumps(result,indent=2)+'\n')
lines=['# Cheap selection followed by fixed 1M recovery', '',
       f'One new initialization/recovery pipeline completed. Practical promotion: **{promote}**.', '',
       'This tests whether the cheaper OBS-parallel initializer carries its gain into the exact earlier recovery schedule. '
       'The source, parent and comparator records were frozen before the new endpoint. No teacher-block affine refit was applied.', '',
       '| Method | WT development PPL | C4 development PPL | Status |',
       '|---|---:|---:|---|',
       f"| New parent, before recovery | {r['before']['validation']['ppl']:.5f} | {r['before']['c4_heldout']['ppl']:.5f} | Restored and checked |",
       f"| New parent, after 1M recovery | {r['after']['validation']['ppl']:.5f} | {r['after']['c4_heldout']['ppl']:.5f} | New fixed endpoint |"]
for label,ref in launch['historical_comparators'].items():
    lines.append(f"| {label}, after identical 1M schedule | {ref['after']['validation']['ppl']:.5f} | {ref['after']['c4_heldout']['ppl']:.5f} | Explicit historical control |")
lines += [f"| Dense | {dense['validation']['ppl']:.5f} | {dense['c4_heldout']['ppl']:.5f} | Historical reference |", '',
          '## Frozen decision criteria', '',
          'Promotion requires at least 2% geometric-mean PPL improvement over the original recovered CC recipe, '
          'improvement on both datasets, superiority to both stronger channel controls on both datasets, '
          'and the unchanged +10% dense quality gate on both datasets.', '',
          f"- Improvement over the original recovered CC recipe: {100*(1-comparisons['old_cc']['geometric_ratio']):.4f}% geometric-mean PPL; both datasets improve: {comparisons['old_cc']['improves_both']}.",
          f"- Both stronger channel controls beaten on both datasets: {comparisons['graph_fine']['improves_both'] and comparisons['graph_kl']['improves_both']}.",
          f"- New endpoint / dense: WT {gate['validation']:.6f}, C4 {gate['c4_heldout']:.6f}; both +10% gates pass: {all(v<=1.1 for v in gate.values())}.", '',
          'Passing some criteria does not waive the remaining ones. These are development observations from one fixed pipeline, '
          'not an independent confirmation or a claim about unseen calibration seeds.', '',
          '## Fairness, cost and integrity', '',
          f"The new run used exactly {r['input_tokens']:,} input tokens, {r['prediction_targets']:,} next-token targets and "
          f"{r['optimizer_updates']} successful optimizer updates, with zero skipped updates. The training loop AST matches all "
          'three historical comparators. The data hash, order, learning rate, warmup, dropout seed, clipping and mixed-precision '
          'settings match. This matches data and updates, not training FLOPs.', '',
          'Only retained decoder linear weights changed. Biases, normalization, embeddings and head were frozen; '
          'runtime digests and the saved endpoint verify the frozen parameters and zero masked coefficients. '
          'Initial PPL agrees with the recorded parent within 2e-6 in log ratio.', '',
          f"Training took {r['training_seconds']:.2f} seconds with peak PyTorch allocation {r['training_peak_allocated_MiB']:.1f} MiB "
          'on the local 6 GB GPU. This is a single observed wall time, not a repeated timing benchmark. '
          'Parent construction was an earlier 71.86-second stage from cached moments/groups. No rental was used.', '',
          'The CC endpoint has 6,246 full static-linear tiles; the conditional 1.02105924 macro-area charge gives approximately '
          '6,377.54. Each stronger channel baseline uses 6,366 tiles. The small residual budget mismatch is explicit. '
          'These costs include the vocabulary matrix but are not measured latency, energy or full-array execution.', '',
          'This is a composition of established selection and fixed-mask recovery techniques. A successful score alone would '
          'not establish algorithmic novelty. Longer or more diverse recovery, another seed and a second model were not tested '
          'in this fixed 1M experiment.', '',
          '[Predeclared protocol](./CHEAP_RECOVERY_COMPOSITION_PROTOCOL.md) | '
          '[Frozen launch and historical controls](./cheap_recovery_launch.json) | '
          '[Raw new result](./results/cheap_recovery.jsonl) | '
          '[Audited comparisons](./results/cheap_recovery_summary.json)']
(ROOT/'validation/CHEAP_RECOVERY_REPORT.md').write_text('\n'.join(lines)+'\n')
print(json.dumps(result,indent=2))
