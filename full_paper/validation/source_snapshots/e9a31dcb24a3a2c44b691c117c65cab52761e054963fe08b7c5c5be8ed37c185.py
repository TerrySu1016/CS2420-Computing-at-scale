"""Finite, frozen fixed-format residual-routing development comparison."""
import argparse
import json
import math
import os
from pathlib import Path
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import torch
from transformers import OPTForCausalLM
from ccpack.residual_routes import refine_routes
from validation.novelty_reopen.run_row_exception_screen import held_moments, nmse
from validation.provenance import snapshot
from validation.routing_graph.run_codes import measure_rounded
from validation.routing_graph.run_screen import HERE, PROBES, digest, dump, now
from validation.run_opt import CACHE, digest_tensor

METHODS = ('directions', 'routes', 'joint')


def freeze():
    path = HERE / 'residual_routes_launch.json'
    if path.exists():
        raise RuntimeError('Preserve existing launch')
    parent = json.loads((HERE/'conditional_launch.json').read_text())
    result = json.loads((HERE/'conditional_result.json').read_text())
    assert result['status'] == 'completed'
    assets = dict(parent['asset_sha256'])
    for name in ('conditional_launch.json', 'conditional_result.json'):
        assets[str((HERE/name).relative_to(ROOT))] = digest(HERE/name)
    for row in result['records']:
        assets[row['endpoint']] = row['endpoint_sha256']
    for relative, sha in assets.items():
        assert digest(ROOT/relative) == sha, relative
    sources = [Path(__file__), HERE/'RESIDUAL_ROUTES_PROTOCOL.md', HERE/'run_codes.py',
        HERE/'run_screen.py', ROOT/'ccpack/residual_routes.py', ROOT/'ccpack/collision_codes.py',
        ROOT/'tests/test_residual_routes.py', ROOT/'validation/provenance.py',
        ROOT/'validation/novelty_reopen/run_row_exception_screen.py', ROOT/'validation/run_opt.py']
    dump(path, {'created_utc': now(), 'source_sha256': snapshot(sources),
        'asset_sha256': assets, 'moment_manifests': parent['moment_manifests'],
        'development_manifest': parent['development_manifest'], 'probes': PROBES,
        'methods': METHODS, 'sweeps': 2, 'shortlist': 2, 'eta': .01, 'batch_rows': 4,
        'gate': {'geomean_ratio_max_each_model': .90, 'ratio_max_each_layer': 1.02},
        'development_only': True, 'recovery_gradient_updates': 0, 'inference_format_changed': False})
    print('FROZEN', digest(path), flush=True)


def decide(records, gate):
    expected = {(m, i) for m, ids in PROBES.items() for i in ids}
    identities = [(r['model'], r['block']) for r in records]
    if len(set(identities)) != len(identities):
        raise ValueError('Duplicate probe')
    by_method = {m: [] for m in METHODS}
    for record in records:
        fits = {f['method']: f for f in record['fits']}
        if len(fits) != len(record['fits']) or set(fits) != {'base', 'local_conditional', *METHODS}:
            raise ValueError('Missing or duplicate method')
        baseline = min(fits[c]['rounded_forward']['nmse'] for c in ('base', 'local_conditional'))
        for method in METHODS:
            ratio = fits[method]['rounded_forward']['nmse']/baseline
            if not math.isfinite(ratio) or ratio <= 0:
                raise ValueError('Invalid primary ratio')
            by_method[method].append({'model': record['model'], 'block': record['block'],
                                     'rounded_nmse_ratio': ratio})
    decisions = {}
    for method, rows in by_method.items():
        means = {}
        for model in PROBES:
            values = [r['rounded_nmse_ratio'] for r in rows if r['model'] == model]
            if values:
                means[model] = math.exp(sum(map(math.log, values))/len(values))
        eligible = (set(identities) == expected and set(means) == set(PROBES)
            and all(v <= gate['geomean_ratio_max_each_model'] for v in means.values())
            and all(r['rounded_nmse_ratio'] <= gate['ratio_max_each_layer'] for r in rows))
        decisions[method] = {'eligible': eligible, 'geomean_ratio': means, 'rows': rows}
    eligible = sorted((m for m in METHODS if decisions[m]['eligible']),
                      key=lambda m: (max(decisions[m]['geomean_ratio'].values()), m))
    return {'methods': decisions, 'eligible_methods': eligible,
            'selected_method': eligible[0] if eligible else None,
            'novelty_established': False, 'whole_model_quality_established': False}


