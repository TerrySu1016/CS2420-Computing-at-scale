"""Bounded block-sequential collision-coding study; no novelty or speed claim."""
import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import signal
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'validation/vendor/sparsegpt'))
import numpy as np
import torch
from ccpack.budgeted_collision import choose_budget_codes
from ccpack.coded_linear import CodedLinear
from ccpack.collision_codes import choose_codes, fit_codes
from ccpack.sparsegpt_mask_audit import audited_sparsegpt_class
from validation.cluster_scale.pilot import Captured, evaluate, tensor_digest, tokens_for_run
from validation.cluster_scale.prepare import digest

METHODS = ('dense', 'int8_rtn', 'sparsegpt_2of4', 'coded4', 'coded_budget2')
NAMES = ('self_attn.k_proj', 'self_attn.v_proj', 'self_attn.q_proj',
         'self_attn.out_proj', 'fc1', 'fc2')


def dump(path, value):
    path = Path(path)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')
    temporary.replace(path)


def utc():
    return datetime.now(timezone.utc).isoformat()


def verify_source():
    path = ROOT / 'deployment_source.json'
    manifest = json.loads(path.read_text())
    for relative, sha in manifest['files'].items():
        if digest(ROOT / relative) != sha:
            raise ValueError(f'Source mismatch: {relative}')
    return digest(path)


@torch.no_grad()
def initial_hidden(model, tokens):
    layers = model.model.decoder.layers
    hidden, kwargs = [], {}
    device = next(model.parameters()).device
    def capture(module, args, named):
        hidden.append(args[0].detach().cpu())
        if not kwargs:
            kwargs.update(named)
        raise Captured()
    handle = layers[0].register_forward_pre_hook(capture, with_kwargs=True)
    try:
        for ids in tokens:
            try:
                model(ids[None].to(device), use_cache=False)
            except Captured:
                pass
    finally:
        handle.remove()
    if len(hidden) != len(tokens):
        raise RuntimeError('Incomplete initial capture')
    return hidden, kwargs


@torch.no_grad()
def block_moments(block, hidden, kwargs):
    device = next(block.parameters()).device
    moments = {name: torch.zeros((block.get_submodule(name).in_features,) * 2,
                dtype=torch.float32, device=device) for name in NAMES}
    counts = dict.fromkeys(NAMES, 0)
    handles = []
    def collect(name):
        def hook(module, args):
            x = args[0].reshape(-1, module.in_features).float()
            moments[name].addmm_(x.T, x)
            counts[name] += len(x)
        return hook
    try:
        for name in NAMES:
            handles.append(block.get_submodule(name).register_forward_pre_hook(collect(name)))
        for value in hidden:
            block(value.to(device), **kwargs)
    finally:
        for handle in handles:
            handle.remove()
    for name in NAMES:
        if not counts[name]:
            raise RuntimeError('Missing calibration observations')
        moments[name].div_(counts[name])
    return moments, counts


@torch.no_grad()
def fit_projection(layer, h, method, batch_rows=8):
    original = layer.weight.detach().clone()
    if method == 'sparsegpt_2of4':
        solver = audited_sparsegpt_class()(layer)
        solver.H = h.clone() * 2
        solver.fasterprune(.5, prunen=2, prunem=4, blocksize=128, percdamp=.01)
        endpoint = {'weight': layer.weight.detach().clone(), 'keep': solver.recorded_keep.clone()}
        assert torch.all(endpoint['keep'].reshape(len(original), -1, 4).sum(-1) == 2)
        solver.free()
        return endpoint, {'kernel': 'pinned SparseGPT with read-only support observer'}
    if method == 'int8_rtn':
        scale = original.float().abs().amax(1, keepdim=True).clamp_min(1e-12) / 127
        integer = (original.float() / scale).round().clamp(-127, 127).to(torch.int8)
        updated = (integer.float() * scale).to(original.dtype)
        return {'weight': updated, 'integer': integer, 'scale_fp32': scale}, {
            'comparison_role': 'weight-only storage reference; not matched MAC precision or area'}
    if method == 'coded4':
        pairs, codes, detail = choose_codes(original, h)
    elif method == 'coded_budget2':
        pairs, codes, detail = choose_budget_codes(original, h, rich_pairs=2, mode='joint')
    else:
        raise ValueError(method)
    updated, coefficients, fit = fit_codes(original, h, pairs, codes, batch_rows=batch_rows)
    endpoint = {'weight': updated, 'coefficients': coefficients, 'pairs': pairs, 'codes': codes}
    if 'rich_pair_mask' in detail:
        rich = detail.pop('rich_pair_mask')
        assert torch.all(rich.reshape(-1, 4).sum(1) == 2)
        assert torch.all(codes[:, ~rich] < 2)
        endpoint['rich_pair_mask'] = rich
    return endpoint, {**detail, **fit}


def install(block, name, endpoint, method):
    layer = block.get_submodule(name)
    if method.startswith('coded'):
        owner_name, _, leaf = name.rpartition('.')
        owner = block.get_submodule(owner_name) if owner_name else block
        setattr(owner, leaf, CodedLinear(endpoint['coefficients'], endpoint['pairs'], endpoint['codes'], layer.bias))
    else:
        layer.weight.data.copy_(endpoint['weight'])


