"""Package exact collision sources and gate evidence; no credentials or weights."""
import argparse
import hashlib
import json
from pathlib import Path
import tarfile


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    files = set()
    for folder in ('ccpack', 'validation/cluster_scale', 'validation/vendor/sparsegpt'):
        files.update((root / folder).glob('*.py'))
    files.update(root / p for p in ('cluster/gcp/collision_scale.py', 'cluster/gcp/collision_startup.sh',
        'cluster/gcp/package_collision.py', 'requirements-validation.txt', 'validation/assets_manifest.json',
        'validation/cluster_scale/model_catalog.json', 'validation/cluster_scale/GCP_COLLISION_PROTOCOL.md',
        'validation/routing_graph/all_linear_completed.json', 'tests/test_collision_sequential.py'))
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    parent = json.loads((root / 'validation/routing_graph/all_linear_completed.json').read_text())
    assert parent['status'] == 'completed' and parent['decision']['other_model_all_linear_pilot_eligible']
    manifest = {'files': {p.relative_to(root).as_posix(): sha(p) for p in sorted(files)},
                'role': 'Exact working-tree snapshot, not a claim that changes were committed',
                'parent_gate': 'all_linear_completed.json: other_model_all_linear_pilot_eligible'}
    metadata = output / 'deployment_source.json'
    metadata.write_text(json.dumps(manifest, indent=2)+'\n', encoding='utf-8')
    path = output / 'source.tar.gz'
    with tarfile.open(path, 'w:gz') as archive:
        for file in sorted(files):
            archive.add(file, arcname=file.relative_to(root).as_posix(), recursive=False)
        archive.add(metadata, arcname='deployment_source.json', recursive=False)
    with tarfile.open(path) as archive:
        assert all(m.isfile() and not Path(m.name).is_absolute() and '..' not in Path(m.name).parts
                   for m in archive.getmembers())
    release = {'source_sha256': sha(path), 'source_files': len(files)+1,
               'source_manifest_sha256': sha(metadata), 'source_archive_bytes': path.stat().st_size}
    (output / 'release.json').write_text(json.dumps(release, indent=2)+'\n')
    print(json.dumps(release))


if __name__ == '__main__':
    main()
