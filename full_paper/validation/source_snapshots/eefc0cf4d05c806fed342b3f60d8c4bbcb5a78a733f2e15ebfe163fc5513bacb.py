"""Bounded whole-model pilot with immutable sources and explicit coded forward."""
import argparse
import json
import math
from pathlib import Path
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd
import torch
from transformers import AutoTokenizer, OPTForCausalLM
from ccpack.coded_linear import CodedLinear
from ccpack.collision_codes import choose_codes, fit_codes
from ccpack.dual_ls import row_ls_dual
from ccpack.routing_graph import choose_support, conditional_costs
from validation.provenance import snapshot
from validation.routing_graph.run_screen import HERE, digest, dump, now
from validation.run_opt import CACHE, digest_tensor, evaluate

METHODS = ('dense', 'partition', 'sum_difference_four')


def freeze():
    path = HERE / 'whole_launch.json'
    if path.exists():
        raise RuntimeError('Preserve launch')
    parent = json.loads((HERE / 'codes_launch.json').read_text())
    results = json.loads((HERE / 'codes_result.json').read_text())
    assert results['status'] == 'completed' and results['decision']['promote_to_whole_model_pilot']
    assets = dict(parent['asset_sha256'])
    for name in ('codes_launch.json', 'codes_result.json'):
        assets[str((HERE / name).relative_to(ROOT))] = digest(HERE / name)
    for r in results['records']:
        assets[r['endpoint']] = r['endpoint_sha256']
    meta = json.loads((ROOT / parent['moment_manifests']['opt-350m']).read_text())
    for r in meta['layers']:
        assets[r['moment_path']] = r['moment_sha256']
    parquet = CACHE / 'wikitext2/validation.parquet'
    assets[str(parquet.relative_to(ROOT))] = digest(parquet)
    for relative, sha in assets.items():
        if digest(ROOT / relative) != sha:
            raise ValueError(f'Asset changed: {relative}')
    tokenizer = AutoTokenizer.from_pretrained(CACHE / 'opt-125m', use_fast=False, local_files_only=True)
    ids = tokenizer('\n\n'.join(pd.read_parquet(parquet)['text'].tolist()), return_tensors='pt').input_ids
    assert ids.numel() >= 16 * 2048
    c4 = torch.load(ROOT / parent['development_manifest']['token_path'], map_location='cpu', weights_only=True)
    tokens = {'wikitext_validation': ids[:, :16*2048], 'c4_historical_development': c4[:16].reshape(1, -1)}
    token_path = CACHE / 'routing_whole_tokens.pt'
    if token_path.exists():
        raise RuntimeError('Preserve existing token artifact')
    torch.save(tokens, token_path)
    assets[str(token_path.relative_to(ROOT))] = digest(token_path)
    sources = [Path(__file__), HERE / 'WHOLE_MODEL_PROTOCOL.md', HERE / 'run_screen.py',
               ROOT / 'ccpack/coded_linear.py', ROOT / 'ccpack/collision_codes.py',
               ROOT / 'ccpack/routing_graph.py', ROOT / 'ccpack/dual_ls.py',
               ROOT / 'validation/run_opt.py', ROOT / 'validation/provenance.py',
               ROOT / 'tests/test_coded_linear.py']
    launch = {'created_utc': now(), 'development_only': True, 'source_sha256': snapshot(sources),
              'asset_sha256': assets, 'moment_manifests': parent['moment_manifests'],
              'token_path': str(token_path.relative_to(ROOT)),
              'token_sha256': {k: digest_tensor(v) for k, v in tokens.items()},
              'models': ['opt-125m', 'opt-350m'], 'methods': METHODS,
              'scope': 'All FC2 only, half packed coefficient/MAC count; other parameters dense',
              'eta': .01, 'batch_rows': 4, 'gradient_updates': 0, 'main_confirmation_data_used': False,
              'gate': {'excess_nll_reduction_min': .3, 'absolute_nll_gain_min': .02,
                       'relative_ppl_increase_max': .2},
              'publication_quality_relative_ppl_target': .1}
    dump(path, launch)
    print('FROZEN', digest(path), flush=True)


def summarize(records, gate):
    rows = []
    rng = np.random.default_rng(421)
    for record in records:
        if set(record['methods']) != set(METHODS):
            raise ValueError('Incomplete comparison')
        for dataset in record['methods']['dense']['evaluation']:
            a = {m: np.array(record['methods'][m]['evaluation'][dataset]['window_nll']) for m in METHODS}
            if any(len(x) != 16 or not np.isfinite(x).all() for x in a.values()):
                raise ValueError('Invalid paired windows')
            excess = float((a['partition'] - a['dense']).mean())
            gain = float((a['partition'] - a['sum_difference_four']).mean())
            reduction = gain / excess if excess > 0 else None
            relative = math.expm1(float((a['sum_difference_four'] - a['dense']).mean()))
            idx = rng.integers(0, 16, (10000, 16))
            ci = np.quantile((a['sum_difference_four']-a['partition'])[idx].mean(1), [.025, .975]).tolist()
            rows.append({'model': record['model'], 'dataset': dataset,
                'dense_ppl': math.exp(float(a['dense'].mean())),
                'partition_ppl': math.exp(float(a['partition'].mean())),
                'coded_ppl': math.exp(float(a['sum_difference_four'].mean())),
                'absolute_nll_gain': gain, 'excess_nll_reduction': reduction,
                'coded_relative_ppl_increase': relative, 'coded_minus_partition_nll_ci95': ci,
                'meets_plus_10_percent_ppl': relative <= .1,
                'software_scale_gate_passed': reduction is not None and reduction >= gate['excess_nll_reduction_min']
                    and gain >= gate['absolute_nll_gain_min'] and relative <= gate['relative_ppl_increase_max']})
    identities = [(r['model'], r['dataset']) for r in rows]
    expected = {(m, d) for m in ('opt-125m', 'opt-350m')
                for d in ('wikitext_validation', 'c4_historical_development')}
    return {'rows': rows, 'larger_model_software_pilot_eligible': len(identities) == len(set(identities))
              and set(identities) == expected and all(r['software_scale_gate_passed'] for r in rows),
            'novel_algorithm_established': False, 'physical_cost_measured': False,
            'scope': 'One seed, historical development data, FC2 only; no publication or speedup claim'}


