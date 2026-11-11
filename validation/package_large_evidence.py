"""Losslessly archive large text evidence and certified netlists for Git hosting.

Original bytes remain locally. Run archive only after the main campaign ends.
Restore verifies size and SHA-256 and never overwrites a different file.
"""
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'validation/large_evidence_manifest.json'
CHUNK = 1024 * 1024


def identity(path, compressed=False):
    sha, count = hashlib.sha256(), 0
    opener = gzip.open if compressed else open
    with opener(path, 'rb') as stream:
        while data := stream.read(CHUNK):
            sha.update(data)
            count += len(data)
    return {'bytes': count, 'sha256': sha.hexdigest()}


def local_path(relative):
    path = ROOT / relative
    if Path(relative).is_absolute() or not path.resolve().is_relative_to(ROOT.resolve()):
        raise ValueError('Evidence path must stay inside the repository: ' + relative)
    return path


def candidates():
    raw = subprocess.check_output(
        ['git', 'ls-files', '--others', '--exclude-standard', '-z'], cwd=ROOT)
    result = []
    for name in raw.decode('utf8').split('\0'):
        if not name:
            continue
        path = local_path(name)
        if (name.startswith(('validation/results/', 'validation/logs/'))
                and path.suffix in {'.json', '.jsonl', '.log', '.guide', '.txt', '.xml'}
                and path.is_file() and path.stat().st_size >= 10 * CHUNK):
            result.append(name)
    # These exact generated netlists are ignored as raw files. Preserve their
    # certified bytes too, so a published catalog can be checked after restore.
    catalog = json.loads((ROOT / 'validation/results/certified_hardware_catalog.json').read_text())
    assert catalog['status'] == 'audited' and len(catalog['designs']) == 10
    for design in catalog['designs']:
        label = design['id'].removeprefix('one_hop_')
        certificate = json.loads((ROOT / 'validation/results/final_netlist_certificate_v2' / label / 'record.json').read_text())
        assert certificate['status'] == 'completed'
        for name, key in [(design['parent'] + '/mapped.v', 'mapped_netlist_sha256'),
                          (design['final'] + '/physical.v', 'final_netlist_sha256')]:
            if identity(local_path(name))['sha256'] != certificate[key]:
                raise RuntimeError('Preserve and review changed certified netlist: ' + name)
            result.append(name)
    return sorted(set(result))


def archive():
    status = json.loads((ROOT / 'validation/results/main_campaign_continuation_v2_execution.json').read_text())
    result = json.loads((ROOT / 'validation/results/main_confirmation_analysis.json').read_text())
    if status['status'] != 'completed' or result['status'] != 'audited':
        raise RuntimeError('Finish and audit the complete main campaign before packaging')
    if MANIFEST.exists():
        raise RuntimeError('Preserve the existing archive manifest')
    names = candidates()
    assert names
    records = []
    for name in names:
        source = local_path(name)
        target = local_path(name + '.gz')
        original = identity(source)
        with target.open('xb') as output:
            with gzip.GzipFile(filename='', fileobj=output, mode='wb', mtime=0) as zipped:
                with source.open('rb') as stream:
                    while data := stream.read(CHUNK):
                        zipped.write(data)
        if identity(target, compressed=True) != original or identity(source) != original:
            raise RuntimeError('Byte identity failed; retain files for review: ' + name)
        records.append({'original_path': name, 'archive_path': name + '.gz',
                        'original': original, 'archive': identity(target)})
        print('ARCHIVED', name, original['bytes'], records[-1]['archive']['bytes'], flush=True)
    marker = '# Losslessly archived large evidence; restore with validation/package_large_evidence.py'
    ignore = ROOT / '.gitignore'
    prior = ignore.read_text(encoding='utf8')
    if marker in prior or any(any(c in name for c in '\r\n*?[]') for name in names):
        raise RuntimeError('Review ignore entries before changing them')
    with MANIFEST.open('x', encoding='utf8') as stream:
        json.dump({'created_utc': datetime.now(timezone.utc).isoformat(),
                   'format': 'deterministic gzip, unchanged original bytes',
                   'original_files_retained_locally': True,
                   'scope': 'Large new text evidence and twenty mapped/final netlists from the ten certified circuits.',
                   'records': records}, stream, indent=2)
        stream.write('\n')
    ignore.write_text(prior.rstrip() + '\n\n' + marker + '\n' +
                      '\n'.join('/' + name for name in names) + '\n', encoding='utf8')
    print('MANIFEST', len(records), str(MANIFEST.relative_to(ROOT)))


def verify_or_restore(restore=False):
    manifest = json.loads(MANIFEST.read_text(encoding='utf8'))
    for row in manifest['records']:
        source = local_path(row['archive_path'])
        target = local_path(row['original_path'])
        if identity(source) != row['archive'] or identity(source, True) != row['original']:
            raise RuntimeError('Archive identity mismatch: ' + row['archive_path'])
        if target.exists():
            if identity(target) != row['original']:
                raise RuntimeError('Preserve conflicting existing file: ' + row['original_path'])
        elif restore:
            target.parent.mkdir(parents=True, exist_ok=True)
            partial = target.with_name(target.name + '.restore-partial')
            with partial.open('xb') as output, gzip.open(source, 'rb') as stream:
                count = 0
                while data := stream.read(CHUNK):
                    count += len(data)
                    if count > row['original']['bytes']:
                        raise RuntimeError('Unexpected decompressed size')
                    output.write(data)
            if identity(partial) != row['original'] or target.exists():
                raise RuntimeError('Restore conflict; retain partial for review')
            partial.rename(target)
        print('VERIFIED', row['original_path'], 'present' if target.exists() else 'archived only')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['plan', 'archive', 'verify', 'restore'])
    args = parser.parse_args()
    if args.action == 'plan':
        rows = candidates()
        print(json.dumps({'files': rows, 'bytes': sum(local_path(p).stat().st_size for p in rows)}, indent=2))
    elif args.action == 'archive':
        archive()
    else:
        verify_or_restore(args.action == 'restore')
