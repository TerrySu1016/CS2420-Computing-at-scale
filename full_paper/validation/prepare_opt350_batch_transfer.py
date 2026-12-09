"""Freeze the exact earlier batch-OBS finalist before new transfer scores."""
import json,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

out=ROOT/'validation/opt350_batch_transfer_launch.json'
if out.exists():raise RuntimeError('Preserve batch transfer launch')
for name in ['opt350_cheap_transfer.jsonl','opt350_batch_transfer.jsonl']:
    assert not (ROOT/'validation/results'/name).exists(),'Declare before new transfer quality'
sources=['validation/prepare_opt350_batch_transfer.py','validation/run_opt350_batch_transfer.py',
    'validation/run_opt350_batch_queue.py','validation/OPT350_BATCH_SELECTION_EXTENSION.md',
    'ccpack/conditional_packing.py','ccpack/cheap_selection.py','ccpack/dual_ls.py',
    'ccpack/moderate.py','ccpack/core.py','validation/run_opt.py','validation/run_opt350.py',
    'validation/prepare_phase3.py','validation/provenance.py',
    'tests/test_conditional_packing.py','tests/test_cheap_selection.py']
assets=['validation/results/opt350_refined.jsonl','validation/results/opt350_phase4.jsonl',
    'validation/results/cheap_transfer.jsonl','validation/cheap_finalist_launch.json',
    'validation/opt350_cheap_transfer_launch.json','validation/opt350_head_ffn_launch.json',
    '.cache/proposalc/opt-350m/pytorch_model.bin','.cache/proposalc/opt-350m/config.json',
    'validation/phase3_holdout.json']+[f'.cache/proposalc/phase4_opt350/seed{s}/manifest.json' for s in [0,1,2]]
record={'created_utc':datetime.now(timezone.utc).isoformat(),
    'plans':[{'seed':s,'rho':.875,'method':'obs_parallel'} for s in [0,1,2]],
    'source_sha256':snapshot([ROOT/p for p in sources]),'asset_sha256':{p:digest(ROOT/p) for p in assets},
    'confirmation_opened':False,'primary_method_fixed_before_new_scores':'obs_parallel',
    'quality_gate':'All three seeds <= 1.10 times dense on both development sets.'}
out.write_text(json.dumps(record,indent=2)+'\n');print('BATCH TRANSFER FROZEN',digest(out))
