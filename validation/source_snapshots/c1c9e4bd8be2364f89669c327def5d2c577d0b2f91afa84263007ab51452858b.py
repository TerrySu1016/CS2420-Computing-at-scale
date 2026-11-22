"""Frozen collision-code development extension with actual pre-add rounding."""
import argparse
import json
import math
from pathlib import Path
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import torch
from transformers import OPTForCausalLM

from ccpack.collision_codes import choose_codes, fit_codes, reference_forward
from validation.novelty_reopen.run_row_exception_screen import held_moments, nmse
from validation.provenance import snapshot
from validation.routing_graph.run_screen import HERE, PROBES, digest, dump, now
from validation.run_opt import CACHE, digest_tensor


def freeze():
    target = HERE / 'codes_launch.json'
    if target.exists():
        raise RuntimeError('Preserve existing launch')
    parent_launch = json.loads((HERE / 'launch.json').read_text())
    parent = json.loads((HERE / 'result.json').read_text())
    if parent['status'] != 'completed':
        raise ValueError('Finish the parent comparison first')
    source_files = [Path(__file__), HERE / 'CODE_PROTOCOL.md', ROOT / 'ccpack/collision_codes.py',
                    ROOT / 'tests/test_collision_codes.py', HERE / 'run_screen.py',
                    ROOT / 'validation/novelty_reopen/run_row_exception_screen.py',
                    ROOT / 'validation/run_opt.py', ROOT / 'validation/provenance.py']
    assets = dict(parent_launch['asset_sha256'])
    assets['validation/routing_graph/launch.json'] = digest(HERE / 'launch.json')
    assets['validation/routing_graph/result.json'] = digest(HERE / 'result.json')
    for record in parent['records']:
        assets[record['endpoint']] = record['endpoint_sha256']
    for relative, sha in assets.items():
        if digest(ROOT / relative) != sha:
            raise ValueError(f'Parent dependency changed: {relative}')
    launch = {'created_utc': now(), 'development_only': True,
              'source_sha256': snapshot(source_files), 'asset_sha256': assets,
              'moment_manifests': parent_launch['moment_manifests'],
              'development_manifest': parent_launch['development_manifest'],
              'probes': PROBES, 'eta': .01, 'batch_rows': 4,
              'methods': ['axis_two', 'sum_difference_four', 'partition_reused'],
              'gate': {'geomean_ratio_max_each_model': .80, 'ratio_max_each_layer': 1.05},
              'main_confirmation_data_used': False, 'gradient_updates': 0}
    dump(target, launch)
    print('FROZEN', digest(target), flush=True)


def decide(records, gate):
    expected = {(m, i) for m, ids in PROBES.items() for i in ids}
    identities = [(r['model'], r['block']) for r in records]
    if len(set(identities)) != len(identities):
        raise ValueError('Duplicate probe')
    rows = []
    for record in records:
        fits = {f['method']: f for f in record['fits']}
        if set(fits) != {'axis_two', 'sum_difference_four', 'partition_reused'}:
            raise ValueError('Incomplete controls')
        row = {'model': record['model'], 'block': record['block']}
        for key in ('development', 'rounded_forward'):
            baseline = min(fits[m][key]['nmse'] for m in ('axis_two', 'partition_reused'))
            ratio = fits['sum_difference_four'][key]['nmse'] / baseline
            if not math.isfinite(ratio) or ratio <= 0:
                raise ValueError('Invalid ratio')
            row[key + '_ratio'] = ratio
        rows.append(row)
    means = {}
    for key in ('development', 'rounded_forward'):
        means[key] = {}
        for model in PROBES:
            ratios = [r[key + '_ratio'] for r in rows if r['model'] == model]
            if ratios:
                means[key][model] = math.exp(sum(map(math.log, ratios)) / len(ratios))
    passed = (set(identities) == expected
              and all(v <= gate['geomean_ratio_max_each_model'] for d in means.values() for v in d.values())
              and all(r[k + '_ratio'] <= gate['ratio_max_each_layer']
                      for r in rows for k in means))
    return {'promote_to_whole_model_pilot': passed, 'geomean_ratios': means, 'rows': rows,
            'scope': 'Development layer reconstruction, matched MAC coefficients; unequal frontend cost; novelty unverified'}


@torch.no_grad()
def measure_rounded(model, tokens, record_by_layer, endpoints):
    totals, handles = {}, []
    for index, record in record_by_layer.items():
        w = model.model.decoder.layers[index].fc2.weight.detach().float()
        local = {name: {k: v.cuda() if isinstance(v, torch.Tensor) else v for k, v in data.items()}
                 for name, data in endpoints[index].items()}
        totals[index] = {method: {'error': 0., 'energy': 0., 'input_rows': 0} for method in local}
        def hook(_module, args, _output, index=index, weight=w, data=local):
            x = args[0].reshape(-1, args[0].shape[-1]).float()
            target = x @ weight.T
            energy = float(target.square().sum())
            for name, endpoint in data.items():
                if name == 'partition_reused':
                    predicted = x @ endpoint['weight'].float().T
                else:
                    predicted = reference_forward(x, endpoint['coefficients'], endpoint['pairs'],
                                                  endpoint['codes'], round_preadds=True)
                entry = totals[index][name]
                entry['error'] += float((predicted-target).square().sum())
                entry['energy'] += energy
                entry['input_rows'] += len(x)
        handles.append(model.model.decoder.layers[index].fc2.register_forward_hook(hook))
    try:
        for position, ids in enumerate(tokens):
            model.model.decoder(ids[None].cuda(), use_cache=False)
            print('ROUNDED FORWARD', model.config._name_or_path, position+1, flush=True)
    finally:
        for handle in handles:
            handle.remove()
    for index, record in record_by_layer.items():
        for fit in record['fits']:
            stats = totals[index][fit['method']]
            stats['nmse'] = stats['error'] / stats['energy']
            fit['rounded_forward'] = stats


