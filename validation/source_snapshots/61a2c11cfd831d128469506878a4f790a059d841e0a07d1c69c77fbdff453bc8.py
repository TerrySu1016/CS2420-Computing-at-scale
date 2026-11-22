"""All-block-linear stress test, including strong common-moment controls."""
import argparse
import copy
import json
import math
import os
from pathlib import Path
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import numpy as np
import torch
from transformers import OPTForCausalLM
from ccpack.coded_linear import CodedLinear
from ccpack.collision_codes import choose_codes, fit_codes
from ccpack.dual_ls import row_ls_dual
from ccpack.routing_graph import conditional_costs, choose_support
from validation.provenance import snapshot
from validation.routing_graph.run_screen import HERE, digest, dump, now
from validation.run_opt import CACHE, digest_tensor, evaluate
from sparsegpt import SparseGPT

METHODS = ('partition', 'sparsegpt_static', 'sparsegpt_mask_ls', 'sum_difference_four')
NAMES = ('self_attn.k_proj', 'self_attn.v_proj', 'self_attn.q_proj',
         'self_attn.out_proj', 'fc1', 'fc2')


def freeze():
    target = HERE / 'all_linear_launch.json'
    if target.exists():
        raise RuntimeError('Preserve launch')
    parent = json.loads((HERE / 'whole_launch.json').read_text())
    results = json.loads((HERE / 'whole_completed.json').read_text())
    assert results['status'] == 'completed'
    assets = dict(parent['asset_sha256'])
    for name in ('whole_launch.json', 'whole_result.json', 'whole_completed.json', 'whole_continuation_launch.json'):
        assets[str((HERE / name).relative_to(ROOT))] = digest(HERE / name)
    record = next(r for r in results['records'] if r['model'] == 'opt-125m')
    for name in ('partition', 'sum_difference_four'):
        for layer in record['methods'][name]['layers']:
            assets[layer['endpoint']] = layer['endpoint_sha256']
    for relative, sha in assets.items():
        assert digest(ROOT / relative) == sha, relative
    sources = [Path(__file__), HERE / 'ALL_LINEAR_PROTOCOL.md', HERE / 'run_screen.py',
               ROOT / 'ccpack/coded_linear.py', ROOT / 'ccpack/collision_codes.py',
               ROOT / 'ccpack/routing_graph.py', ROOT / 'ccpack/dual_ls.py', ROOT / 'validation/run_opt.py',
               ROOT / 'validation/provenance.py', ROOT / 'validation/vendor/sparsegpt/sparsegpt.py',
               ROOT / 'validation/vendor/sparsegpt/quant.py']
    dump(target, {'created_utc': now(), 'development_only': True, 'source_sha256': snapshot(sources),
        'asset_sha256': assets, 'moment_manifest': parent['moment_manifests']['opt-125m'],
        'token_path': parent['token_path'], 'token_sha256': parent['token_sha256'],
        'methods': METHODS, 'layer_names': NAMES, 'gradient_updates': 0,
        'gate': {'excess_nll_reduction_min': .3, 'absolute_nll_gain_min': .05,
                 'relative_ppl_increase_max': .2}, 'main_confirmation_data_used': False})
    print('FROZEN', digest(target), flush=True)


def summarize(methods, gate):
    rng, rows = np.random.default_rng(421), []
    for dataset in methods['dense']['evaluation']:
        losses = {m: np.array(v['evaluation'][dataset]['window_nll']) for m, v in methods.items()}
        if set(losses) != {'dense', *METHODS} or any(len(v) != 16 or not np.isfinite(v).all() for v in losses.values()):
            raise ValueError('Invalid evaluation records')
        best = min(METHODS[:-1], key=lambda m: float(losses[m].mean()))
        candidate = losses['sum_difference_four']
        excess = float((losses[best]-losses['dense']).mean())
        gain = float((losses[best]-candidate).mean())
        reduction = gain/excess if excess > 0 else None
        relative = math.expm1(float((candidate-losses['dense']).mean()))
        indices = rng.integers(0, 16, (10000, 16))
        ci = np.quantile((candidate-losses[best])[indices].mean(1), [.025, .975]).tolist()
        rows.append({'dataset': dataset, 'ppl': {m: math.exp(float(v.mean())) for m, v in losses.items()},
            'strongest_control': best, 'absolute_nll_gain': gain, 'excess_nll_reduction': reduction,
            'coded_relative_ppl_increase': relative, 'meets_plus_10_percent_ppl': relative <= .1,
            'coded_minus_best_nll_ci95': ci, 'scale_gate_passed': reduction is not None
                and reduction >= gate['excess_nll_reduction_min'] and gain >= gate['absolute_nll_gain_min']
                and relative <= gate['relative_ppl_increase_max']})
    return {'rows': rows, 'other_model_all_linear_pilot_eligible': len(rows) == 2 and all(r['scale_gate_passed'] for r in rows),
            'novel_algorithm_established': False, 'physical_cost_measured': False,
            'scope': 'Adaptive one-model development stress test, common dense calibration moments'}


