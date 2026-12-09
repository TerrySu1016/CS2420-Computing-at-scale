"""Complete the two missing 350M/75% CC seeds without modifying old ledgers.

This is the existing partial-pair, sensitivity-allocated CC protocol. It is not
the unavailable LC method mentioned in the team's November checklist.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / 'validation/results/checklist_20261130'
LEDGER = OUT / 'opt350_cc_completion.jsonl'
sys.path.insert(0, str(ROOT))


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for part in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(part)
    return h.hexdigest()


def save(path, obj):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(obj, indent=2) + '\n', encoding='utf-8')
    temp.replace(path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', type=int, choices=(1, 2))
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if args.seed is not None:
        from validation import run_opt350
        run_opt350.LEDGER = LEDGER
        sys.argv = ['run_opt350.py', '--recipe', 'cc_sensitive', '--rho', '0.75',
                    '--seed', str(args.seed)]
        run_opt350.main()
        return

    sources = ['validation/run_opt350.py', 'validation/prepare_opt350.py',
               'validation/run_opt.py', 'validation/run_phase4_curves.py',
               'ccpack/dual_ls.py', 'ccpack/moderate.py',
               'validation/PHASE4_SECOND_MODEL_PROTOCOL.md',
               'validation/checklist_20261130/run_cc_completion.py']
    record = {
        'started_utc': datetime.now(timezone.utc).isoformat(),
        'status': 'preflight',
        'purpose': 'Complete CC-only seeds 1 and 2; LC comparison remains pending its implementation.',
        'model': 'facebook/opt-350m', 'method': 'cc_sensitive',
        'retained_block_tile_fraction': 0.75, 'block_tile_count': 13824,
        'dense_block_tile_count': 18432,
        'unchanged_linear_tiles': 1636,
        'seeds': [1, 2], 'gradient_updates': 0,
        'gate_relative_ppl_increase': 0.10,
        'evaluation': ['full WikiText-2 validation', 'existing 64-document C4 development holdout'],
        'selection': 'Existing per-seed dense moments, RIA partial pairs and sensitivity allocation.',
        'compensation': 'Existing FP32 anchored LS, FP16 model; TF32 disabled.',
        'role': 'Adaptive development completion; not a fresh confirmation sample.',
        'source_sha256': {s: sha(ROOT / s) for s in sources},
        'cache_manifests': {}, 'jobs': [], 'per_job_timeout_seconds': 1800,
    }
    save(OUT / 'launch.json', record)
    # Fail before any model work if repaired disk contents do not match caches.
    for seed in (1, 2):
        directory = ROOT / '.cache/proposalc/phase4_opt350' / f'seed{seed}'
        path = directory / 'manifest.json'
        meta = json.loads(path.read_text())
        sensitivity = json.loads((directory / 'sensitivity.json').read_text())
        assert meta['status'] == sensitivity['status'] == 'completed'
        assert meta['calibration_sha256'] == sensitivity['calibration_sha256']
        for layer in meta['layers']:
            assert sha(ROOT / layer['moment_path']) == layer['moment_sha256']
        record['cache_manifests'][str(seed)] = {
            'manifest_sha256': sha(path),
            'sensitivity_sha256': sha(directory / 'sensitivity.json'),
            'calibration_sha256': meta['calibration_sha256'],
            'checked_moment_files': len(meta['layers']),
        }
    record['status'] = 'running'
    save(OUT / 'launch.json', record)
    for seed in (1, 2):
        print(f'Running existing OPT-350M CC, rho=0.75, seed={seed}', flush=True)
        log = OUT / f'cc350_seed{seed}.log'
        start = time.monotonic()
        try:
            with log.open('a', encoding='utf-8') as stream:
                result = subprocess.run(
                    [sys.executable, '-u', str(Path(__file__).resolve()), '--seed', str(seed)],
                    cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, timeout=1800,
                )
            code = result.returncode
            error = None
        except subprocess.TimeoutExpired:
            code, error = -1, 'Per-job 1800-second limit exceeded'
        record['jobs'].append({'seed': seed, 'exit_code': code, 'error': error,
                               'seconds': time.monotonic() - start,
                               'log': log.relative_to(ROOT).as_posix()})
        save(OUT / 'launch.json', record)
        if code != 0:
            record['status'] = 'failed'
            save(OUT / 'launch.json', record)
            raise RuntimeError(f'Failed seed {seed}; inspect {log}')
    for name, expected in record['source_sha256'].items():
        assert sha(ROOT / name) == expected, f'Source changed: {name}'
    record.update(status='completed', finished_utc=datetime.now(timezone.utc).isoformat())
    save(OUT / 'launch.json', record)
    print('Both missing CC seeds completed; LC has not been substituted.', flush=True)


if __name__ == '__main__':
    main()