@torch.no_grad()
def run():
    launch_path = HERE / 'codes_launch.json'
    launch = json.loads(launch_path.read_text())
    for relative, sha in {**launch['source_sha256'], **launch['asset_sha256']}.items():
        if digest(ROOT / relative) != sha:
            raise ValueError(f'Frozen dependency changed: {relative}')
    dest, endpoint_dir = HERE / 'codes_result.json', CACHE / 'collision_codes_screen'
    if dest.exists() or endpoint_dir.exists():
        raise RuntimeError('Preserve prior attempts')
    endpoint_dir.mkdir(parents=True)
    parent = json.loads((HERE / 'result.json').read_text())
    controls = {(r['model'], r['block']): r for r in parent['records']}
    torch.set_num_threads(4)
    torch.manual_seed(421)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    start = time.perf_counter()
    result = {'started_utc': now(), 'status': 'running', 'launch_sha256': digest(launch_path),
              'development_only': True, 'gradient_updates': 0, 'new_ppl_evaluations': 0,
              'hardware_cost_measured': False, 'records': [], 'gpu': torch.cuda.get_device_name()}
    dump(dest, result)
    try:
        held = launch['development_manifest']
        all_tokens = torch.load(ROOT / held['token_path'], map_location='cpu', weights_only=True)
        assert digest_tensor(all_tokens) == held['token_sha256']
        tokens = all_tokens[:8]
        for model_name, indices in PROBES.items():
            model = OPTForCausalLM.from_pretrained(CACHE / model_name, local_files_only=True,
                       torch_dtype=torch.float16, attn_implementation='eager').eval().cuda()
            model.config.use_cache = False
            val_h, counts = held_moments(model, indices, tokens)
            meta = json.loads((ROOT / launch['moment_manifests'][model_name]).read_text())
            all_h = (torch.load(ROOT / meta['moment_path'], map_location='cpu', weights_only=True)['h']
                     if model_name == 'opt-125m' else None)
            records, endpoints = {}, {}
            for index in indices:
                w = model.model.decoder.layers[index].fc2.weight.detach().clone()
                h = (all_h[f'{index}.fc2'].cuda() if all_h is not None else
                     torch.load(ROOT / meta['layers'][index]['moment_path'], map_location='cpu',
                                weights_only=True)['h']['fc2'].cuda())
                parent_record = controls[(model_name, index)]
                for value, key in ((w, 'weight_sha256'), (h, 'calibration_h_sha256'),
                                   (val_h[index], 'development_h_sha256')):
                    assert digest_tensor(value) == parent_record[key], key
                record = {'model': model_name, 'block': index, 'shape': list(w.shape), 'fits': [],
                          'parent_endpoint_sha256': parent_record['endpoint_sha256'],
                          'calibration_h_sha256': digest_tensor(h),
                          'development_h_sha256': digest_tensor(val_h[index])}
                result['records'].append(record)
                records[index] = record
                endpoints[index] = {}
                for method, count in [('axis_two', 2), ('sum_difference_four', 4)]:
                    torch.cuda.synchronize()
                    begin = time.perf_counter()
                    pairs, codes, search_detail = choose_codes(w, h, count, eta=launch['eta'])
                    torch.cuda.synchronize()
                    choose_seconds = time.perf_counter()-begin
                    print('FITTING', model_name, index, method, flush=True)
                    begin = time.perf_counter()
                    fitted, coefficients, detail = fit_codes(w, h, pairs, codes, eta=launch['eta'],
                                                             batch_rows=launch['batch_rows'])
                    torch.cuda.synchronize()
                    fit = {'method': method, 'selection_seconds': choose_seconds,
                           'ls_seconds': time.perf_counter()-begin, 'diagnostics': detail,
                           'proxy_cost_sum': search_detail['proxy_cost_sum'],
                           'effective_weight_sha256': digest_tensor(fitted),
                           'coefficient_sha256': digest_tensor(coefficients), 'code_sha256': digest_tensor(codes),
                           'calibration': nmse(w, fitted, h), 'development': nmse(w, fitted, val_h[index])}
                    record['fits'].append(fit)
                    endpoints[index][method] = {'weight': fitted.cpu(), 'coefficients': coefficients.cpu(),
                                                'pairs': pairs.cpu(), 'codes': codes.cpu()}
                    print('RESULT', model_name, index, method, fit['development']['nmse'], flush=True)
                    dump(dest, result)
                old_endpoint = torch.load(ROOT / parent_record['endpoint'], map_location='cpu', weights_only=True)
                prior = next(f for f in parent_record['fits'] if f['method'] == 'partition')
                endpoints[index]['partition_reused'] = {'weight': old_endpoint['fits']['partition']['weight']}
                record['fits'].append({'method': 'partition_reused', 'calibration': prior['calibration'],
                                       'development': prior['development'], 'reused_without_refit': True})
                path = endpoint_dir / f'{model_name}_block{index}.pt'
                torch.save(endpoints[index], path)
                record['endpoint'] = str(path.relative_to(ROOT))
                record['endpoint_sha256'] = digest(path)
                dump(dest, result)
            measure_rounded(model, tokens, records, endpoints)
            dump(dest, result)
            del model, val_h, all_h, endpoints, w, h, fitted, coefficients
            torch.cuda.empty_cache()
        result['decision'] = decide(result['records'], launch['gate'])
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