@torch.no_grad()
def run():
    launch_path, dest = HERE / 'all_linear_launch.json', HERE / 'all_linear_result.json'
    launch = json.loads(launch_path.read_text())
    for relative, sha in {**launch['source_sha256'], **launch['asset_sha256']}.items():
        if digest(ROOT / relative) != sha:
            raise ValueError(f'Frozen dependency changed: {relative}')
    endpoint_dir = Path(os.environ['LOCALAPPDATA']) / 'cc-research-cache/20261122-routing/all_linear_collision_screen'
    if dest.exists() or endpoint_dir.exists():
        raise RuntimeError('Preserve prior attempts')
    endpoint_dir.mkdir(parents=True)
    whole = json.loads((HERE / 'whole_completed.json').read_text())
    parent = next(r for r in whole['records'] if r['model'] == 'opt-125m')
    torch.set_num_threads(4)
    torch.manual_seed(421)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    meta = json.loads((ROOT / launch['moment_manifest']).read_text())
    all_h = torch.load(ROOT / meta['moment_path'], map_location='cpu', weights_only=True)['h']
    tokens = torch.load(ROOT / launch['token_path'], map_location='cpu', weights_only=True)
    for name, value in tokens.items():
        assert digest_tensor(value) == launch['token_sha256'][name]
    start = time.perf_counter()
    result = {'started_utc': now(), 'status': 'running', 'development_only': True,
        'launch_sha256': digest(launch_path), 'gradient_updates': 0,
        'methods': {'dense': {**copy.deepcopy(parent['methods']['dense']), 'reused_without_evaluation': True}}}
    dump(dest, result)
    try:
        for method in METHODS:
            model = OPTForCausalLM.from_pretrained(CACHE / 'opt-125m', local_files_only=True,
                        torch_dtype=torch.float16, attn_implementation='eager').eval().cuda()
            model.config.use_cache = False
            record = {'layers': [], 'evaluation': {}}
            result['methods'][method] = record
            for index, block in enumerate(model.model.decoder.layers):
                for name in NAMES:
                    layer = block.get_submodule(name)
                    w, h = layer.weight.detach().clone(), all_h[f'{index}.{name}'].cuda()
                    begin = time.perf_counter()
                    reused = name == 'fc2' and method in ('partition', 'sum_difference_four')
                    if reused:
                        old = parent['methods'][method]['layers'][index]
                        assert digest_tensor(h) == old['calibration_h_sha256']
                        saved = torch.load(ROOT / old['endpoint'], map_location='cpu', weights_only=True)
                        endpoint = {k: v.cuda() for k, v in saved.items()}
                    elif method == 'partition':
                        costs = conditional_costs(w, h)
                        mask, detail = choose_support(costs, 'partition')
                        endpoint = {'weight': row_ls_dual(w, h, mask, batch_rows=4), 'keep': mask}
                        del costs, mask
                    elif method == 'sum_difference_four':
                        pairs, codes, detail = choose_codes(w, h)
                        fitted, coefficients, diagnostics = fit_codes(w, h, pairs, codes, batch_rows=4)
                        endpoint = {'weight': fitted, 'coefficients': coefficients, 'pairs': pairs, 'codes': codes}
                        del fitted, coefficients, pairs, codes
                    elif method == 'sparsegpt_static':
                        solver = SparseGPT(layer)
                        # SparseGPT's H is proportional to 2 X^T X / sequences.
                        # Our cached H is X^T X / tokens; the positive scale is
                        # immaterial to this weight-only solve with relative damping.
                        solver.H = h.clone()*2
                        solver.fasterprune(.5, prunen=2, prunem=4, blocksize=128, percdamp=.01)
                        fitted = layer.weight.detach().clone()
                        mask = fitted != 0
                        assert torch.all(mask.reshape(len(w), -1, 4).sum(-1) == 2)
                        endpoint = {'weight': fitted, 'keep': mask}
                        solver.free()
                        del solver, fitted, mask
                    else:
                        old = endpoint_dir / f'sparsegpt_static_{index}_{name}.pt'
                        saved = torch.load(old, map_location='cpu', weights_only=True)
                        mask = saved['keep'].cuda()
                        endpoint = {'weight': row_ls_dual(w, h, mask, batch_rows=4), 'keep': mask}
                        del mask
                    if method == 'sum_difference_four':
                        owner_name, _, leaf = name.rpartition('.')
                        owner = block.get_submodule(owner_name) if owner_name else block
                        setattr(owner, leaf, CodedLinear(endpoint['coefficients'], endpoint['pairs'], endpoint['codes'], layer.bias))
                    else:
                        layer.weight.data.copy_(endpoint['weight'])
                    path = endpoint_dir / f'{method}_{index}_{name}.pt'
                    torch.save({k: v.cpu() for k, v in endpoint.items()}, path)
                    record['layers'].append({'block': index, 'name': name, 'reused_without_refit': reused,
                        'seconds': time.perf_counter()-begin, 'calibration_h_sha256': digest_tensor(h),
                        'endpoint': str(path), 'endpoint_sha256': digest(path)})
                    del w, h, endpoint
                print('BLOCK', method, index, flush=True)
                dump(dest, result)
            for key, value in tokens.items():
                record['evaluation'][key] = evaluate(model, value, 2048, max_windows=16)
                print('RESULT', method, key, record['evaluation'][key]['ppl'], flush=True)
                dump(dest, result)
            del model
            torch.cuda.empty_cache()
        result['decision'] = summarize(result['methods'], launch['gate'])
        result['status'] = 'completed'
    except BaseException:
        result['status'] = 'failed'
        result['error'] = traceback.format_exc()
        raise
    finally:
        result['finished_utc'] = now()
        result['elapsed_seconds'] = time.perf_counter()-start
        dump(dest, result)
    print('DECISION', json.dumps(result['decision']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('freeze', 'run'))
    args = parser.parse_args()
    freeze() if args.action == 'freeze' else run()
