"""Bounded two-family full-model experiment with fixed algorithm-selection gates."""
import argparse
from datetime import datetime, timezone
import gc
import json
import math
from pathlib import Path
import signal
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import numpy as np
import torch
from ccpack.collision_codes import choose_codes, fit_codes
from ccpack.coded_linear import CodedLinear
from ccpack.dual_ls import row_ls_dual
from ccpack.routing_graph import conditional_costs, choose_support
from ccpack.sequential_pairs import sequential_codes
from validation.cluster_scale.pilot import Captured, evaluate, tensor_digest
from validation.cluster_scale.prepare import digest

CONTROLS = ('dense', 'int8_rtn', 'axis_cc', 'partition_2of4', 'static_codes',
            'fixed_forward', 'fixed_reverse')
CANDIDATES = ('learned_forward', 'learned_reverse')
METHODS = CONTROLS + CANDIDATES
DATASETS = ('wikitext_validation', 'c4_development', 'ptb_validation')


def utc():
    return datetime.now(timezone.utc).isoformat()


def dump(path, value):
    path = Path(path)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(value, indent=2)+'\n', encoding='utf-8')
    tmp.replace(path)


def verify_source():
    path = ROOT/'deployment_source.json'
    for relative, sha in json.loads(path.read_text())['files'].items():
        if digest(ROOT/relative) != sha:
            raise RuntimeError(f'Source changed: {relative}')
    return digest(path)


def parts(model):
    if model.config.model_type == 'opt':
        return model.model.decoder.layers, ('self_attn.k_proj', 'self_attn.v_proj',
            'self_attn.q_proj', 'self_attn.out_proj', 'fc1', 'fc2')
    if model.config.model_type == 'qwen2':
        return model.model.layers, ('self_attn.k_proj', 'self_attn.v_proj',
            'self_attn.q_proj', 'self_attn.o_proj', 'mlp.gate_proj', 'mlp.up_proj', 'mlp.down_proj')
    raise ValueError('Unsupported architecture')


@torch.no_grad()
def initial_hidden(model, tokens):
    layers, _ = parts(model)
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
def moments(block, names, hidden, kwargs):
    device = next(block.parameters()).device
    h = {name: torch.zeros((block.get_submodule(name).in_features,)*2,
                           device=device, dtype=torch.float32) for name in names}
    counts = dict.fromkeys(names, 0)
    handles = []
    def collect(name):
        def hook(module, args):
            x = args[0].reshape(-1, module.in_features).float()
            h[name].addmm_(x.T, x)
            counts[name] += len(x)
        return hook
    try:
        for name in names:
            handles.append(block.get_submodule(name).register_forward_pre_hook(collect(name)))
        for value in hidden:
            block(value.to(device), **kwargs)
    finally:
        for handle in handles:
            handle.remove()
    for name in names:
        if counts[name] == 0:
            raise RuntimeError('Missing observations')
        h[name].div_(counts[name])
        if not torch.isfinite(h[name]).all():
            raise FloatingPointError('Non-finite covariance')
    return h, counts


@torch.no_grad()
def fit(layer, h, method):
    w = layer.weight.detach()
    if method == 'int8_rtn':
        scale = w.float().abs().amax(1, keepdim=True).clamp_min(1e-12)/127
        integer = (w.float()/scale).round().clamp(-127, 127).to(torch.int8)
        return {'weight': (integer.float()*scale).to(w.dtype), 'integer': integer,
                'scale_fp32': scale}, {'role': 'Storage reference, not area matched'}
    if method == 'partition_2of4':
        costs = conditional_costs(w, h)
        keep, detail = choose_support(costs, 'partition')
        del costs
        weight, ls = row_ls_dual(w, h, keep, return_diagnostics=True)
        support = detail.pop('support_ids')
        graphs = detail.pop('graph_ids')
        return {'weight': weight, 'keep': keep, 'support_ids': support,
                'graph_ids': torch.tensor(graphs)}, {**detail, **ls}
    if method.startswith(('fixed_', 'learned_')):
        return sequential_codes(w, h, learned=method.startswith('learned_'),
                                reverse=method.endswith('reverse'))
    if method not in ('axis_cc', 'static_codes'):
        raise ValueError(method)
    pairs, codes, choice = choose_codes(w, h, direction_count=2 if method == 'axis_cc' else 4)
    weight, coefficients, detail = fit_codes(w, h, pairs, codes, batch_rows=8)
    return {'weight': weight, 'coefficients': coefficients, 'pairs': pairs, 'codes': codes}, {**choice, **detail}


def install(block, name, endpoint):
    layer = block.get_submodule(name)
    if 'coefficients' in endpoint:
        owner_name, _, leaf = name.rpartition('.')
        owner = block.get_submodule(owner_name) if owner_name else block
        setattr(owner, leaf, CodedLinear(endpoint['coefficients'], endpoint['pairs'], endpoint['codes'], layer.bias))
    else:
        layer.weight.data.copy_(endpoint['weight'])


