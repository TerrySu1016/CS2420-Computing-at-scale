"""Prepare pinned public assets and disjoint development document pools."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(2**20), b''):
            h.update(block)
    return h.hexdigest()


def prepare_data(destination, source_dir=None):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    manifest_path = destination / 'manifest.json'
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        for name, sha in manifest['files'].items():
            if digest(destination / name) != sha:
                raise RuntimeError(f'Existing asset changed: {name}')
        return manifest
    old = json.loads((ROOT / 'validation/assets_manifest.json').read_text())
    chosen = [r for r in old['files'] if r['path'].replace('\\', '/').endswith(
        ('c4/train.00000.json.gz', 'wikitext2/validation.parquet'))]
    assets = {}
    for record in chosen:
        suffix = record['path'].replace('\\', '/').split('proposalc/', 1)[1]
        path = Path(source_dir) / suffix if source_dir else destination / Path(suffix).name
        if not path.exists():
            if source_dir:
                raise FileNotFoundError(path)
            temporary = path.with_suffix(path.suffix + '.download')
            urllib.request.urlretrieve(record['url'], temporary)
            if digest(temporary) != record['sha256']:
                raise RuntimeError(f'Download hash mismatch: {record["url"]}')
            temporary.replace(path)
        if digest(path) != record['sha256']:
            raise RuntimeError(f'Pinned source hash mismatch: {path}')
        assets[Path(suffix).name] = path
    # Fixed, disjoint text-hash partitions; this is a prefix development sample.
    # Do not relabel this sample as official C4 validation or confirmation data.
    pools = {'calibration_pool.jsonl': [], 'c4_development.jsonl': []}
    targets = {'calibration_pool.jsonl': 512, 'c4_development.jsonl': 64}
    seen = set()
    with gzip.open(assets['train.00000.json.gz'], 'rt', encoding='utf-8') as stream:
        for index, line in enumerate(stream):
            text = json.loads(line)['text']
            if not 12000 <= len(text) <= 200000:
                continue
            sha = hashlib.sha256(text.encode('utf-8')).hexdigest()
            if sha in seen:
                continue
            seen.add(sha)
            key = 'c4_development.jsonl' if int(sha[:8], 16) % 8 == 0 else 'calibration_pool.jsonl'
            if len(pools[key]) < targets[key]:
                pools[key].append({'source_row': index, 'text_sha256': sha, 'text': text})
            if all(len(pools[k]) == targets[k] for k in pools):
                break
    if any(len(pools[k]) != targets[k] for k in pools):
        raise RuntimeError('Insufficient eligible documents in the pinned shard')
    for name, rows in pools.items():
        with (destination / name).open('w', encoding='utf-8', newline='\n') as stream:
            for row in rows:
                stream.write(json.dumps(row, ensure_ascii=False) + '\n')
    validation = destination / 'validation.parquet'
    if assets['validation.parquet'].resolve() != validation.resolve():
        import shutil
        shutil.copyfile(assets['validation.parquet'], validation)
    names = [*pools, 'validation.parquet']
    manifest = {'stage': 'development; not independent confirmation',
        'source_assets': chosen, 'pool_sizes': targets,
        'sampling': 'first qualifying unique documents; 12000..200000 characters; SHA256 modulo 8 separates pools',
        'files': {name: digest(destination / name) for name in names},
        'prepare_source_sha256': digest(__file__)}
    manifest_path.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    return manifest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--data-dir', required=True)
    parser.add_argument('--source-dir')
    parser.add_argument('--model-index', type=int, default=0)
    parser.add_argument('--skip-model', action='store_true')
    args = parser.parse_args()
    manifest = prepare_data(args.data_dir, args.source_dir)
    print(json.dumps({'data_manifest_sha256': digest(Path(args.data_dir) / 'manifest.json'),
                      'pool_sizes': manifest['pool_sizes']}))
    if not args.skip_model:
        from huggingface_hub import HfApi, snapshot_download
        catalog = json.loads((HERE / 'model_catalog.json').read_text())
        model = catalog[args.model_index]
        files = HfApi().list_repo_files(model['model_id'], revision=model['revision'])
        weight_pattern = '*.safetensors' if any(f.endswith('.safetensors') for f in files) else 'pytorch_model*.bin'
        location = snapshot_download(model['model_id'], revision=model['revision'],
            allow_patterns=['*.json', 'merges.txt', '*.model', weight_pattern, 'README.md', 'LICENSE*'])
        print(json.dumps({'model': model, 'snapshot': location}))


if __name__ == '__main__':
    main()
