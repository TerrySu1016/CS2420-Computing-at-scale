"""Local OPT-125M reproduction using pinned official pruning implementations.

Only asset loading, logging and full-model evaluation are provided here. Official
pruning functions are not edited; their remote loader is replaced with the same
pinned C4 first-shard samples. No experiment tracker or external write is used.
"""
import argparse
from datetime import datetime, timezone
import gc
import gzip
import hashlib
import importlib.metadata
import json
import math
from pathlib import Path
import random
import sys
import time
import traceback
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'validation' / 'vendor'))
sys.path.insert(0, str(ROOT / 'validation' / 'vendor' / 'sparsegpt'))
CACHE = ROOT / '.cache' / 'proposalc'

import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
from transformers import AutoTokenizer, OPTForCausalLM


def digest_tensor(tensor):
    return hashlib.sha256(tensor.cpu().numpy().tobytes()).hexdigest()


def prepare_tokens(tokenizer, seed, nsamples, seqlen):
    token_dir = CACHE / 'tokens'
    token_dir.mkdir(parents=True, exist_ok=True)
    test_path = token_dir / 'wikitext2_test.pt'
    if test_path.exists():
        test = torch.load(test_path, weights_only=True)
    else:
        texts = pd.read_parquet(CACHE / 'wikitext2' / 'test.parquet')['text'].tolist()
        test = tokenizer('\n\n'.join(texts), return_tensors='pt').input_ids
        torch.save(test, test_path)
    sample_path = token_dir / f'c4_seed{seed}_n{nsamples}_t{seqlen}.pt'
    info_path = sample_path.with_suffix('.json')
    if sample_path.exists() and info_path.exists():
        calibration = torch.load(sample_path, weights_only=True)
        sample_info = json.loads(info_path.read_text(encoding='utf-8'))
    else:
        print('Reading pinned C4 first shard...', flush=True)
        with gzip.open(CACHE / 'c4' / 'train.00000.json.gz', 'rt', encoding='utf-8') as f:
            texts = [json.loads(line)['text'] for line in f]
        print('C4 documents:', len(texts), flush=True)
        rng = random.Random(seed)
        samples, records = [], []
        for j in range(nsamples):
            while True:
                doc = rng.randint(0, len(texts) - 1)
                ids = tokenizer(texts[doc], return_tensors='pt').input_ids
                if ids.shape[1] > seqlen: break
            offset = rng.randint(0, ids.shape[1] - seqlen - 1)
            samples.append(ids[:, offset:offset + seqlen])
            records.append({'document_index': doc, 'token_offset': offset,
                            'text_sha256': hashlib.sha256(texts[doc].encode()).hexdigest()})
            if (j + 1) % 32 == 0: print('Calibration samples', j + 1, flush=True)
        calibration = torch.cat(samples, dim=0)
        sample_info = {'seed': seed, 'nsamples': nsamples, 'seqlen': seqlen,
                       'sampling': 'python Random, uniform row then uniform token offset; length > seqlen',
                       'documents_in_shard': len(texts), 'samples': records,
                       'token_sha256': digest_tensor(calibration)}
        torch.save(calibration, sample_path)
        info_path.write_text(json.dumps(sample_info, indent=2), encoding='utf-8')
        del texts
        gc.collect()
    assert digest_tensor(calibration) == sample_info['token_sha256']
    return test, calibration, sample_info


@torch.no_grad()
def evaluate(model, tokens, seqlen, max_windows=0):
    """Equal full windows, including official FP16-CE and precise NLL reports."""
    n = tokens.numel() // seqlen
    if max_windows: n = min(n, max_windows)
    if n == 0: raise ValueError('No full evaluation windows')
    losses, reference_losses = [], []
    torch.cuda.synchronize()
    started = time.perf_counter()
    for i in range(n):
        batch = tokens[:, i * seqlen:(i + 1) * seqlen].to('cuda')
        logits = model(batch, use_cache=False).logits[:, :-1].contiguous()
        targets = batch[:, 1:].reshape(-1)
        legacy = F.cross_entropy(logits.view(-1, logits.shape[-1]), targets).float().item()
        loss = F.cross_entropy(logits.float().view(-1, logits.shape[-1]), targets, reduction='sum').item()
        losses.append(loss / targets.numel())
        reference_losses.append(legacy)
        del logits, batch
        if (i + 1) % 25 == 0 or i + 1 == n:
            print(f'Eval {i + 1}/{n}, PPL={math.exp(np.mean(losses)):.6f}', flush=True)
    torch.cuda.synchronize()
    return {'ppl': math.exp(float(np.mean(losses))),
            'official_fp16_ce_ppl': math.exp(float(np.mean(reference_losses))),
            'nll_nats': float(np.mean(losses)), 'windows': n,
            'scored_tokens': n * (seqlen - 1), 'dropped_tail_tokens': tokens.numel() - n * seqlen,
            'window_nll': losses, 'evaluation_seconds': time.perf_counter() - started}


