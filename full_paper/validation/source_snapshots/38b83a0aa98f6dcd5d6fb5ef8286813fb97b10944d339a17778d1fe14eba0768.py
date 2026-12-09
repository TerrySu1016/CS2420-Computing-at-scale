"""Seal only the development regression replay, not the final research recipe."""
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

destination = ROOT / 'validation/main_replay_launch.json'
assert not destination.exists()
sources = ['validation/prepare_main_replay.py', 'validation/replay_main_construction.py',
    'validation/run_main_replay_queue.py', 'validation/MAIN_CONSTRUCTION_REPLAY_PROTOCOL.md',
    'validation/main_construction.py', 'validation/layerwise_calibration.py',
    'validation/run_opt.py', 'validation/run_opt350.py', 'validation/run_phase3.py',
    'validation/run_phase4_curves.py', 'validation/run_head_ffn_baseline.py',
    'validation/prepare_phase3.py', 'ccpack/frontier.py', 'ccpack/conditional_packing.py',
    'ccpack/cheap_selection.py', 'ccpack/dual_ls.py', 'ccpack/torch_methods.py',
    'ccpack/moderate.py', 'ccpack/attention_compaction.py']
assets = ['.cache/proposalc/tokens/c4_seed0_n128_t2048.pt',
          '.cache/proposalc/tokens/c4_seed0_n128_t2048.json',
          '.cache/proposalc/phase3/cache_seed0.json',
          '.cache/proposalc/phase4_opt350/seed0/manifest.json',
          '.cache/proposalc/phase3/sensitivity_seed0.json',
          '.cache/proposalc/phase4/graph_sensitivity_seed0.json',
          '.cache/proposalc/phase4_opt350/seed0/sensitivity.json']
for model in ['opt-125m', 'opt-350m']:
    assets.extend(f'.cache/proposalc/{model}/{name}' for name in ['config.json', 'pytorch_model.bin'])
launch = {'status': 'frozen', 'study_stage': 'development_regression_only',
          'models': ['opt-125m', 'opt-350m'], 'calibration_seed': 0,
          'source_sha256': snapshot([ROOT / p for p in sources]),
          'asset_sha256': {p: digest(ROOT / p) for p in assets},
          'waits_for': 'all three OPT-125M fine head-grid development records',
          'future_endpoint_records': ['validation/results/opt125_head_grid_seed0.json',
               'validation/results/opt350_head_ffn_seed0.json',
               'validation/results/opt125_moderate_batch.jsonl',
               'validation/results/opt350_batch_transfer.jsonl'],
          'opens_independent_data': False}
destination.write_text(json.dumps(launch, indent=2) + '\n')
print('DEVELOPMENT REPLAY FROZEN', digest(destination), flush=True)
