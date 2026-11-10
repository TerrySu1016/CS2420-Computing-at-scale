"""Audit both hardware-budget graph recovery comparators; retain all outcomes."""
import hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from validation.summarize_directions_screen import check_eval,paired
SPLITS=['validation','c4_heldout'];sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def read(name):return [json.loads(x) for x in (ROOT/'validation/results'/name).read_text().splitlines()]
def main():
 original=read('direction_c.jsonl');controls={};launches={}
 for key,suffix in [('fine','cost'),('kl','kl')]:
  rows=read(f'direction_c_{suffix}.jsonl');assert len(rows)==1 and rows[0]['status']=='completed'
  r=rows[0];controls[key]=r
  lp=ROOT/f'validation/direction_c_{suffix}_launch.json';launches[key]=json.loads(lp.read_text())
  assert r['launch_sha256']==sha(lp)
  for n,h in r['source_sha256'].items():assert sha(ROOT/'validation/source_snapshots'/(h+Path(n).suffix))==h
  assert r['optimizer_updates']==256 and r['skipped_updates']==0
  assert r['input_tokens']==1048576 and r['prediction_targets']==1046528
  assert r['frozen_parameters_unchanged'] and r['masked_weights_remain_zero']
  assert sha(ROOT/r['endpoint_path'])==r['endpoint_sha256']
  for state in ['before','after']:
   for split in SPLITS:check_eval(r[state][split])
  if key=='kl':
   expected={x['block']:x for x in launches[key]['literal_graph_choice']['choices']}
   for detail in r['layers']:
    assert detail['graph']['selected_indices_sha256']==expected[detail['block']]['selected_indices_sha256']
 dense=next(r for r in read('phase3.jsonl') if r['status']=='completed' and r['config']['recipe']=='dense')
 score=lambda r:max(r['after'][s]['ppl']/dense[s]['ppl'] for s in SPLITS)
 strongest=min(controls,key=lambda k:(score(controls[k]),k));g=controls[strongest];launch=launches[strongest]
 area=launch['cost_match']['packing_area_ratio'];items=[]
 for key,baseline in controls.items():
  for r in original:
   assert r['status']=='completed'
   for field in ['training_token_sha256','validation_sha256','heldout_sha256','optimizer_updates','input_tokens','prediction_targets']:
    assert r[field]==baseline[field],field
   if r['config']['mode']=='graph':continue
   full=r['hardware']['tiles']+r['hardware']['unchanged_linear_tiles']
   cost=area*full;graphcost=baseline['hardware']['area_adjusted_full_tiles']
   assert graphcost<=cost and cost-graphcost<12
   items.append({'candidate':r['config']['mode'],'baseline':key,'selected_development_baseline':key==strongest,
    'candidate_cost':cost,'graph_cost':graphcost,'residual_integer_cost_gap_fraction':cost/graphcost-1,
    'wt_ppl_ratio':r['after']['validation']['ppl']/baseline['after']['validation']['ppl'],
    'c4_paired_development':paired(r['after']['c4_heldout'],baseline['after']['c4_heldout'])})
 result={'complete':True,'control':g,'control_name':strongest,'all_controls':controls,'launch':launch,'comparisons':items,
 'selection_rule':'Minimum worst WT/C4 development PPL ratio to dense, among the two frozen graph allocation algorithms; no fresh data.',
 'control_ledger_sha256':{k:sha(ROOT/f'validation/results/direction_c_{v}.jsonl') for k,v in [('fine','cost'),('kl','kl')]},
 'original_ledger_sha256':sha(ROOT/'validation/results/direction_c.jsonl'),'analysis_source_sha256':sha(Path(__file__))}
 (ROOT/'validation/results/direction_c_cost_summary.json').write_text(json.dumps(result,indent=2))
 lines=['# Equal recovery with stronger hardware-budget graph baselines','',
 'All methods use the same one-pass training data and 256-update schedule. Both stronger graph baselines receive 6,366 static-linear tiles, compared with 6,246 for CC/hybrid. Charging the latter global area ratio gives a packing cost cap of '+f'{area*6246:.4f}'+'. Graph uses the largest affordable tile increment; the residual cap difference is under 0.2%.',
 'Two allocation algorithms are included: the existing 128-channel fine-grid quadratic sensitivity allocation, and actual isolated-layer full-model KL scores with D\'s candidate table and exact allocator. Neither uses fresh confirmation data.',
 f"The stronger development control by minimum worst-dataset ratio to dense is **{strongest}**. Both remain in the report.",'',
 '| Method | WT after | C4 after | Area-adjusted full static-linear work | Retained trainable block weights |',
 '|---|---:|---:|---:|---:|']
 for label,r in [(k+' graph, area budget',r) for k,r in controls.items()]+[(r['config']['mode']+', equal tiles',r) for r in original]:
  cost=6366 if 'area budget' in label else 6246*(1 if r['config']['mode']=='graph' else area)
  lines.append(f"| {label} | {r['after']['validation']['ppl']:.5f} | {r['after']['c4_heldout']['ppl']:.5f} | {cost:.4f} | {r['trainable_retained_weights']:,} |")
 lines+=['','| Candidate / area-budget graph | WT ratio | C4 ratio | Paired C4 95% CI, development |','|---|---:|---:|---|']
 for r in items:
  q=r['c4_paired_development'];lo,hi=q['ci95']
  lines.append(f"| {r['candidate']} / {r['baseline']} | {r['wt_ppl_ratio']:.5f} | {q['ppl_ratio']:.5f} | [{lo:.5f}, {hi:.5f}] |")
 lines+=['','Graph is coupled FFN channel pruning with compensation and its own allocation. CC/hybrid also have attention-projection packing candidates at this aggressive budget; this is a comparison of supported recipes, not an isolated same-layer mask experiment.',
 'The recovery protocol matches data and optimizer updates, not exact training FLOPs. These are development outcomes, not evidence of future-seed robustness, a +10% quality pass, measured acceleration, or gradient-free compression.',
 '[Fine-grid control protocol](DIRECTION_C_COST_CONTROL.md) | [Whole-model KL control protocol](DIRECTION_C_KL_CONTROL.md) | [Audited summary](results/direction_c_cost_summary.json) | [All directions](DIRECTIONS_SCREEN_REPORT.md)','']
 (ROOT/'validation/DIRECTION_C_COST_REPORT.md').write_text('\n'.join(lines),encoding='utf8')
 print(json.dumps({'complete':True,'strongest_development_graph':strongest,'comparisons':items}))
if __name__=='__main__':main()
