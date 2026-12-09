"""Prepare fixed, outcome-independent calibration and three-domain evaluation."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re
import sys
import requests
import torch
from transformers import AutoTokenizer

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from validation.cluster_scale.pilot import tokens_for_run, tensor_digest
from validation.cluster_scale.prepare import digest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=False)
    sources = sorted(p for p in (ROOT/'validation').rglob('*.json') if p.stat().st_size < 10_000_000)
    sources += list((ROOT/'.cache/cluster_scale/data').glob('*.jsonl'))
    exclusions = set()
    for path in sources:
        exclusions.update(re.findall(r'"([0-9a-f]{64})"', path.read_text(encoding='utf-8-sig')))
    manifest = {'seed': 59, 'samples': 128, 'length': 2048,
        'preparation_source_sha256': digest(__file__), 'files': {}, 'models': {},
        'exclusions': {p.relative_to(ROOT).as_posix(): digest(p) for p in sources},
        'roles': {'c4_development': '32 fresh official-validation documents, development only',
                  'c4_reserved': '32 further documents; tokenized but never evaluated by this campaign',
                  'wikitext_validation': '32 historically used windows, development only',
                  'ptb_validation': 'first 16 windows, processed lower-case PTB, secondary domain check'}}
    response = requests.get('https://api.github.com/repos/wojzaremba/lstm/commits/master', timeout=30)
    response.raise_for_status()
    revision = response.json()['sha']
    url = f'https://raw.githubusercontent.com/wojzaremba/lstm/{revision}/data/ptb.valid.txt'
    response = requests.get(url, timeout=30)
    response.raise_for_status()
    ptb = response.text
    manifest['ptb_asset'] = {'url': url, 'revision': revision,
        'sha256': hashlib.sha256(response.content).hexdigest(),
        'preprocessing': 'strip each line, join by newline; retain source <unk>; tokenizer defaults'}
    catalog = json.loads((ROOT/'validation/cluster_scale/model_catalog.json').read_text())
    tokenizers = {i: AutoTokenizer.from_pretrained(catalog[i]['model_id'], revision=catalog[i]['revision'],
        cache_dir=str(out.parent/'tokenizers'), use_fast=True) for i in (0, 1, 4, 5)}
    standard = json.loads((ROOT/'validation/standard_benchmark_data.json').read_text())
    asset = standard['c4_asset']
    source = ROOT/asset['path'].replace('\\', '/')
    if digest(source) != asset['sha256']:
        raise RuntimeError('C4 source changed')
    windows = {i: [] for i in tokenizers}
    documents = []
    with gzip.open(source, 'rt', encoding='utf-8') as stream:
        for row, line in enumerate(stream):
            if row < 10000:
                continue
            text = json.loads(line)['text']
            if not 12000 <= len(text) <= 200000:
                continue
            sha = hashlib.sha256(text.encode()).hexdigest()
            if sha in exclusions:
                continue
            ids = {i: t(text, return_tensors='pt').input_ids[0] for i, t in tokenizers.items()}
            if any(len(v) < 2048 for v in ids.values()):
                continue
            for i, value in ids.items():
                windows[i].append(value[:2048])
            documents.append({'source_row': row, 'text_sha256': sha, 'start': 0})
            exclusions.add(sha)
            if len(documents) == 64:
                break
    if len(documents) != 64:
        raise RuntimeError('Insufficient eligible fresh documents')
    manifest.update(c4_asset=asset, c4_documents=documents)
    for i, tokenizer in tokenizers.items():
        cal, historical, identity = tokens_for_run(tokenizer, ROOT/'.cache/cluster_scale/data', 59, 128, 2048)
        assert not {d['text_sha256'] for d in identity['calibration_documents']}.intersection(d['text_sha256'] for d in documents)
        ids = tokenizer('\n'.join(line.strip() for line in ptb.splitlines()), return_tensors='pt').input_ids[0]
        ptb_windows = ids[:len(ids)//2048*2048].reshape(-1, 2048)[:16]
        values = {'calibration': cal, 'wikitext_validation': historical['wikitext_validation'][:32],
                  'c4_development': torch.stack(windows[i][:32]), 'c4_reserved': torch.stack(windows[i][32:]),
                  'ptb_validation': ptb_windows}
        if len(values['wikitext_validation']) != 32 or len(ptb_windows) != 16:
            raise RuntimeError('Insufficient evaluation tokens')
        info = {'model': catalog[i], 'calibration_documents': identity['calibration_documents'],
                'tokens': {}, 'tokenizer_probe': tokenizer('Column combining for transformers.').input_ids}
        for name, value in values.items():
            path = out/f'model{i}-{name}.pt'
            torch.save(value, path)
            manifest['files'][path.name] = digest(path)
            info['tokens'][name] = {'sha256': tensor_digest(value), 'shape': list(value.shape)}
        manifest['models'][str(i)] = info
    (out/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({'manifest_sha256': digest(out/'manifest.json'), 'c4_source_rows':
                     [documents[0]['source_row'], documents[-1]['source_row']], 'models': list(tokenizers)}))


if __name__ == '__main__':
    main()
