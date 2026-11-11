"""Materialize upstream-default training-only calibration batches."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT/'validation/vendor/slicegpt/src'))
import pandas as pd
import torch
from datasets import Dataset
from transformers import AutoTokenizer
from slicegpt.data_utils import prepare_dataloader
from validation.run_opt import CACHE, digest_tensor
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

destination = ROOT/'validation/slice_default_calibration.json'
if destination.exists(): raise RuntimeError('Preserve calibration manifest')
torch.set_num_threads(2)
dataset = Dataset.from_dict({'text': pd.read_parquet(CACHE/'wikitext2/train.parquet')['text'].tolist()})
tokenizer = AutoTokenizer.from_pretrained(CACHE/'opt-125m', local_files_only=True, use_fast=False)
loader = prepare_dataloader(dataset, tokenizer, max_seqlen=2048, batch_size=16,
                            nsamples=128, varied_seqlen=False, seed=42)
batches = [{k: v.clone() for k, v in batch.items() if k != 'labels'} for batch in loader]
assert len(batches) == 8 and all(b['input_ids'].shape == (16, 2048) for b in batches)
path = CACHE/'diverse_recovery/slice_calibration.pt'
if path.exists(): raise RuntimeError('Preserve calibration tokens')
torch.save(batches, path)
record = {'token_path': str(path.relative_to(ROOT)), 'file_sha256': digest(path),
          'batch_token_sha256': [digest_tensor(b['input_ids']) for b in batches],
          'seed': 42, 'sequences': 128, 'batch_size': 16, 'length': 2048,
          'dataset': 'WikiText-2 train', 'dataset_file_sha256': digest(CACHE/'wikitext2/train.parquet'),
          'revision': json.loads((ROOT/'validation/slice_revision.json').read_text())['revision'],
          'source_sha256': snapshot([Path(__file__), ROOT/'validation/vendor/slicegpt/src/slicegpt/data_utils.py',
                                     ROOT/'validation/SLICE_DEFAULT_CALIBRATION_PROTOCOL.md'])}
destination.write_text(json.dumps(record, indent=2)+'\n', encoding='utf8')
print('SLICE DEFAULT DATA', digest(destination), flush=True)
