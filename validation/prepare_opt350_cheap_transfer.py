"""Freeze source/asset identities before any transfer quality is evaluated."""
import json,sys
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

out=ROOT/'validation/opt350_cheap_transfer_launch.json'
if out.exists():raise RuntimeError('Preserve transfer launch')
sources=['validation/prepare_opt350_cheap_transfer.py','validation/run_opt350_cheap_transfer.py',
    'validation/run_opt350_transfer_queue.py','validation/OPT350_CHEAP_SELECTION_TRANSFER_PROTOCOL.md',
    'ccpack/cheap_selection.py','ccpack/dual_ls.py','ccpack/moderate.py','ccpack/core.py',
    'validation/run_opt.py','validation/run_opt350.py','validation/prepare_phase3.py','validation/provenance.py']
assets=['validation/results/opt350_refined.jsonl','validation/results/opt350_phase4.jsonl',
    '.cache/proposalc/opt-350m/pytorch_model.bin','.cache/proposalc/opt-350m/config.json',
    'validation/phase3_holdout.json']+[f'.cache/proposalc/phase4_opt350/seed{s}/manifest.json' for s in [0,1,2]]
record={'created_utc':datetime.now(timezone.utc).isoformat(),'plans':[
    {'seed':s,'rho':.875,'method':'diagonal_obs_ls'} for s in [0,1,2]],
    'source_sha256':snapshot([ROOT/p for p in sources]),'asset_sha256':{p:digest(ROOT/p) for p in assets},
    'confirmation_opened':False,'quality_gate':'All three seeds <= 1.10 times dense on both development sets.'}
out.write_text(json.dumps(record,indent=2)+'\n');print('OPT350 TRANSFER FROZEN',digest(out))