def summarize(methods):
    if set(methods) != set(METHODS) or any(m['status'] != 'completed' for m in methods.values()):
        raise ValueError('Incomplete methods cannot pass a gate')
    rows = []
    rng = np.random.default_rng(421)
    for dataset in ('wikitext_validation', 'c4_development'):
        losses = {m: np.asarray(r['evaluation'][dataset]['window_nll']) for m, r in methods.items()}
        if any(x.shape != (32,) or not np.isfinite(x).all() for x in losses.values()):
            raise ValueError('Expected 32 paired finite windows')
        for candidate in ('coded4', 'coded_budget2'):
            delta = losses[candidate] - losses['sparsegpt_2of4']
            excess = float((losses['sparsegpt_2of4'] - losses['dense']).mean())
            gain = -float(delta.mean())
            reduction = gain / excess if excess > 0 else None
            relative = math.expm1(float((losses[candidate] - losses['dense']).mean()))
            ci = np.quantile(delta[rng.integers(0, 32, (10000, 32))].mean(1), [.025, .975]).tolist()
            rows.append({'dataset': dataset, 'candidate': candidate,
                'ppl': {m: math.exp(float(x.mean())) for m, x in losses.items()},
                'absolute_nll_gain_over_sparsegpt': gain, 'excess_nll_reduction': reduction,
                'candidate_relative_ppl_increase': relative, 'paired_delta_nll_ci95': ci,
                'meets_plus_10_percent_ppl': relative <= .1,
                'software_gate_passed': reduction is not None and reduction >= .3 and gain >= .05 and relative <= .2})
    return {'rows': rows, 'full_code_software_gate_passed': all(r['software_gate_passed'] for r in rows if r['candidate'] == 'coded4'),
            'hardware_advantage_established': False, 'algorithmic_novelty_established': False}


@torch.no_grad()
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--model-index', type=int, choices=(0, 1), required=True)
    parser.add_argument('--data-dir', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    record = {'status': 'running', 'started_utc': utc(), 'config': vars(args), 'methods': {},
        'source_manifest_sha256': verify_source(), 'gradient_updates': 0,
        'calibration': {'seed': 11, 'samples': 128, 'length': 2048, 'propagation': 'method-specific block sequential'},
        'evaluation_role': 'historical development, 32 windows per corpus; not independent confirmation',
        'scope': 'All six block linear maps at 50% packed FP16 coefficients for coded and 2:4 methods; vocabulary and embeddings dense',
        'torch': torch.__version__, 'gpu': torch.cuda.get_device_name()}
    dest = output / 'result.json'
    dump(dest, record)
    begin = time.perf_counter()
    def terminate(signum, frame):
        raise TimeoutError(f'Received signal {signum}; preserving incomplete attempt')
    signal.signal(signal.SIGTERM, terminate)
    try:
        torch.manual_seed(11)
        torch.set_num_threads(4)
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        from transformers import AutoModelForCausalLM, AutoTokenizer
        entry = json.loads((ROOT / 'validation/cluster_scale/model_catalog.json').read_text())[args.model_index]
        record['model'] = entry
        tokenizer = AutoTokenizer.from_pretrained(entry['model_id'], revision=entry['revision'],
                                                 use_fast=True, local_files_only=True)
        calibration, evaluations, identities = tokens_for_run(tokenizer, args.data_dir, 11, 128, 2048)
        evaluations = {k: v[:32] for k, v in evaluations.items()}
        if any(len(v) != 32 for v in evaluations.values()):
            raise ValueError('Incomplete evaluation inputs')
        record['data'] = {**identities, 'used_evaluation_token_sha256': {k: tensor_digest(v) for k, v in evaluations.items()}}
        for method in METHODS:
            model = AutoModelForCausalLM.from_pretrained(entry['model_id'], revision=entry['revision'],
                torch_dtype=torch.float16, attn_implementation='eager', local_files_only=True).eval().cuda()
            model.config.use_cache = False
            for parameter in model.parameters():
                parameter.requires_grad_(False)
            item = {'status': 'running', 'layers': [], 'evaluation': {}}
            record['methods'][method] = item
            dump(dest, record)
            if method != 'dense':
                hidden, kwargs = initial_hidden(model, calibration)
                for index, block in enumerate(model.model.decoder.layers):
                    moments, counts = block_moments(block, hidden, kwargs) if method != 'int8_rtn' else ({}, {})
                    for name in NAMES:
                        layer_start = time.perf_counter()
                        h = moments.get(name)
                        endpoint, detail = fit_projection(block.get_submodule(name), h, method)
                        install(block, name, endpoint, method)
                        path = output / f'{method}-block{index}-{name}.pt'
                        torch.save({k: v.cpu() for k, v in endpoint.items()}, path)
                        item['layers'].append({'block': index, 'name': name, 'endpoint': path.name,
                            'endpoint_sha256': digest(path), 'calibration_h_sha256': tensor_digest(h) if h is not None else None,
                            'input_tokens': counts.get(name), 'detail': detail, 'seconds': time.perf_counter()-layer_start})
                        del endpoint
                    del moments
                    hidden = [block(value.cuda(), **kwargs)[0].detach().cpu() for value in hidden]
                    print('BLOCK', method, index, round(time.perf_counter()-begin, 1), flush=True)
                    dump(dest, record)
                del hidden, kwargs
            for name, windows in evaluations.items():
                item['evaluation'][name] = evaluate(model, windows)
                print('EVAL', method, name, item['evaluation'][name]['ppl'], flush=True)
                dump(dest, record)
            item['status'] = 'completed'
            del model
            torch.cuda.empty_cache()
            dump(dest, record)
        if verify_source() != record['source_manifest_sha256']:
            raise RuntimeError('Source manifest changed during execution')
        record['decision'] = summarize(record['methods'])
        record['status'] = 'completed'
    except BaseException:
        record.update(status='failed', error=traceback.format_exc())
        raise
    finally:
        record.update(finished_utc=utc(), seconds=time.perf_counter()-begin)
        dump(dest, record)


if __name__ == '__main__':
    main()
