"""Seal the symmetric lower CC grid before its endpoints are constructed."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation.prepare_main_confirmation import local_sources
from validation.prepare_phase3 import digest


def main():
    output = ROOT / 'validation/batch_lower_boundary_launch.json'
    assert not output.exists()
    entries = ['validation/prepare_batch_lower_boundary.py', 'validation/run_batch_lower_boundary.py',
               'validation/run_batch_lower_queue.py']
    sources = local_sources(ROOT, entries)
    sources['validation/BATCH_LOWER_BOUNDARY_EXTENSION.md'] = digest(ROOT / 'validation/BATCH_LOWER_BOUNDARY_EXTENSION.md')
    assets = {}
    def pin(name):
        assets[name] = digest(ROOT / name)
    for name in ['validation/main_replay_launch.json', 'validation/opt350_head_boundary_launch.json',
                 'validation/results/opt125_moderate_batch.jsonl', 'validation/results/opt350_batch_transfer.jsonl',
                 'validation/results/phase3.jsonl', 'validation/results/opt350_phase4.jsonl', 'validation/phase3_holdout.json']:
        pin(name)
    for model in ['opt-125m', 'opt-350m']:
        for name in ['pytorch_model.bin', 'config.json']:
            pin('.cache/proposalc/' + model + '/' + name)
    for seed in [0, 1, 2]:
        pin(f'.cache/proposalc/phase3/cache_seed{seed}.json')
        pin(f'.cache/proposalc/phase3/sensitivity_seed{seed}.json')
        pin(f'.cache/proposalc/phase4_opt350/seed{seed}/manifest.json')
        pin(f'.cache/proposalc/phase4_opt350/seed{seed}/sensitivity.json')
    record = {'status': 'frozen', 'created_utc': datetime.now(timezone.utc).isoformat(),
              'stage': 'development_lower_batch_boundary', 'seeds': [0, 1, 2],
              'ratios': {'opt-125m': [.775, .80], 'opt-350m': [.80, .825, .85]},
              'source_sha256': sources, 'asset_sha256': assets,
              'opens_independent_data': False, 'new_gradient_updates': 0, 'new_scoring_evaluations': 0}
    output.write_text(json.dumps(record, indent=2) + '\n')
    print('LOWER BATCH EXTENSION FROZEN', digest(output), flush=True)


if __name__ == '__main__':
    main()
