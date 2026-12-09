"""Freeze the exact source and prepared tokens before cloud execution."""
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
    out = Path(args.output)
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    paths = set()
    for folder in ('ccpack', 'validation/cluster_scale'):
        paths.update((root/folder).glob('*.py'))
    paths.update(root/p for p in ('cluster/gcp/prepare_sequential.py', 'cluster/gcp/sequential_scale.py',
        'cluster/gcp/sequential_startup.sh', 'cluster/gcp/package_sequential.py', 'tests/test_sequential_pairs.py',
        'requirements-validation.txt', 'validation/assets_manifest.json',
        'validation/cluster_scale/model_catalog.json', 'validation/cluster_scale/GCP_SEQUENTIAL_PROTOCOL.md'))
    manifest = {'files': {p.relative_to(root).as_posix(): sha(p) for p in sorted(paths)},
        'role': 'Exact uncommitted working-tree snapshot; no publication/novelty claim'}
    dest = out/'deployment_source.json'
    dest.write_text(json.dumps(manifest, indent=2)+'\n', encoding='utf-8')
    with tarfile.open(out/'source.tar.gz', 'x:gz') as archive:
        for p in sorted(paths):
            archive.add(p, arcname=p.relative_to(root).as_posix(), recursive=False)
        archive.add(dest, arcname='deployment_source.json', recursive=False)
    with tarfile.open(out/'data.tar.gz', 'x:gz') as archive:
        for p in sorted((out/'data').iterdir()):
            archive.add(p, arcname=p.name, recursive=False)
    release = {name: {'sha256': sha(out/name), 'bytes': (out/name).stat().st_size}
               for name in ('source.tar.gz', 'data.tar.gz', 'deployment_source.json')}
    release['data_manifest_sha256'] = sha(out/'data/manifest.json')
    (out/'release.json').write_text(json.dumps(release, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(release))


if __name__ == '__main__':
    main()
