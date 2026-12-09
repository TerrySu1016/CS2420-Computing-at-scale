"""Seal the complete strong control grid before any new PPL is observed."""
import json, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

destination = ROOT / 'validation/opt125_head_grid_launch.json'
if destination.exists():
    raise RuntimeError('Preserve strong-control launch')
sources = ['validation/prepare_opt125_head_grid.py', 'validation/run_opt125_head_grid.py',
    'validation/run_opt125_head_grid_queue.py', 'validation/OPT125_HEAD_GRID_PROTOCOL.md',
    'validation/run_head_ffn_baseline.py', 'validation/run_phase4_curves.py', 'validation/run_phase3.py',
    'validation/run_opt.py', 'ccpack/frontier.py', 'ccpack/attention_compaction.py',
    'ccpack/dual_ls.py', 'ccpack/torch_methods.py', 'tests/test_attention_compaction.py',
    'tests/test_head_ffn_allocator.py']
assets = ['.cache/proposalc/opt-125m/pytorch_model.bin', '.cache/proposalc/opt-125m/config.json',
    '.cache/proposalc/direction_d/candidates_seed0.json', 'validation/results/head_ffn_baseline.json',
    'validation/phase3_holdout.json'] + [f'.cache/proposalc/phase3/cache_seed{s}.json' for s in [0, 1, 2]]
old = json.loads((ROOT / '.cache/proposalc/direction_d/candidates_seed0.json').read_text())
overrides = {}
for name, sha in old['source_sha256'].items():
    current = digest(ROOT / name)
    if current != sha:
        assert name.replace('\\', '/') in ['validation/run_direction_d.py', 'validation/hardware_cost_profiles.py']
        archive = ROOT / 'validation/source_snapshots' / (sha + '.py')
        assert digest(archive) == sha
        overrides[name] = {'historical_sha256': sha, 'current_sha256': current,
                           'archive_path': str(archive.relative_to(ROOT))}
        assets.append(str(archive.relative_to(ROOT)))
        sources.append(name)
assert len(overrides) == 2
record = {'status': 'frozen', 'created_utc': datetime.now(timezone.utc).isoformat(), 'seeds': [0, 1, 2],
          'widths': list(range(3072, 1535, -128)), 'head_removals': [0, 2, 4, 6],
          'retentions': [.775, .80, .82, .85, .875], 'historical_score_sources': overrides,
          'source_sha256': snapshot([ROOT / name for name in sources]),
          'asset_sha256': {name: digest(ROOT / name) for name in assets}, 'confirmation_opened': False}
destination.write_text(json.dumps(record, indent=2) + '\n')
print('OPT125 HEAD GRID FROZEN', digest(destination), flush=True)
