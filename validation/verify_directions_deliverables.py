"""Final read-only freeze, evidence, and local-link audit; no model reruns."""
import hashlib,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
launch=json.loads((ROOT/'validation/directions_confirmation_launch.json').read_text())
for name,h in {**launch['source_sha256'],**launch['asset_sha256']}.items():assert sha(ROOT/name)==h,name
decision=json.loads((ROOT/'validation/results/directions_final_decision.json').read_text())
for name,h in decision['source_sha256'].items():assert sha(ROOT/name)==h,name
rows=[json.loads(x) for x in (ROOT/'validation/results/directions_confirmation.jsonl').read_text().splitlines()]
assert len(rows)==6 and all(r['status']=='completed' for r in rows)
assert {r['id'] for r in rows}=={p['id'] for p in launch['plans']}
assert decision['fresh_superiority_confirmed'] and not decision['usable_75pct_result_demonstrated']
documents=['ProposalC_Directions_Decision_zh.md','ProposalC_Directions_Research_Decision.md',
 'validation/DIRECTIONS_SCREEN_REPORT.md','validation/DIRECTIONS_CONFIRMATION_REPORT.md',
 'validation/DIRECTION_C_COST_REPORT.md','validation/PREDECODE_CONTROL_REPORT.md']
links=0
for name in documents:
 p=ROOT/name;text=p.read_text(encoding='utf8');assert '\ufffd' not in text
 for link in re.findall(r'\]\(([^)]+)\)',text):
  if link.startswith(('http:','https:','#')):continue
  target=(p.parent/link.split('#')[0]).resolve();assert target.exists(),(name,link)
  links+=1
assert (ROOT/'validation/figures/directions/final_confirmation.pdf').read_bytes().startswith(b'%PDF')
result={'passed':True,'frozen_source_and_asset_files':len({**launch['source_sha256'],**launch['asset_sha256']}),
 'completed_confirmation_models':len(rows),'local_links_checked':links,'documents_checked':len(documents),
 'fresh_superiority':True,'usable_quality_gate':False,'model_reruns':0}
(ROOT/'validation/results/directions_final_audit.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result))
