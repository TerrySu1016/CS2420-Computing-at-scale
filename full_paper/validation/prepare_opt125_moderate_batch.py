"""Freeze the one moderate 125M budget before its first quality evaluation."""
import json,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from validation.prepare_phase3 import digest
from validation.provenance import snapshot
p=ROOT/'validation/opt125_moderate_batch_launch.json'
if p.exists():raise RuntimeError('Preserve moderate launch')
sources=['validation/prepare_opt125_moderate_batch.py','validation/run_opt125_moderate_batch.py',
    'validation/run_opt125_moderate_queue.py','validation/OPT125_MODERATE_BATCH_PROTOCOL.md',
    'ccpack/conditional_packing.py','ccpack/cheap_selection.py','ccpack/dual_ls.py','ccpack/core.py',
    'ccpack/moderate.py','validation/run_phase3.py','validation/run_opt.py',
    'validation/prepare_phase3.py','validation/provenance.py']
assets=['validation/results/phase4_refined.jsonl','validation/results/phase4_curves.jsonl',
    'validation/cheap_finalist_launch.json','.cache/proposalc/opt-125m/pytorch_model.bin',
    'validation/phase3_holdout.json']+[f'.cache/proposalc/phase3/cache_seed{s}.json' for s in [0,1,2]]
r={'created_utc':datetime.now(timezone.utc).isoformat(),'plans':[{'seed':s,'rho':.82,'method':'obs_parallel'} for s in [0,1,2]],
    'source_sha256':snapshot([ROOT/n for n in sources]),'asset_sha256':{n:digest(ROOT/n) for n in assets},
    'confirmation_opened':False,'development_budget_choice':True}
p.write_text(json.dumps(r,indent=2)+'\n');print('MODERATE 125 FROZEN',digest(p))
