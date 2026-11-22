"""Portable paired dense/compressed OPT and Qwen2 pilot, not a fast CC kernel.

Dense calibration activations are propagated block by block on CPU buffers.
Only one covariance is resident. All methods see dense, not method-adapted,
calibration statistics. Whole-model evaluation uses reference dense GEMMs.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import random
import signal
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import torch
import torch.nn.functional as F
from validation.cluster_scale.methods import METHODS, compress, decoder_parts
from validation.cluster_scale.prepare import digest


def tensor_digest(value):
    value = value.detach().cpu().contiguous()
    # NumPy in the pinned environment has no BF16 dtype. Hash its raw storage;
    # the record separately identifies dtype/shape. Other dtype hashes stay exact.
    if value.dtype == torch.bfloat16:
        value = value.view(torch.uint16)
    return hashlib.sha256(value.numpy().tobytes()).hexdigest()


def tokens_for_run(tokenizer, data_dir, seed, samples, length):
    import pandas as pd
    data_dir = Path(data_dir)
    manifest = json.loads((data_dir / 'manifest.json').read_text())
    for name, sha in manifest['files'].items():
        if digest(data_dir / name) != sha:
            raise RuntimeError(f'Data changed: {name}')
    rows = [json.loads(line) for line in (data_dir / 'calibration_pool.jsonl').read_text(encoding='utf-8').splitlines()]
    rng = random.Random(seed)
    rng.shuffle(rows)
    calibration, identities = [], []
    for row in rows:
        ids = tokenizer(row['text'], return_tensors='pt').input_ids[0]
        if len(ids) < length:
            continue
        start = rng.randrange(len(ids) - length + 1)
        calibration.append(ids[start:start+length])
        identities.append({'text_sha256': row['text_sha256'], 'start': start})
        if len(calibration) == samples:
            break
    if len(calibration) != samples:
        raise RuntimeError('Not enough calibration documents')
    held, held_identities = [], []
    for line in (data_dir / 'c4_development.jsonl').read_text(encoding='utf-8').splitlines():
        row = json.loads(line)
        ids = tokenizer(row['text'], return_tensors='pt').input_ids[0]
        if len(ids) < length:
            raise RuntimeError('Development document too short; do not silently change the sample')
        held.append(ids[:length])
        held_identities.append(row['text_sha256'])
    assert not set(r['text_sha256'] for r in identities).intersection(held_identities)
    text = '\n\n'.join(pd.read_parquet(data_dir / 'validation.parquet')['text'].tolist())
    wt = tokenizer(text, return_tensors='pt').input_ids[0]
    windows = wt[:len(wt)//length*length].reshape(-1, length)
    calibration = torch.stack(calibration)
    evaluations = {'wikitext_validation': windows, 'c4_development': torch.stack(held)}
    return calibration, evaluations, {'calibration_documents': identities,
        'c4_development_documents': held_identities,
        'calibration_token_sha256': tensor_digest(calibration),
        'evaluation_token_sha256': {k: tensor_digest(v) for k, v in evaluations.items()},
        'wikitext_dropped_tail_tokens': len(wt) % length,
        'data_manifest_sha256': digest(data_dir / 'manifest.json')}


@torch.no_grad()
def evaluate(model, windows, limit=0):
    losses = []
    device = next(model.parameters()).device
    for ids in windows[:limit or len(windows)]:
        ids = ids[None].to(device)
        logits = model(ids, use_cache=False).logits[:, :-1].float()
        loss = F.cross_entropy(logits.reshape(-1, logits.shape[-1]), ids[:, 1:].reshape(-1))
        if not torch.isfinite(loss):
            raise FloatingPointError('Non-finite evaluation loss')
        losses.append(float(loss))
    if not losses:
        raise ValueError('No evaluation windows')
    mean = sum(losses) / len(losses)
    return {'ppl': math.exp(mean), 'nll_nats': mean, 'window_nll': losses,
            'windows': len(losses), 'scored_tokens': len(losses) * (windows.shape[1]-1)}


class Captured(Exception):
    pass


@torch.no_grad()
def calibrated_layers(model, tokens):
    """Yield a dense-input covariance; caller may then modify that projection."""
    layers, projection = decoder_parts(model)
    device = next(model.parameters()).device
    hidden, kwargs = [], {}
    def capture(module, args, named):
        hidden.append(args[0].detach().cpu())
        if not kwargs:
            kwargs.update(named)
        raise Captured()
    hook = layers[0].register_forward_pre_hook(capture, with_kwargs=True)
    try:
        for ids in tokens:
            try:
                model(ids[None].to(device), use_cache=False)
            except Captured:
                pass
    finally:
        hook.remove()
    if len(hidden) != len(tokens):
        raise RuntimeError('Failed to capture every calibration sequence')
    for index, block in enumerate(layers):
        target = projection(block)
        h = torch.zeros((target.in_features, target.in_features), device=device, dtype=torch.float32)
        count = 0
        def collect(module, args):
            nonlocal count
            x = args[0].reshape(-1, target.in_features).float()
            h.addmm_(x.T, x)
            count += len(x)
        hook = target.register_forward_pre_hook(collect)
        outputs = []
        try:
            for value in hidden:
                outputs.append(block(value.to(device), **kwargs)[0].detach().cpu())
        finally:
            hook.remove()
        # Finish the dense propagation before exposing the mutable weight.
        hidden = outputs
        h.div_(count)
        yield index, target, h, count


def source_hashes():
    paths = [*sorted((ROOT / 'ccpack').glob('*.py')),
             *sorted(Path(__file__).parent.glob('*.py')),
             Path(__file__).parent / 'model_catalog.json', ROOT / 'requirements-validation.txt']
    return {p.relative_to(ROOT).as_posix(): digest(p) for p in paths}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--model-index', type=int, required=True)
    parser.add_argument('--method', choices=METHODS, required=True)
    parser.add_argument('--width', type=int, choices=[4, 8], default=4)
    parser.add_argument('--seed', type=int, default=11)
    parser.add_argument('--data-dir', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--samples', type=int, default=128)
    parser.add_argument('--length', type=int, default=2048)
    parser.add_argument('--max-windows', type=int, default=0)
    parser.add_argument('--smoke', action='store_true')
    parser.add_argument('--save-endpoint', action='store_true')
    parser.add_argument('--local-model', help='Local cached weights, allowed only in smoke mode')
    args = parser.parse_args()
    if args.samples <= 0 or args.length < 2 or args.max_windows < 0:
        parser.error('Invalid sample/window counts')
    if args.local_model and not args.smoke:
        parser.error('Local model override is restricted to smoke mode')
    if not args.smoke and (args.samples != 128 or args.length != 2048 or args.max_windows != 0):
        parser.error('Development protocol is 128 x 2048 calibration and full evaluation')
    destination = Path(args.output)
    destination.mkdir(parents=True, exist_ok=False)
    from transformers import AutoModelForCausalLM, AutoTokenizer
    catalog = json.loads((Path(__file__).parent / 'model_catalog.json').read_text())
    selected = catalog[args.model_index]
    sources = source_hashes()
    started = time.perf_counter()
    record = {'status': 'running', 'started_utc': datetime.now(timezone.utc).isoformat(),
        'stage': 'runtime smoke only' if args.smoke else 'development scale pilot',
        'config': vars(args), 'model': selected, 'source_sha256': sources,
        'gradient_updates': 0, 'hardware_speedup_measured': False,
        'scope': 'uniform FFN output projection only; producer/attention/vocabulary layers unchanged',
        'slurm_job_id': os.environ.get('SLURM_JOB_ID'), 'torch': torch.__version__,
        'cuda_runtime': torch.version.cuda,
        'gpu': torch.cuda.get_device_name(0) if torch.cuda.is_available() else None, 'layers': []}
    def write():
        temporary = destination / 'result.tmp'
        temporary.write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
        temporary.replace(destination / 'result.json')
    write()
    def terminate(signum, frame):
        raise RuntimeError(f'Received signal {signum}; preserving incomplete attempt')
    signal.signal(signal.SIGTERM, terminate)
    try:
        if not torch.cuda.is_available():
            raise RuntimeError('CUDA unavailable; no silent CPU fallback')
        torch.manual_seed(args.seed)
        torch.set_num_threads(int(os.environ.get('OMP_NUM_THREADS', '4')))
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        torch.cuda.reset_peak_memory_stats()
        origin = args.local_model or selected['model_id']
        load = {'local_files_only': True}
        if not args.local_model:
            load['revision'] = selected['revision']
        tokenizer = AutoTokenizer.from_pretrained(origin, use_fast=True, **load)
        model = AutoModelForCausalLM.from_pretrained(origin, torch_dtype=torch.float16,
            attn_implementation='eager', **load).eval().cuda()
        model.config.use_cache = False
        for parameter in model.parameters():
            parameter.requires_grad_(False)
        record['actual_parameter_count'] = sum(p.numel() for p in model.parameters())
        record['dense_linear_macs_per_token_including_head'] = sum(
            layer.weight.numel() for layer in model.modules() if isinstance(layer, torch.nn.Linear))
        calibration, evaluation, identity = tokens_for_run(tokenizer, args.data_dir, args.seed, args.samples, args.length)
        record['data'] = identity
        record['dense'] = {k: evaluate(model, v, args.max_windows) for k, v in evaluation.items()}
        write()
        saved_macs = 0
        for index, layer, h, count in calibrated_layers(model, calibration):
            begin = time.perf_counter()
            updated, keep, detail = compress(layer.weight.detach(), h, args.method, args.width)
            torch.cuda.synchronize()
            detail.update(index=index, input_tokens=count, shape=list(layer.weight.shape),
                covariance_sha256=tensor_digest(h), mask_sha256=tensor_digest(keep),
                weight_sha256=tensor_digest(updated), compression_seconds=time.perf_counter()-begin)
            saved_macs += int((~keep).sum())
            layer.weight.data.copy_(updated)
            if args.save_endpoint:
                torch.save({'weight': updated.cpu(), 'keep': keep.cpu(), 'detail': detail}, destination / f'layer-{index}.pt')
                detail['endpoint_sha256'] = digest(destination / f'layer-{index}.pt')
            record['layers'].append(detail)
            write()
            print('LAYER', index, detail['calibration_nmse'], detail['compression_seconds'], flush=True)
            del updated, keep
        record['compressed'] = {k: evaluate(model, v, args.max_windows) for k, v in evaluation.items()}
        record['delta_nll'] = {k: record['compressed'][k]['nll_nats']-record['dense'][k]['nll_nats'] for k in evaluation}
        record['relative_ppl_increase'] = {k: math.expm1(v) for k, v in record['delta_nll'].items()}
        record['projection_macs_saved_per_token'] = saved_macs
        record['linear_macs_reduction_including_head'] = saved_macs / record['dense_linear_macs_per_token_including_head']
        if source_hashes() != sources:
            raise RuntimeError('Source changed during execution')
        record['status'] = 'completed'
    except BaseException as error:
        record.update(status='failed', error=repr(error), traceback=traceback.format_exc())
        traceback.print_exc()
    record.update(seconds=time.perf_counter()-started,
                  peak_allocated_MiB=torch.cuda.max_memory_allocated()/2**20 if torch.cuda.is_available() else 0,
                  finished_utc=datetime.now(timezone.utc).isoformat())
    write()
    if record['status'] != 'completed':
        raise RuntimeError('Failed attempt preserved; use a new output directory for another attempt')
    print(json.dumps({'status': record['status'], 'delta_nll': record['delta_nll'],
                      'relative_ppl_increase': record['relative_ppl_increase']}))


if __name__ == '__main__':
    main()
