"""Package a bounded, credential-free experiment release before GPU billing."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tarfile


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    parser.add_argument('--git', default='git')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    files = set()
    for directory, patterns in (
        ('ccpack', ('*.py',)),
        ('validation/cluster_scale', ('*.py', '*.json', '*.md')),
        ('cluster/gcp', ('*.py', '*.sh', '*.md')),
    ):
        for pattern in patterns:
            files.update((root / directory).glob(pattern))
    files.update(root / name for name in (
        'requirements-validation.txt', 'validation/assets_manifest.json',
        'tests/test_nm_assignment.py', 'tests/test_cluster_scale.py', 'tests/test_dual_ls.py',
        'tests/test_gcp_control_scale.py', 'tests/test_bf16_evidence.py'))
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    manifest = {'base_commit': subprocess.check_output([args.git, 'rev-parse', 'HEAD'], cwd=root, text=True).strip(),
        'note': 'Immutable working-tree snapshot; uncommitted changes are identified by file hashes.',
        'files': {p.relative_to(root).as_posix(): sha(p) for p in sorted(files)}}
    metadata = output / 'deployment_source.json'
    metadata.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    archive_path = output / 'source.tar.gz'
    with tarfile.open(archive_path, 'w:gz') as archive:
        for path in sorted(files):
            archive.add(path, arcname=path.relative_to(root).as_posix(), recursive=False)
        archive.add(metadata, arcname='deployment_source.json', recursive=False)
    data_path = output / 'data.tar.gz'
    data_dir = root / '.cache/cluster_scale/data'
    data_manifest = json.loads((data_dir / 'manifest.json').read_text())
    with tarfile.open(data_path, 'w:gz') as archive:
        for name in ['manifest.json', *data_manifest['files']]:
            path = data_dir / name
            if name != 'manifest.json' and sha(path) != data_manifest['files'][name]:
                raise RuntimeError('Changed prepared data')
            archive.add(path, arcname=name, recursive=False)
    for path in (archive_path, data_path):
        with tarfile.open(path) as archive:
            assert all(not Path(m.name).is_absolute() and '..' not in Path(m.name).parts
                       and m.isfile() for m in archive.getmembers())
    identity = {'source_sha256': sha(archive_path), 'data_sha256': sha(data_path),
                'source_files': len(files)+1, 'base_commit': manifest['base_commit']}
    (output / 'release.json').write_text(json.dumps(identity, indent=2) + '\n')
    print(json.dumps(identity))


if __name__ == '__main__':
    main()
