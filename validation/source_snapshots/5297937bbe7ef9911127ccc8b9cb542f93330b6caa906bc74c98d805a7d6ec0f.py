"""Freeze C's one-pass finalist only after every declared screen and control."""
import hashlib,json,math
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def read(n):return [json.loads(x) for x in (ROOT/'validation/results'/n).read_text().splitlines()]
def main():
 target=ROOT/'validation/directions_confirmation_launch.json'
 assert not target.exists() and not (ROOT/'validation/results/directions_confirmation.jsonl').exists()
 screen=json.loads((ROOT/'validation/results/directions_screen_summary.json').read_text())
 cost=json.loads((ROOT/'validation/results/direction_c_cost_summary.json').read_text())
 assert screen['complete'] and cost['complete'] and not screen['failures']
 assert all(r['architecture_k']==0 for r in screen['d'] if r['mode']=='mixed')
 original={r['config']['mode']:r for r in read('direction_c.jsonl') if r['status']=='completed'}
 four={r['config']['mode']:r for r in read('direction_c4.jsonl') if r['status']=='completed'}
 dense=next(r for r in read('phase3.jsonl') if r['status']=='completed' and r['config']['recipe']=='dense')
 # This generator supports the inspected one-pass hybrid selection only.
 # Fail rather than silently select a different endpoint if later data disagree.
 score=lambda r:max(r['after'][s]['ppl']/dense[s]['ppl'] for s in ['validation','c4_heldout'])
 best=min([(score(r),epochs,mode) for epochs,rows in [(1,original),(4,four)] for mode,r in rows.items() if mode!='graph'])
 assert best[1:]==(1,'hybrid'),best
 candidate=original['hybrid'];baseline=cost['control']
 assert all(candidate['after'][s]['ppl']<baseline['after'][s]['ppl'] for s in ['validation','c4_heldout'])
 data=json.loads((ROOT/'validation/directions_data.json').read_text())
 plans=[{'id':'dense','model':'opt125','kind':'dense','seed':0}]
 other=next(r for k,r in cost['all_controls'].items() if k!=cost['control_name'])
 endpoints=[('hybrid_1m',candidate),('graph_area_1m',baseline),('graph_area_alternate_1m',other),('graph_tiles_1m',original['graph']),('cc_1m',original['cc'])]
 for name,r in endpoints:
  assert r['status']=='completed' and sha(ROOT/r['endpoint_path'])==r['endpoint_sha256']
  plans.append({'id':name,'model':'opt125','kind':'recovery','seed':0,
   'endpoint_path':r['endpoint_path'],'endpoint_sha256':r['endpoint_sha256']})
 comparisons=[
  {'label':'hybrid vs area-budget graph, both 1M','candidate_ids':['hybrid_1m'],'baseline_ids':['graph_area_1m'],'primary':True,'ratio_margin':1.},
  {'label':'hybrid vs original dense, +10% fresh-C4 tolerance','candidate_ids':['hybrid_1m'],'baseline_ids':['dense'],'primary':True,'ratio_margin':1.1},
  {'label':'hybrid vs equal-tile graph, both 1M','candidate_ids':['hybrid_1m'],'baseline_ids':['graph_tiles_1m'],'primary':False,'ratio_margin':1.},
  {'label':'pure CC vs area-budget graph, both 1M','candidate_ids':['cc_1m'],'baseline_ids':['graph_area_1m'],'primary':False,'ratio_margin':1.},
  {'label':'hybrid vs pure CC, both 1M','candidate_ids':['hybrid_1m'],'baseline_ids':['cc_1m'],'primary':False,'ratio_margin':1.},
  {'label':'hybrid vs alternate area-budget graph, both 1M','candidate_ids':['hybrid_1m'],'baseline_ids':['graph_area_alternate_1m'],'primary':True,'ratio_margin':1.}]
 sources=['validation/run_directions_confirmation.py','validation/summarize_directions_confirmation.py',
  'validation/freeze_directions_finalist.py','validation/run_opt.py','validation/prepare_phase3.py',
  'validation/run_phase3.py','validation/run_phase4_curves.py','ccpack/moderate.py','ccpack/dual_ls.py',
  'ccpack/shared_selection.py','ccpack/producer_compaction.py']
 assets=['validation/directions_data.json','validation/results/directions_screen_summary.json',
  'validation/results/direction_c_cost_summary.json','validation/results/predecode_control_summary.json',
  'validation/direction_c_launch_v2.json','validation/direction_c4_launch.json','validation/direction_c_cost_launch.json','validation/direction_c_kl_launch.json',
  '.cache/proposalc/opt-125m/config.json','.cache/proposalc/opt-125m/pytorch_model.bin',
  *[p['endpoint_path'] for p in plans if 'endpoint_path' in p]]
 asset_hashes={n:sha(ROOT/n) for n in assets}
 confirm=data['groups']['confirmation'];assert sha(ROOT/confirm['token_path'])==confirm['file_sha256']
 asset_hashes[confirm['token_path']]=confirm['file_sha256']
 launch={'created_utc':datetime.now(timezone.utc).isoformat(),'development_screen_complete':True,
  'selected_direction':'C: fixed-mask limited recovery, hybrid packing recipe',
  'selection_reason':'A loses too much quality; B shows no robust larger-model quality or net cost advantage; D chooses pure graph at every screened cost. C retains the clearest quality advantage after matched recovery and the stronger area-budget graph control. One-pass hybrid has the best worst-dataset development ratio among the tested recovery candidates. It remains a candidate research direction, not a successful +10% deployment result.',
  'development_quality_gate_both_within_10pct':score(candidate)<=1.1,
  'promotion_rule':'Fresh superiority over BOTH area-budget graph allocators and fresh +10% tolerance must all pass, and the original two-development-dataset +10% gate must pass. Otherwise retain only any confirmed narrower finding; do not relabel as a usable 75% solution.',
  'cost_assumptions':cost['launch']['cost_match'],'selected_graph_allocator':cost['control_name'],
  'statistical_scope':'One fixed calibration/training pipeline. Paired document intervals only; no future-seed or model-family population claim. All primary criteria required.',
  'confirmation_token_sha256':confirm['token_sha256'],'plans':plans,'comparisons':comparisons,
  'source_sha256':{n:sha(ROOT/n) for n in sources},'asset_sha256':asset_hashes}
 for n,h in launch['source_sha256'].items():
  archive=ROOT/'validation/source_snapshots'/(h+Path(n).suffix)
  if not archive.exists():archive.write_bytes((ROOT/n).read_bytes())
 target.write_text(json.dumps(launch,indent=2))
 print(json.dumps({'launch_sha256':sha(target),'selected':launch['selected_direction'],'development_gate10':launch['development_quality_gate_both_within_10pct']}))

if __name__=='__main__':main()