@torch.no_grad()
def run():
    launch_path = HERE/'residual_routes_launch.json'
    launch = json.loads(launch_path.read_text())
    for relative, sha in {**launch['source_sha256'], **launch['asset_sha256']}.items():
        if digest(ROOT/relative) != sha:
            raise ValueError(f'Frozen dependency changed: {relative}')
    dest = HERE/'residual_routes_result.json'
    endpoint_dir = Path(os.environ['LOCALAPPDATA'])/'cc-research-cache/20261122-residual-routes'
    if dest.exists() or endpoint_dir.exists():
        raise RuntimeError('Preserve previous attempt')
    endpoint_dir.mkdir(parents=True)
    parent = json.loads((HERE/'codes_result.json').read_text())
    local = json.loads((HERE/'conditional_result.json').read_text())
    parent = {(r['model'], r['block']): r for r in parent['records']}
    local = {(r['model'], r['block']): r for r in local['records']}
    torch.set_num_threads(4)
    torch.manual_seed(925)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    started = time.perf_counter()
    result = {'status': 'running', 'started_utc': now(), 'launch_sha256': digest(launch_path),
        'gpu': torch.cuda.get_device_name(), 'records': [], 'new_ppl_evaluations': 0,
        'torch_version': torch.__version__, 'development_only': True}
    dump(dest, result)
    try:
        held = launch['development_manifest']
        all_tokens = torch.load(ROOT/held['token_path'], map_location='cpu', weights_only=True)
        assert digest_tensor(all_tokens) == held['token_sha256']
        tokens = all_tokens[:8]
        result['development_token_sha256'] = digest_tensor(tokens)
        for model_name, indices in PROBES.items():
            model = OPTForCausalLM.from_pretrained(CACHE/model_name, local_files_only=True,
                torch_dtype=torch.float16, attn_implementation='eager').eval().cuda()
            model.config.use_cache = False
            val_h, _ = held_moments(model, indices, tokens)
            meta = json.loads((ROOT/launch['moment_manifests'][model_name]).read_text())
            all_h = (torch.load(ROOT/meta['moment_path'], map_location='cpu', weights_only=True)['h']
                     if model_name == 'opt-125m' else None)
            records, endpoints = {}, {}
            for index in indices:
                p, q = parent[model_name, index], local[model_name, index]
                w = model.model.decoder.layers[index].fc2.weight.detach().clone()
                h = (all_h[f'{index}.fc2'].cuda() if all_h is not None else
                     torch.load(ROOT/meta['layers'][index]['moment_path'],
                                map_location='cpu', weights_only=True)['h']['fc2'].cuda())
                assert digest_tensor(h) == p['calibration_h_sha256']
                assert digest_tensor(val_h[index]) == p['development_h_sha256']
                base = torch.load(ROOT/p['endpoint'], map_location='cpu', weights_only=True)['sum_difference_four']
                previous = torch.load(ROOT/q['endpoint'], map_location='cpu', weights_only=True)
                base = {k: v.cuda() for k, v in base.items()}
                previous = {k: v.cuda() for k, v in previous.items()}
                record = {'model': model_name, 'block': index, 'fits': [],
                    'weight_sha256': digest_tensor(w), 'calibration_h_sha256': digest_tensor(h),
                    'development_h_sha256': digest_tensor(val_h[index]),
                    'base_endpoint_sha256': p['endpoint_sha256'],
                    'local_endpoint_sha256': q['endpoint_sha256']}
                records[index] = record
                result['records'].append(record)
                endpoints[index] = {}
                for name, endpoint in (('base', base), ('local_conditional', previous)):
                    record['fits'].append({'method': name, 'reused_without_refit': True,
                        'calibration': nmse(w, endpoint['weight'], h),
                        'development': nmse(w, endpoint['weight'], val_h[index])})
                    endpoints[index][name] = {k: v.cpu() for k, v in endpoint.items()}
                for method in METHODS:
                    begin = time.perf_counter()
                    print('START', model_name, index, method, flush=True)
                    endpoint, detail = refine_routes(w, h, base, mode=method,
                        sweeps=launch['sweeps'], shortlist=launch['shortlist'], eta=launch['eta'],
                        batch_rows=launch['batch_rows'])
                    torch.cuda.synchronize()
                    cpu = {k: v.cpu() for k, v in endpoint.items()}
                    path = endpoint_dir/f'{model_name}-{index}-{method}.pt'
                    torch.save(cpu, path)
                    fit = {'method': method, 'seconds': time.perf_counter()-begin,
                        'detail': detail, 'endpoint': str(path), 'endpoint_sha256': digest(path),
                        'calibration': nmse(w, endpoint['weight'], h),
                        'development': nmse(w, endpoint['weight'], val_h[index])}
                    record['fits'].append(fit)
                    endpoints[index][method] = cpu
                    print('RESULT', model_name, index, method,
                          fit['development']['nmse']/record['fits'][0]['development']['nmse'],
                          'seconds', fit['seconds'], flush=True)
                    dump(dest, result)
                del endpoint, base, previous, w, h
            measure_rounded(model, tokens, records, endpoints)
            for index, record in records.items():
                originals = {'base': next(f for f in parent[model_name, index]['fits']
                                         if f['method'] == 'sum_difference_four'),
                             'local_conditional': next(f for f in local[model_name, index]['fits']
                                                      if f['method'] == 'conditional')}
                for fit in record['fits'][:2]:
                    assert math.isclose(fit['rounded_forward']['nmse'],
                        originals[fit['method']]['rounded_forward']['nmse'], rel_tol=1e-5, abs_tol=1e-10)
            dump(dest, result)
            del model, val_h, all_h, endpoints
            torch.cuda.empty_cache()
        result['decision'] = decide(result['records'], launch['gate'])
        result['status'] = 'completed'
    except BaseException:
        result.update(status='failed', error=traceback.format_exc())
        raise
    finally:
        result.update(finished_utc=now(), seconds=time.perf_counter()-started)
        dump(dest, result)
    print('DECISION', json.dumps(result['decision']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('freeze', 'run'))
    args = parser.parse_args()
    freeze() if args.action == 'freeze' else run()
