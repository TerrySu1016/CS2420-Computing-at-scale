"""Download pinned public research assets; never runs downloaded code."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import time

import requests

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / '.cache' / 'proposalc'
VENDOR = ROOT / 'validation' / 'vendor'
REPOS = {
    'sparsegpt': ('IST-DASLab/sparsegpt', '147d2159dc4f3e9f73e47b32c04d7b3708f44436'),
    'wanda': ('locuslab/wanda', '8e8fc87b4a2f9955baa7e76e64d5fce7fa8724a6'),
    'ria': ('biomedical-cybernetics/Relative-importance-and-activation-pruning', '7bc55b06924659ea977f7804b773ce3ef0d55c2f'),
    'slicegpt': ('microsoft/TransformerCompression', '6b12cdee6ad51791d7c776b3a046bc408b9e77e9'),
}
MODEL_REV = '27dcfa74d334bc871f3234de431e71c6eeba5dd6'
WIKI_REV = 'b08601e04326c79dfdd32d625aee71d232d685c3'
C4_REV = '1588ec454efa1a09f29cd18ddd04fe05fc8653a2'


def download(url, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        start = time.perf_counter()
        print('Downloading', path.name, flush=True)
        temporary = path.with_name(path.name + '.part')
        with requests.get(url, stream=True, timeout=(30, 90)) as r:
            r.raise_for_status()
            with temporary.open('wb') as f:
                for chunk in r.iter_content(4 * 1024 * 1024):
                    if chunk: f.write(chunk)
        temporary.replace(path)
        print('Saved', path.name, path.stat().st_size, 'bytes',
              round(time.perf_counter() - start, 1), 'seconds', flush=True)
    h = hashlib.sha256()
    with path.open('rb') as f:
        while chunk := f.read(4 * 1024 * 1024): h.update(chunk)
    return {'url': url, 'path': str(path.relative_to(ROOT)),
            'bytes': path.stat().st_size, 'sha256': h.hexdigest()}


def sources():
    records = []
    for name, (repo, sha) in REPOS.items():
        r = requests.get(f'https://api.github.com/repos/{repo}/git/trees/{sha}',
                         params={'recursive': 1}, timeout=30)
        r.raise_for_status()
        for entry in r.json()['tree']:
            p = entry['path']
            keep = p.lower().startswith(('license', 'readme'))
            keep |= name == 'sparsegpt' and p in {'opt.py', 'sparsegpt.py', 'quant.py', 'modelutils.py', 'datautils.py'}
            keep |= name in {'wanda', 'ria'} and (p.startswith('lib/') and p.endswith('.py') or p in {'main_opt.py', 'main.py'})
            keep |= name == 'slicegpt' and ((p.startswith('src/slicegpt/') and p.endswith('.py')) or p in {'pyproject.toml','experiments/run_slicegpt.py'})
            if keep and entry['type'] == 'blob':
                record = download(f'https://raw.githubusercontent.com/{repo}/{sha}/{p}', VENDOR / name / p)
                record.update(repository=repo, revision=sha)
                records.append(record)
    return records


def data_and_model():
    items = []
    for p in ['config.json', 'generation_config.json', 'merges.txt', 'vocab.json',
              'tokenizer_config.json', 'special_tokens_map.json', 'pytorch_model.bin', 'LICENSE.md']:
        items.append((f'https://huggingface.co/facebook/opt-125m/resolve/{MODEL_REV}/{p}', CACHE / 'opt-125m' / p))
    for split in ['train', 'validation', 'test']:
        p = f'wikitext-2-raw-v1/{split}-00000-of-00001.parquet'
        items.append((f'https://huggingface.co/datasets/Salesforce/wikitext/resolve/{WIKI_REV}/{p}', CACHE / 'wikitext2' / f'{split}.parquet'))
    p = 'en/c4-train.00000-of-01024.json.gz'
    items.append((f'https://huggingface.co/datasets/allenai/c4/resolve/{C4_REV}/{p}', CACHE / 'c4' / 'train.00000.json.gz'))
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(lambda item: download(*item), items))


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        a, b = pool.submit(sources), pool.submit(data_and_model)
        records = a.result() + b.result()
    out = ROOT / 'validation' / 'assets_manifest.json'
    out.write_text(json.dumps({'model_revision': MODEL_REV, 'wikitext_revision': WIKI_REV,
                               'c4_revision': C4_REV, 'files': records}, indent=2), encoding='utf-8')
    print('Asset manifest written:', out, flush=True)


if __name__ == '__main__':
    main()