@torch.no_grad()
def run():
    launch_path, dest = HERE / 'whole_launch.json', HERE / 'whole_result.json'
    launch = json.loads(launch_path.read_text())
    for relative, sha in {**launch['source_sha256'], **launch['asset_sha256']}.items():
        if digest(ROOT / relative) != sha:
            raise ValueError(f'Frozen dependency changed: {relative}')
    endpoint_dir = CACHE / 'routing_whole_screen'
    if dest.exists() or endpoint_dir.exists():
        raise RuntimeError('Preserve earlier attempt')
    endpoint_dir.mkdir(parents=True)
    local = json.loads((HERE / 'codes_result.json').read_text())
    local_records = {(r['model'], r['block']): r for r in local['records']}
    tokens = torch.load(ROOT / launch['token_path'], map_location='cpu', weights_only=True)
    for key, value in tokens.items():
        assert digest_tensor(value) == launch['token_sha256'][key]
    torch.set_num_threads(4)
    torch.manual_seed(421)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    start = time.perf_counter()
    result = {'started_utc': now(), 'status': 'running', 'launch_sha256': digest(launch_path),
              'development_only': True, 'records': [], 'gradient_updates': 0,
              'gpu': torch.cuda.get_device_name(), 'torch_version': torch.__version__}
    dump(dest, result)
    try:
        for model_name in launch['models']:
            record = {'model': model_name, 'methods': {}}
            result['records'].append(record)
            meta = json.loads((ROOT / launch['moment_manifests'][model_name]).read_text())
            all_h = (torch.load(ROOT / meta['moment_path'], map_location='cpu', weights_only=True)['h']
                     if model_name == 'opt-125m' else None)
            for method in METHODS:
                model = OPTForCausalLM.from_pretrained(CACHE / model_name, local_files_only=True,
                           torch_dtype=torch.float16, attn_implementation='eager').eval().cuda()
                model.config.use_cache = False
                method_record = {'layers': [], 'evaluation': {}}
                record['methods'][method] = method_record
                begin = time.perf_counter()
                if method != 'dense':
                    for index, block in enumerate(model.model.decoder.layers):
                        w = block.fc2.weight.detach().clone()
                        h = (all_h[f'{index}.fc2'].cuda() if all_h is not None else
                             torch.load(ROOT / meta['layers'][index]['moment_path'], map_location='cpu',
                                        weights_only=True)['h']['fc2'].cuda())
                        layer_start = time.perf_counter()
                        local_record = local_records.get((model_name, index))
                        if local_record is not None:
                            assert digest_tensor(h) == local_record['calibration_h_sha256']
                            saved = torch.load(ROOT / local_record['endpoint'], map_location='cpu', weights_only=True)
                            endpoint = saved['partition_reused' if method == 'partition' else method]
                            endpoint = {k: v.cuda() for k, v in endpoint.items()}
                            reused = True
                        elif method == 'partition':
                            costs = conditional_costs(w, h)
                            mask, detail = choose_support(costs, 'partition')
                            fitted = row_ls_dual(w, h, mask, eta=.01, batch_rows=4)
                            endpoint = {'weight': fitted, 'keep': mask}
                            del costs, mask, fitted
                            reused = False
                        else:
                            pairs, codes, detail = choose_codes(w, h, direction_count=4)
                            fitted, coefficients, fit_detail = fit_codes(w, h, pairs, codes, eta=.01, batch_rows=4)
                            endpoint = {'weight': fitted, 'coefficients': coefficients, 'pairs': pairs, 'codes': codes}
                            del fitted, coefficients, pairs, codes
                            reused = False
                        if method == 'partition':
                            block.fc2.weight.data.copy_(endpoint['weight'])
                        else:
                            block.fc2 = CodedLinear(endpoint['coefficients'], endpoint['pairs'], endpoint['codes'], block.fc2.bias)
                        path = endpoint_dir / f'{model_name}_{method}_layer{index}.pt'
                        torch.save({k: v.cpu() for k, v in endpoint.items()}, path)
                        method_record['layers'].append({'block': index, 'reused_without_refit': reused,
                            'calibration_h_sha256': digest_tensor(h), 'seconds': time.perf_counter()-layer_start,
                            'endpoint': str(path.relative_to(ROOT)), 'endpoint_sha256': digest(path)})
                        del w, h, endpoint
                        print('LAYER', model_name, method, index, flush=True)
                        dump(dest, result)
                torch.cuda.synchronize()
                method_record['preparation_seconds'] = time.perf_counter()-begin
                for key, value in tokens.items():
                    method_record['evaluation'][key] = evaluate(model, value, 2048, max_windows=16)
                    print('RESULT', model_name, method, key, method_record['evaluation'][key]['ppl'], flush=True)
                    dump(dest, result)
                del model
                torch.cuda.empty_cache()
            del all_h
        result['decision'] = summarize(result['records'], launch['gate'])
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
