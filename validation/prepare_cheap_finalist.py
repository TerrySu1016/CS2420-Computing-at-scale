"""Select on development only, then freeze follow-up and fresh evaluation."""
import json,math,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from validation.prepare_phase3 import digest
from validation.provenance import snapshot
launch=json.loads((ROOT/'validation/cheap_screen_launch.json').read_text())
rows=[json.loads(s) for s in (ROOT/launch['ledger']).read_text().splitlines()]
rows=[r for r in rows if r['status']=='completed']
assert len(rows)==5 and {r['config']['method'] for r in rows}=={p['method'] for p in launch['plans']}
extension=json.loads((ROOT/'validation/conditional_extension_launch.json').read_text())
extra=[json.loads(s) for s in (ROOT/extension['ledger']).read_text().splitlines()]
extra=[r for r in extra if r['status']=='completed'];assert len(extra)==2
rows+=extra
launch['source_sha256'].update(extension['source_sha256'])
base=next(r for r in rows if r['config']['method']=='score_ls')
eligible=[r for r in rows if r['compression_seconds']<=3*base['compression_seconds']
    and all(r[k]['ppl']<base[k]['ppl'] for k in ['validation','development_c4'])]
if not eligible:raise RuntimeError('No finalist passed the frozen development rule')
winner=min(eligible,key=lambda r:sum(math.log(r[k]['ppl']) for k in ['validation','development_c4']))
method=winner['config']['method'];data=json.loads((ROOT/'validation/cheap_confirmation_data.json').read_text())
out=ROOT/'validation/cheap_finalist_launch.json'
if out.exists():raise RuntimeError('Preserve frozen finalist')
launch.update(created_utc=datetime.now(timezone.utc).isoformat(),finalist=method,
    plans=[{'method':method,'rho':rho,'seed':seed} for seed,rho in [(1,.75),(0,.875),(1,.875)]],
    selected_by='Best mean development log-PPL among both-dataset improvers within 3x matched baseline compression time',
    development_ledger_sha256=digest(ROOT/'validation/results/cheap_screen.jsonl'),
    extension_ledger_sha256=digest(ROOT/extension['ledger']),
    finalist_endpoint_sha256=winner['endpoint_sha256'],confirmation=data,
    primary='Paired new-document NLL differences, mean over two fixed calibration seeds; 20000 draws, 97.5% two-sided intervals',
    bootstrap_seed=242083,retained_gain_target=.8,compression_multiplier_target=3,
    build_ledger='validation/results/cheap_finalist_builds.jsonl',evaluation_ledger='validation/results/cheap_confirmation.jsonl')
launch['source_sha256'].update(snapshot([ROOT/p for p in ['validation/prepare_cheap_finalist.py','validation/build_cheap_finalists.py','validation/evaluate_cheap_confirmation.py',
    'validation/run_cheap_transfer.py','validation/run_direction_a.py','validation/run_opt350.py','validation/run_compaction_followup.py','ccpack/frontier.py']]))
launch['transfer']={'model':'opt350','rho':.9,'seed':0,'methods':['score_ls',method],
    'status':'Exploratory fixed-method transfer, one calibration pipeline; no architecture or scaling-law inference'}
from validation import run_opt350 as opt350
for p in [opt350.DEST/'seed0/manifest.json',opt350.DEST/'seed0/sensitivity.json',ROOT/'.cache/proposalc/opt-350m/pytorch_model.bin',ROOT/'.cache/proposalc/opt-350m/config.json']:
    launch['asset_sha256'][str(p.relative_to(ROOT))]=digest(p)
launch['asset_sha256'].update({data['token_path']:data['file_sha256'],'validation/cheap_confirmation_data.json':digest(ROOT/'validation/cheap_confirmation_data.json'),
    'validation/results/ls_selection.jsonl':digest(ROOT/'validation/results/ls_selection.jsonl')})
old=[json.loads(s) for s in (ROOT/'validation/results/ls_selection.jsonl').read_text().splitlines()]
launch['references']=[{k:r[k] for k in ['config','endpoint_path','endpoint_sha256','compression_seconds','calibration_sha256']} for r in old]
launch['selected_development']={k:winner[k] for k in ['config','endpoint_path','endpoint_sha256','compression_seconds','calibration_sha256']}
out.write_text(json.dumps(launch,indent=2));print('FINALIST',method,'FROZEN',digest(out),flush=True)