def decision(methods, candidates=CANDIDATES):
    required = set(CONTROLS) | set(candidates)
    if not required.issubset(methods) or any(methods[m]['status'] != 'completed' for m in required):
        return {'eligible': False, 'reason': 'Incomplete or failed endpoint', 'selected': None}
    rng = np.random.default_rng(421)
    rows, scores = [], {}
    for candidate in candidates:
        passed, gains = True, []
        for dataset in DATASETS:
            loss = {m: np.asarray(methods[m]['evaluation'][dataset]['window_nll']) for m in required}
            expected = 16 if dataset == 'ptb_validation' else 32
            if any(v.shape != (expected,) or not np.isfinite(v).all() for v in loss.values()):
                raise ValueError('Invalid paired losses')
            control = min(('static_codes', 'fixed_forward', 'fixed_reverse'), key=lambda m: float(loss[m].mean()))
            gain = float((loss[control]-loss[candidate]).mean())
            excess = float((loss[control]-loss['dense']).mean())
            relative = math.expm1(float((loss[candidate]-loss['dense']).mean()))
            reduction = gain/excess if excess > 0 else None
            delta = loss[candidate]-loss[control]
            ci = np.quantile(delta[rng.integers(0, expected, (10000, expected))].mean(1), [.025, .975]).tolist()
            gate = gain >= -.01 if dataset == 'ptb_validation' else (gain >= .03 and reduction is not None and reduction >= .1 and relative <= .2)
            passed &= gate
            if dataset != 'ptb_validation':
                gains.append(gain)
            rows.append({'candidate': candidate, 'dataset': dataset, 'strongest_same_format_control': control,
                'nll_gain': gain, 'excess_nll_reduction': reduction, 'relative_ppl_increase': relative,
                'paired_delta_nll_ci95': ci, 'gate_passed': bool(gate),
                'ppl': {m: math.exp(float(v.mean())) for m, v in loss.items()},
                'nll_gain_over_axis_cc': float((loss['axis_cc']-loss[candidate]).mean()),
                'nll_gain_over_partition_2of4': float((loss['partition_2of4']-loss[candidate]).mean())})
        if passed:
            scores[candidate] = min(gains)
    selected = max(scores, key=scores.get) if scores else None
    return {'eligible': selected is not None, 'selected': selected, 'rows': rows,
            'algorithmic_novelty_established': False, 'hardware_advantage_established': False}


def load_tokens(directory, index):
    directory = Path(directory)
    manifest = json.loads((directory/'manifest.json').read_text())
    values = {}
    for name in ('calibration', *DATASETS):
        filename = f'model{index}-{name}.pt'
        if digest(directory/filename) != manifest['files'][filename]:
            raise RuntimeError('Data file changed')
        value = torch.load(directory/filename, map_location='cpu', weights_only=True)
        if tensor_digest(value) != manifest['models'][str(index)]['tokens'][name]['sha256']:
            raise RuntimeError('Token identity changed')
        values[name] = value
    return values, {'manifest_sha256': digest(directory/'manifest.json'),
                    'model_tokens': manifest['models'][str(index)], 'reserved_c4_evaluated': False}


