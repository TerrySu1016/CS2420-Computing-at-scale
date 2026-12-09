"""Prepare pinned standard benchmark tokens without any model inference."""
import gzip, hashlib, json, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import pandas as pd
import torch
from transformers import AutoTokenizer
from validation.prepare_assets import download, C4_REV
from validation.prepare_directions_data import identifiers
from validation.prepare_phase3 import digest
from validation.provenance import snapshot
from validation.run_opt import CACHE, digest_tensor

destination = ROOT / 'validation/standard_benchmark_data.json'
assert not destination.exists()
directory = CACHE / 'standard_benchmarks'
assert directory.is_dir() and not list(directory.iterdir())
torch.set_num_threads(2)
sources = sorted((ROOT / 'validation').glob('*.json')) + sorted((CACHE / 'tokens').glob('*.json'))
known_docs, known_hashes = set(), set()
for source in sources:
    identifiers(json.loads(source.read_text(encoding='utf8')), known_docs, known_hashes)
shard_path = directory / 'c4-validation.00000-of-00008.json.gz'
asset = download(f'https://huggingface.co/datasets/allenai/c4/resolve/{C4_REV}/en/c4-validation.00000-of-00008.json.gz', shard_path)
texts = []
with gzip.open(shard_path, 'rt', encoding='utf8') as stream:
    for line in stream:
        texts.append(json.loads(line)['text'])
        if len(texts) == 1100:
            break
assert len(texts) == 1100
hashes = [hashlib.sha256(text.encode()).hexdigest() for text in texts]
tokenizer = AutoTokenizer.from_pretrained(CACHE / 'opt-125m', local_files_only=True, use_fast=False)
for name in ['vocab.json', 'merges.txt']:
    assert digest(CACHE / 'opt-125m' / name) == digest(CACHE / 'opt-350m' / name)
wiki = tokenizer('\n\n'.join(pd.read_parquet(CACHE / 'wikitext2/test.parquet')['text']), return_tensors='pt').input_ids
c4_full = tokenizer(' '.join(texts), return_tensors='pt').input_ids
assert c4_full.shape[1] >= 256 * 2048
c4 = c4_full[:, :256 * 2048].clone()
groups = {}
for name, tokens in [('wikitext2_test', wiki), ('c4_official_validation', c4)]:
    path = directory / (name + '.pt')
    torch.save(tokens, path)
    groups[name] = {'token_path': str(path.relative_to(ROOT)), 'token_sha256': digest_tensor(tokens),
                    'file_sha256': digest(path), 'shape': list(tokens.shape), 'window_length': 2048,
                    'full_windows': tokens.numel() // 2048, 'dropped_tail_tokens': tokens.numel() % 2048}
old_wiki = CACHE / 'tokens/wikitext2_test.pt'
if old_wiki.exists():
    assert digest_tensor(torch.load(old_wiki, weights_only=True)) == groups['wikitext2_test']['token_sha256']
record = {'status': 'prepared_not_evaluated', 'created_utc': datetime.now(timezone.utc).isoformat(),
          'models_run': 0, 'reserved_confirmation_tokens_read': False, 'groups': groups,
          'c4_revision': C4_REV, 'c4_asset': asset, 'c4_first_1100_text_sha256': hashes,
          'exact_text_overlap_with_known_project_samples': sorted(set(hashes) & known_hashes),
          'wikitext_test_parquet_sha256': digest(CACHE / 'wikitext2/test.parquet'),
          'tokenizer_sha256': {name: digest(CACHE / 'opt-125m' / name) for name in ['vocab.json', 'merges.txt']},
          'source_sha256': snapshot([Path(__file__), ROOT / 'validation/STANDARD_BENCHMARK_DATA_PROTOCOL.md',
              ROOT / 'validation/vendor/wanda/lib/data.py', ROOT / 'validation/vendor/sparsegpt/datautils.py']),
          'overlap_manifest_sources_sha256': {str(p.relative_to(ROOT)): digest(p) for p in sources}}
destination.write_text(json.dumps(record, indent=2) + '\n')
print('STANDARD BENCHMARK DATA SEALED', {k: v['shape'] for k, v in groups.items()},
      'exact overlaps', len(record['exact_text_overlap_with_known_project_samples']), flush=True)
