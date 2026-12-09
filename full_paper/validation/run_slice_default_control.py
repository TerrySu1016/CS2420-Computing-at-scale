"""FP16 SliceGPT with upstream-default calibration; no recovery comparison."""
import argparse, json, math, sys, time, traceback
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT/'validation/vendor/slicegpt/src'))
import pandas as pd
import numpy as np
import torch
from transformers import AutoTokenizer, OPTForCausalLM
from slicegpt.adapters.opt_adapter import OPTModelAdapter
from slicegpt.config import config
from slicegpt.layernorm_fusion import fuse_modules, replace_layers
from slicegpt.rotate import rotate_and_slice
from slicegpt.slicing_scheduler import ConstSlicingScheduler
from validation.run_opt import CACHE, evaluate, digest_tensor
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

parser = argparse.ArgumentParser(); parser.add_argument('--dimension', type=int, choices=[768,512], required=True)
args = parser.parse_args()
ledger = ROOT/'validation/results/slice_default_control.jsonl'
old = list(map(json.loads, ledger.read_text().splitlines())) if ledger.exists() else []
if any(r['dimension'] == args.dimension for r in old): raise RuntimeError('Preserve earlier attempt')
if args.dimension == 512:
    control = next(r for r in old if r['dimension'] == 768 and r['status'] == 'completed')
    assert control['function_preservation_pass']
torch.set_num_threads(4); torch.manual_seed(42); np.random.seed(42)
torch.backends.cuda.matmul.allow_tf32 = False
torch.backends.cudnn.allow_tf32 = False
manifest = json.loads((ROOT/'validation/slice_default_calibration.json').read_text())
assert digest(ROOT/manifest['token_path']) == manifest['file_sha256']
batches = torch.load(ROOT/manifest['token_path'], weights_only=True)
assert [digest_tensor(b['input_ids']) for b in batches] == manifest['batch_token_sha256']
sources = [Path(__file__), ROOT/'validation/SLICE_DEFAULT_CALIBRATION_PROTOCOL.md', ROOT/'validation/run_opt.py']
sources += list((ROOT/'validation/vendor/slicegpt/src').rglob('*.py'))
record = {'dimension': args.dimension, 'started_utc': datetime.now(timezone.utc).isoformat(),
          'source_sha256': snapshot(sources), 'calibration_manifest_sha256': digest(ROOT/'validation/slice_default_calibration.json'),
          'development_only': True, 'gradient_recovery': False, 'calibration': manifest,
          'precision': 'FP16', 'final_orientation': 'random', 'orientation_numpy_seed': 42, 'slice_head': False}
try:
    model = OPTForCausalLM.from_pretrained(CACHE/'opt-125m', local_files_only=True,
        torch_dtype=torch.float16, attn_implementation='eager').eval()
    model.config.use_cache = False; model.config.torch_dtype = torch.float16
    config.device = torch.device('cuda'); adapter = OPTModelAdapter(model)
    torch.cuda.reset_peak_memory_stats(); start = time.perf_counter()
    replace_layers(adapter); fuse_modules(adapter)
    rotate_and_slice(adapter, batches, ConstSlicingScheduler(args.dimension), final_orientation='random')
    torch.cuda.synchronize(); record['compression_seconds'] = time.perf_counter()-start
    model.cuda()
    tokenizer = AutoTokenizer.from_pretrained(CACHE/'opt-125m', local_files_only=True, use_fast=False)
    wt = tokenizer('\n\n'.join(pd.read_parquet(CACHE/'wikitext2/validation.parquet')['text']), return_tensors='pt').input_ids
    hold = json.loads((ROOT/'validation/phase3_holdout.json').read_text())
    c4 = torch.load(ROOT/hold['token_path'], weights_only=True)
    record['validation_sha256'] = digest_tensor(wt); record['development_c4_sha256'] = digest_tensor(c4)
    record['after'] = {'validation': evaluate(model, wt, 2048), 'c4_development': evaluate(model, c4.reshape(1,-1), 2048)}
    shapes = {n: list(p.shape) for n,p in model.named_parameters() if p.ndim == 2}
    block = {n:s for n,s in shapes.items() if '.layers.' in n}
    decoder_tiles = sum(math.ceil(m/128)*math.ceil(n/128) for m,n in block.values())
    head_tiles = math.ceil(model.lm_head.weight.shape[0]/128)*math.ceil(model.lm_head.weight.shape[1]/128)
    other = {n:s for n,s in shapes.items() if '.layers.' not in n and 'embed' not in n and n!='lm_head.weight'}
    other_tiles = sum(math.ceil(m/128)*math.ceil(n/128) for m,n in other.values())
    record['hardware'] = {'shapes': shapes, 'decoder_tiles_including_shortcuts': decoder_tiles,
                          'head_tiles': head_tiles, 'other_linear_shapes': other, 'other_tiles': other_tiles,
                          'total_static_linear_tiles': decoder_tiles+head_tiles+other_tiles}
    ratios = [record['after'][k]['ppl']/d for k,d in [('validation',28.8028297551), ('c4_development',23.2695885065)]]
    record['dense_ppl_ratios'] = ratios
    if args.dimension == 768: record['function_preservation_pass'] = all(abs(r-1) <= .01 for r in ratios)
    path = CACHE/'diverse_recovery'/f'slice_initial_{args.dimension}.pt'
    if path.exists(): raise RuntimeError('Preserve sliced checkpoint')
    torch.save({'state_dict': {n:t.cpu() for n,t in model.state_dict().items()}, 'dimension': args.dimension,
                'calibration_manifest_sha256': record['calibration_manifest_sha256']}, path)
    record.update(endpoint_path=str(path.relative_to(ROOT)), endpoint_sha256=digest(path),
                  peak_allocated_MiB=torch.cuda.max_memory_allocated()/2**20, status='completed')
    print('SLICE DEFAULT RESULT', args.dimension, {k:v['ppl'] for k,v in record['after'].items()}, record['hardware']['total_static_linear_tiles'], flush=True)
except Exception as exc:
    record.update(status='failed', error=repr(exc), traceback=traceback.format_exc()); traceback.print_exc()
finally:
    record['finished_utc'] = datetime.now(timezone.utc).isoformat()
    with ledger.open('a', encoding='utf8') as f: f.write(json.dumps(record)+'\n')
if record['status'] != 'completed': raise RuntimeError('Slice default attempt failed')