def official_prune(model, tokenizer, calibration, method, args):
    loader = []
    for ids in calibration:
        inp = ids.unsqueeze(0)
        target = inp.clone(); target[:, :-1] = -100
        loader.append((inp, target))
    if method == 'sparsegpt-original':
        import opt as official
        official.args = SimpleNamespace(nsamples=args.nsamples, sparsity=args.sparsity,
                                        minlayer=-1, maxlayer=1000, prune_only='', invert=False,
                                        wbits=16, prunen=0, prunem=0, percdamp=.01, blocksize=128)
        official.opt_sequential(model, loader, torch.device('cuda'))
    else:
        from wanda.lib import prune_opt as official
        official.get_loaders = lambda *a, **kw: (loader, None)
        options = SimpleNamespace(nsamples=args.nsamples, seed=args.seed,
                                  sparsity_ratio=args.sparsity, use_variant=False)
        model.hf_device_map = {}
        function = {'wanda': official.prune_wanda, 'magnitude': official.prune_magnitude,
                    'sparsegpt-wanda': official.prune_sparsegpt}[method]
        function(options, model, tokenizer, torch.device('cuda'))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--methods', nargs='+', default=['dense', 'magnitude', 'wanda', 'sparsegpt-original'])
    parser.add_argument('--seed', type=int, default=0)
    parser.add_argument('--nsamples', type=int, default=128)
    parser.add_argument('--seqlen', type=int, default=2048)
    parser.add_argument('--sparsity', type=float, default=.5)
    parser.add_argument('--max-windows', type=int, default=0)
    parser.add_argument('--eval-split', choices=['test', 'validation'], default='test')
    parser.add_argument('--output', default='validation/results/opt125m_g1.jsonl')
    args = parser.parse_args()
    if not torch.cuda.is_available(): raise RuntimeError('CUDA unavailable; do not silently replace a GPU run')
    if args.nsamples != 128 and 'wanda' in args.methods:
        raise ValueError('Pinned official Wanda OPT implementation assumes 128 calibration samples')
    torch.set_num_threads(4)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    torch.manual_seed(args.seed); np.random.seed(args.seed); random.seed(args.seed)
    print('Device:', torch.cuda.get_device_name(0), 'torch:', torch.__version__, flush=True)
    tokenizer = AutoTokenizer.from_pretrained(CACHE / 'opt-125m', use_fast=False, local_files_only=True)
    test, calibration, sample_info = prepare_tokens(tokenizer, args.seed, args.nsamples, args.seqlen)
    if args.eval_split == 'validation':
        texts = pd.read_parquet(CACHE / 'wikitext2' / 'validation.parquet')['text'].tolist()
        test = tokenizer('\n\n'.join(texts), return_tensors='pt').input_ids
    assets = json.loads((ROOT / 'validation' / 'assets_manifest.json').read_text(encoding='utf-8'))
    output = ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    for method in args.methods:
        record = {'started_utc': datetime.now(timezone.utc).isoformat(), 'method': method,
                  'config': vars(args), 'model': 'facebook/opt-125m',
                  'model_revision': assets['model_revision'], 'c4_revision': assets['c4_revision'],
                  'wikitext_revision': assets['wikitext_revision'],
                  'calibration_sha256': sample_info['token_sha256'], 'evaluation_sha256': digest_tensor(test),
                  'eval_split': 'WikiText-2 ' + args.eval_split,
                  'phase': 'G1 reproduction' if args.eval_split == 'test' else 'development comparison',
                  'device': torch.cuda.get_device_name(0), 'precision': 'float16, FP32 covariance, TF32 disabled',
                  'versions': {p: importlib.metadata.version(p) for p in
                               ['torch', 'transformers', 'numpy', 'scipy', 'datasets', 'accelerate']},
                  'scope': 'all 72 block nn.Linear weights; embedding/head/bias/norm untouched',
                  'code_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
        model = None
        matrices = None
        try:
            print('Starting method', method, flush=True)
            torch.cuda.empty_cache(); torch.cuda.reset_peak_memory_stats()
            model = OPTForCausalLM.from_pretrained(CACHE / 'opt-125m', torch_dtype=torch.float16,
                                                 local_files_only=True, attn_implementation='eager')
            model.eval().to('cuda'); model.seqlen = args.seqlen
            model.config.use_cache = False
            torch.cuda.synchronize(); start = time.perf_counter()
            if method != 'dense':
                with torch.no_grad(): official_prune(model, tokenizer, calibration, method, args)
            torch.cuda.synchronize()
            record['compression_seconds'] = time.perf_counter() - start
            model.to('cuda')
            matrices = [m.weight for block in model.model.decoder.layers
                        for m in block.modules() if isinstance(m, torch.nn.Linear)]
            record['pruned_matrix_count'] = len(matrices)
            record['block_weight_sparsity'] = sum((w == 0).sum().item() for w in matrices) / sum(w.numel() for w in matrices)
            record.update(evaluate(model, test, args.seqlen, args.max_windows))
            record['peak_allocated_MiB'] = torch.cuda.max_memory_allocated() / 2**20
            record['peak_reserved_MiB'] = torch.cuda.max_memory_reserved() / 2**20
            record['status'] = 'completed'
            print('RESULT', json.dumps({k: v for k, v in record.items() if k not in {'window_nll','versions'}}), flush=True)
        except Exception as e:
            record.update(status='failed', error=repr(e), traceback=traceback.format_exc())
            traceback.print_exc()
        finally:
            record['finished_utc'] = datetime.now(timezone.utc).isoformat()
            with output.open('a', encoding='utf-8') as f: f.write(json.dumps(record) + '\n')
            del model, matrices
            gc.collect(); torch.cuda.empty_cache()
        if record['status'] != 'completed': raise RuntimeError(f'{method} failed; see append-only ledger')


if __name__ == '__main__':
    main()
