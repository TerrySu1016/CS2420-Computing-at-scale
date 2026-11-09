"""Pinned SliceGPT baseline on the same C4 calibration / WikiText development split."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT/'validation/vendor/slicegpt/src'))
from validation.run_opt import CACHE, digest_tensor, evaluate, prepare_tokens
import pandas as pd
import torch
from transformers import AutoTokenizer, OPTForCausalLM
from slicegpt.adapters.opt_adapter import OPTModelAdapter
from slicegpt.config import config
from slicegpt.layernorm_fusion import fuse_modules, replace_layers
from slicegpt.rotate import rotate_and_slice
from slicegpt.slicing_scheduler import ConstSlicingScheduler


def shapes(model):
    # Includes shortcut parameters which are not nn.Linear modules.
    return {n: list(p.shape) for n, p in model.named_parameters() if p.ndim == 2}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--dimension',type=int,default=384)
    args=parser.parse_args()
    if not 1<=args.dimension<=768:raise ValueError('OPT-125M residual width must be between 1 and 768')
    torch.set_num_threads(4)
    torch.manual_seed(0)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    config.device = torch.device('cuda')
    tokenizer = AutoTokenizer.from_pretrained(CACHE/'opt-125m', use_fast=False, local_files_only=True)
    _, calibration, info = prepare_tokens(tokenizer, 0, 128, 2048)
    texts = pd.read_parquet(CACHE/'wikitext2/validation.parquet')['text'].tolist()
    tokens = tokenizer('\n\n'.join(texts), return_tensors='pt').input_ids
    record = {'method': 'slicegpt', 'phase': 'development screening', 'eval_split': 'WikiText-2 validation',
              'started_utc': datetime.now(timezone.utc).isoformat(), 'retained_embedding_dimension': args.dimension,
              'role': 'real-checkpoint FP16 function-preservation control' if args.dimension==768 else 'development baseline',
              'calibration': 'C4 first shard, seed 0, 128 x 2048, batch 1', 'orientation': 'random',
              'calibration_sha256': info['token_sha256'], 'evaluation_sha256': digest_tensor(tokens),
              'fine_tuning': False, 'slice_head': False,
              'revision': json.loads((ROOT/'validation/slice_revision.json').read_text())['revision'],
              'note': 'Same data/evaluation as G2, not the original SliceGPT calibration protocol. Actual shapes include shortcut matrices; slicing fraction is not a latency ratio.',
              'code_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    try:
        model = OPTForCausalLM.from_pretrained(CACHE/'opt-125m', torch_dtype=torch.float16,
                                             local_files_only=True, attn_implementation='eager').eval()
        model.config.use_cache = False
        model.config.torch_dtype = torch.float16
        adapter = OPTModelAdapter(model)
        record['dense_shapes'] = shapes(model)
        record['dense_parameters'] = sum(p.numel() for p in model.parameters())
        batches = [{'input_ids': x[None,:], 'attention_mask': torch.ones_like(x[None,:])} for x in calibration]
        torch.cuda.reset_peak_memory_stats(); torch.cuda.synchronize()
        start = time.perf_counter()
        replace_layers(adapter)
        fuse_modules(adapter)
        rotate_and_slice(adapter, batches, ConstSlicingScheduler(args.dimension), final_orientation='random')
        torch.cuda.synchronize()
        record['compression_seconds'] = time.perf_counter() - start
        record['sliced_shapes'] = shapes(model)
        record['sliced_parameters'] = sum(p.numel() for p in model.parameters())
        record['parameter_ratio'] = record['sliced_parameters']/record['dense_parameters']
        model.to('cuda')
        record.update(evaluate(model, tokens, 2048))
        record['peak_allocated_MiB'] = torch.cuda.max_memory_allocated()/2**20
        record['peak_reserved_MiB'] = torch.cuda.max_memory_reserved()/2**20
        record['status'] = 'completed'
        print('RESULT', {k:v for k,v in record.items() if k not in {'dense_shapes','sliced_shapes','window_nll'}}, flush=True)
    except Exception as e:
        record.update(status='failed',error=repr(e),traceback=traceback.format_exc())
        traceback.print_exc()
    finally:
        record['finished_utc'] = datetime.now(timezone.utc).isoformat()
        path = ROOT/'validation/results/opt125m_slice_dev.jsonl'
        path.parent.mkdir(exist_ok=True)
        with path.open('a',encoding='utf-8') as f: f.write(json.dumps(record)+'\n')
    if record['status'] != 'completed': raise RuntimeError('SliceGPT run failed; see ledger')


if __name__ == '__main__': main()
