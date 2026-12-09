"""Freeze the stronger second-model baseline before observing its scores."""
import json,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

out=ROOT/'validation/opt350_head_ffn_launch.json'
if out.exists():raise RuntimeError('Preserve head-frontier launch')
files=['validation/prepare_opt350_head_ffn.py','validation/run_opt350_head_ffn.py','validation/run_opt350_head_queue.py',
    'validation/OPT350_HEAD_FFN_PROTOCOL.md','validation/run_head_ffn_baseline.py','validation/run_phase4_curves.py',
    'validation/run_phase3.py','validation/run_opt350.py','validation/run_opt.py','ccpack/attention_compaction.py',
    'ccpack/dual_ls.py','ccpack/torch_methods.py','tests/test_attention_compaction.py','tests/test_head_ffn_allocator.py']
assets=['.cache/proposalc/opt-350m/pytorch_model.bin','.cache/proposalc/opt-350m/config.json',
    'validation/results/opt350_phase4.jsonl','validation/phase3_holdout.json']+[
    f'.cache/proposalc/phase4_opt350/seed{s}/manifest.json' for s in [0,1,2]]
record={'created_utc':datetime.now(timezone.utc).isoformat(),'seeds':[0,1,2],
    'ffn_widths':list(range(4096,2047,-128)),'head_removals':[0,2,4,8],'retentions':[.90,.925,.935,.95],
    'source_sha256':snapshot([ROOT/p for p in files]),'asset_sha256':{p:digest(ROOT/p) for p in assets},
    'confirmation_opened':False}
out.write_text(json.dumps(record,indent=2)+'\n');print('OPT350 HEAD FRONTIER FROZEN',digest(out))