@torch.no_grad()
def run_model(index, data_dir, output, candidates):
    from transformers import AutoModelForCausalLM
    output.mkdir(parents=True, exist_ok=False)
    entry = json.loads((ROOT/'validation/cluster_scale/model_catalog.json').read_text())[index]
    tokens, identity = load_tokens(data_dir, index)
    dtype = torch.float16 if entry['family'] == 'opt' else torch.bfloat16
    record = {'status': 'running', 'started_utc': utc(), 'model': entry, 'dtype': str(dtype),
        'methods': {}, 'data': identity, 'source_manifest_sha256': verify_source(), 'gradient_updates': 0,
        'calibration': {'seed': 59, 'samples': 128, 'length': 2048, 'propagation': 'method-specific earlier blocks'},
        'scope': 'Every attention/FFN linear; embedding/head/norm/bias dense',
        'torch': torch.__version__, 'gpu': torch.cuda.get_device_name(), 'evaluation_role': 'development screening'}
    dest, begin = output/'result.json', time.perf_counter()
    dump(dest, record)
    try:
        for method in CONTROLS + tuple(candidates):
            item = {'status': 'running', 'started_utc': utc(), 'layers': [], 'evaluation': {}}
            record['methods'][method] = item
            dump(dest, record)
            method_start = time.perf_counter()
            model, hidden, kwargs, h, endpoint = None, None, None, None, None
            try:
                model = AutoModelForCausalLM.from_pretrained(entry['model_id'], revision=entry['revision'],
                    torch_dtype=dtype, attn_implementation='eager', local_files_only=True).eval().cuda()
                model.config.use_cache = False
                for parameter in model.parameters():
                    parameter.requires_grad_(False)
                if method != 'dense':
                    blocks, names = parts(model)
                    if method != 'int8_rtn':
                        hidden, kwargs = initial_hidden(model, tokens['calibration'])
                    for b, block in enumerate(blocks):
                        h, counts = moments(block, names, hidden, kwargs) if method != 'int8_rtn' else ({}, {})
                        for name in names:
                            start = time.perf_counter()
                            endpoint, detail = fit(block.get_submodule(name), h.get(name), method)
                            if not torch.isfinite(endpoint['weight']).all():
                                raise FloatingPointError('Non-finite endpoint')
                            install(block, name, endpoint)
                            path = output/f'{method}-block{b}-{name}.pt'
                            temporary = path.with_suffix('.tmp')
                            torch.save({k: v.cpu() for k, v in endpoint.items()}, temporary)
                            temporary.replace(path)
                            item['layers'].append({'block': b, 'name': name, 'endpoint': path.name,
                                'endpoint_sha256': digest(path), 'detail': detail,
                                'input_tokens': counts.get(name), 'calibration_h_sha256': tensor_digest(h[name]) if name in h else None,
                                'seconds': time.perf_counter()-start})
                            endpoint = None
                        h = None
                        if hidden is not None:
                            hidden = [block(value.cuda(), **kwargs)[0].detach().cpu() for value in hidden]
                        print('BLOCK', index, method, b, round(time.perf_counter()-begin, 1), flush=True)
                        dump(dest, record)
                    hidden, kwargs = None, None
                for name in DATASETS:
                    item['evaluation'][name] = evaluate(model, tokens[name])
                    print('EVAL', index, method, name, item['evaluation'][name]['ppl'], flush=True)
                    dump(dest, record)
                item['status'] = 'completed'
            except (TimeoutError, KeyboardInterrupt):
                item.update(status='interrupted', error=traceback.format_exc())
                raise
            except Exception:
                item.update(status='failed', error=traceback.format_exc())
                print('METHOD_FAILED', index, method, item['error'], flush=True)
            finally:
                item.update(seconds=time.perf_counter()-method_start, finished_utc=utc())
                model, hidden, kwargs, h, endpoint = None, None, None, None, None
                # Explicitly release the last block reference as well.
                if 'block' in locals():
                    del block, blocks
                gc.collect()
                torch.cuda.empty_cache()
                dump(dest, record)
        record['decision'] = decision(record['methods'], candidates)
        record['status'] = 'completed' if all(v['status'] == 'completed' for v in record['methods'].values()) else 'completed_with_failures'
        if verify_source() != record['source_manifest_sha256']:
            raise RuntimeError('Source manifest changed')
    except BaseException:
        record.update(status='failed', error=traceback.format_exc())
        raise
    finally:
        record.update(finished_utc=utc(), seconds=time.perf_counter()-begin)
        dump(dest, record)
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--model-index', type=int, choices=(0, 4), required=True)
    parser.add_argument('--data-dir', required=True)
    parser.add_argument('--base-data', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--seconds', type=int, required=True)
    args = parser.parse_args()
    torch.set_num_threads(4)
    torch.manual_seed(59)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    def terminate(signum, frame):
        raise TimeoutError(f'Bounded worker received signal {signum}')
    signal.signal(signal.SIGTERM, terminate)
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    begin = time.monotonic()
    pilot = run_model(args.model_index, args.data_dir, output/'pilot', CANDIDATES)
    campaign = {'pilot_decision': pilot.get('decision'), 'scale_started': False,
                'source_manifest_sha256': verify_source()}
    dump(output/'campaign.json', campaign)
    if pilot.get('decision', {}).get('eligible') and args.seconds-(time.monotonic()-begin) >= 2700:
        selected = pilot['decision']['selected']
        medium = 1 if args.model_index == 0 else 5
        campaign.update(scale_started=True, selected=selected, scale_model_index=medium)
        dump(output/'campaign.json', campaign)
        subprocess.run([sys.executable, str(ROOT/'validation/cluster_scale/prepare.py'),
            '--model-index', str(medium), '--data-dir', args.base_data], check=True, timeout=600)
        scale = run_model(medium, args.data_dir, output/'scale', (selected,))
        campaign['scale_decision'] = scale.get('decision')
    else:
        campaign['scale_skip_reason'] = 'Pilot failed the frozen gate or fewer than 45 minutes remained'
    campaign.update(finished_utc=utc(), seconds=time.monotonic()-begin)
    dump(output/'campaign.json', campaign)


if __name__ == '__main__':
    main()
