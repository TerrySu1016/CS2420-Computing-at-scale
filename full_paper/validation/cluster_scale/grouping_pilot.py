"""Nonduplicate grouping pilot; share dense calibration across new endpoints."""
import argparse
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import signal
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import torch
from ccpack.nm_assignment import METHODS, projection_candidates
from validation.cluster_scale.methods import decoder_parts
from validation.cluster_scale.pilot import calibrated_layers, evaluate, source_hashes, tensor_digest, tokens_for_run
from validation.cluster_scale.prepare import digest


def atomic_json(path, value):
    path = Path(path)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')
    temporary.replace(path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--model-index', type=int, required=True)
    parser.add_argument('--data-dir', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--methods', nargs='+', choices=METHODS, default=list(METHODS))
    parser.add_argument('--smoke', action='store_true')
    parser.add_argument('--dtype', choices=['float16', 'bfloat16'], default='float16')
    args = parser.parse_args()
    if len(set(args.methods)) != len(args.methods):
        parser.error('Duplicate methods')
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    for method in args.methods:
        (output / method).mkdir()
    samples, length, max_windows = (2, 128, 2) if args.smoke else (128, 2048, 0)
    config = dict(vars(args), samples=samples, length=length, seed=11, width=4, max_windows=max_windows)
    catalog = json.loads((Path(__file__).parent / 'model_catalog.json').read_text())
    selected = catalog[args.model_index]
    sources = source_hashes()
    record = {'status': 'running', 'config': config, 'model': selected,
        'started_utc': datetime.now(timezone.utc).isoformat(), 'source_sha256': sources,
        'scope': 'FFN output projection only; unchanged producers, attention and vocabulary head',
        'gradient_updates': 0, 'fits_per_layer_per_method': 1,
        'stage': 'runtime smoke only' if args.smoke else 'development grouping pilot',
        'hardware_speedup_measured': False, 'torch': torch.__version__, 'cuda_runtime': torch.version.cuda,
        'methods': {method: {'status': 'pending', 'layers': []} for method in args.methods}}
    write = lambda: atomic_json(output / 'result.json', record)
    write()
    start = time.perf_counter()
    def terminate(signum, frame):
        raise RuntimeError(f'Signal {signum}; incomplete results are not evidence')
    signal.signal(signal.SIGTERM, terminate)
    try:
        from transformers import AutoModelForCausalLM, AutoTokenizer
        if not torch.cuda.is_available():
            raise RuntimeError('CUDA required')
        torch.set_num_threads(int(os.environ.get('OMP_NUM_THREADS', '4')))
        torch.manual_seed(11)
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        torch.cuda.reset_peak_memory_stats()
        record['gpu'] = torch.cuda.get_device_name(0)
        load = dict(revision=selected['revision'], local_files_only=True)
        tokenizer = AutoTokenizer.from_pretrained(selected['model_id'], use_fast=True, **load)
        model = AutoModelForCausalLM.from_pretrained(selected['model_id'], torch_dtype=getattr(torch, args.dtype),
            attn_implementation='eager', **load).eval().cuda()
        model.config.use_cache = False
        for parameter in model.parameters():
            parameter.requires_grad_(False)
        record['actual_parameter_count'] = sum(p.numel() for p in model.parameters())
        record['dense_linear_macs_per_token_including_head'] = sum(
            layer.weight.numel() for layer in model.modules() if isinstance(layer, torch.nn.Linear))
        calibration, evaluation, record['data'] = tokens_for_run(
            tokenizer, args.data_dir, 11, samples, length)
        record['dense'] = {key: evaluate(model, value, max_windows) for key, value in evaluation.items()}
        write()
        print('DENSE', {key: value['ppl'] for key, value in record['dense'].items()}, flush=True)
        saved_macs = 0
        for index, layer, h, count in calibrated_layers(model, calibration):
            begin = time.perf_counter()
            covariance_sha = tensor_digest(h)
            for method, fitted, keep, detail in projection_candidates(layer.weight.detach(), h, args.methods):
                torch.cuda.synchronize()
                detail.update(index=index, input_tokens=count, shape=list(layer.weight.shape),
                    weight_dtype=str(layer.weight.dtype),
                    covariance_sha256=covariance_sha, mask_sha256=tensor_digest(keep),
                    weight_sha256=tensor_digest(fitted), seconds_since_layer_start=time.perf_counter()-begin)
                endpoint = output / method / f'layer-{index}.pt'
                temporary = endpoint.with_suffix('.tmp')
                torch.save({'weight': fitted.cpu(), 'keep': keep.cpu(), 'detail': detail}, temporary)
                temporary.replace(endpoint)
                detail['endpoint_sha256'] = digest(endpoint)
                record['methods'][method]['layers'].append(detail)
                write()
                print('LAYER', index, method, detail['calibration_nmse'], flush=True)
            saved_macs += layer.weight.numel() // 4
        record['projection_macs_saved_per_token'] = saved_macs
        record['linear_macs_reduction_including_head'] = saved_macs / record['dense_linear_macs_per_token_including_head']
        layers, projection = decoder_parts(model)
        for method in args.methods:
            for index, block in enumerate(layers):
                endpoint = torch.load(output / method / f'layer-{index}.pt', map_location='cpu')
                projection(block).weight.data.copy_(endpoint['weight'])
            entry = record['methods'][method]
            entry['compressed'] = {key: evaluate(model, value, max_windows) for key, value in evaluation.items()}
            entry['delta_nll'] = {key: value['nll_nats'] - record['dense'][key]['nll_nats']
                                  for key, value in entry['compressed'].items()}
            entry['relative_ppl_increase'] = {key: math.expm1(value) for key, value in entry['delta_nll'].items()}
            entry['status'] = 'completed'
            write()
            print('EVALUATED', method, entry['relative_ppl_increase'], flush=True)
        if source_hashes() != sources:
            raise RuntimeError('Sources changed during execution')
        record['status'] = 'completed'
    except BaseException as error:
        record.update(status='failed', error=repr(error), traceback=traceback.format_exc())
        traceback.print_exc()
    record.update(seconds=time.perf_counter()-start, finished_utc=datetime.now(timezone.utc).isoformat(),
        peak_allocated_MiB=torch.cuda.max_memory_allocated()/2**20 if torch.cuda.is_available() else 0)
    write()
    if record['status'] != 'completed':
        raise RuntimeError('Failed attempt preserved; never overwrite an attempt directory')


if __name__ == '__main__':
    main()
