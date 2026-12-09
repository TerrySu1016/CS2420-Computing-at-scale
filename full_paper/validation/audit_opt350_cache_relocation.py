"""Verify bytes around a storage-only cache relocation; this script moves nothing."""
import argparse, hashlib, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('stage', choices=['before', 'after'])
args = parser.parse_args()
directory = ROOT / '.cache/proposalc/phase4_opt350'
output = ROOT / 'validation/results/opt350_cache_relocation.json'
def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()
if args.stage == 'before':
    assert not output.exists()
    files = {str(path.relative_to(directory)): {'sha256': digest(path), 'bytes': path.stat().st_size}
             for path in directory.rglob('*') if path.is_file()}
    record = {'status': 'before_move_audited', 'original_path': str(directory),
              'target_path': 'C:\\Users\\86138\\.cache\\proposalc\\opt350_moments_20261110',
              'files': files, 'bytes': sum(r['bytes'] for r in files.values()),
              'scope': 'Relocate currently inactive 350M calibration cache, preserve all original paths through a junction.'}
else:
    record = json.loads(output.read_text())
    assert record['status'] == 'before_move_audited'
    files = {str(path.relative_to(directory)) for path in directory.rglob('*') if path.is_file()}
    assert files == set(record['files'])
    for name, expected in record['files'].items():
        path = directory / name
        assert path.stat().st_size == expected['bytes'] and digest(path) == expected['sha256'], name
    record.update(status='after_move_all_hashes_verified', original_paths_preserved=True, new_quality_evaluations=0)
output.write_text(json.dumps(record, indent=2) + '\n')
print('OPT350 CACHE STORAGE', record['status'], len(record['files']), record['bytes'], flush=True)
