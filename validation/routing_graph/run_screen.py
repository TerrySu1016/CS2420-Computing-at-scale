"""Freeze and execute the six-layer calibrated-routing development screen."""
import argparse
from datetime import datetime, timezone
import hashlib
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

from ccpack.dual_ls import row_ls_dual
from ccpack.routing_graph import banks, choose_support, compile_routes, conditional_costs
from validation.novelty_reopen.run_row_exception_screen import held_moments, nmse
from validation.provenance import snapshot
from validation.run_opt import CACHE, digest_tensor

HERE = Path(__file__).resolve().parent
PROBES = {'opt-125m': [0, 5, 11], 'opt-350m': [0, 11, 23]}
METHODS = ('partition', 'ring', 'unrestricted')


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(path):
    sha = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            sha.update(chunk)
    return sha.hexdigest()


def dump(path, data):
    path.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')


def freeze():
    path = HERE / 'launch.json'
    if path.exists():
        raise RuntimeError('Preserve existing launch')
    parent_path = ROOT / 'validation/novelty_reopen/row_exception_launch.json'
    parent = json.loads(parent_path.read_text())
    for relative, sha in parent['asset_sha256'].items():
        if digest(ROOT / relative) != sha:
            raise RuntimeError(f'Parent asset has changed: {relative}')
    sources = [Path(__file__), HERE / 'PROTOCOL.md', ROOT / 'ccpack/routing_graph.py',
               ROOT / 'ccpack/dual_ls.py', ROOT / 'tests/test_routing_graph.py',
               ROOT / 'validation/novelty_reopen/run_row_exception_screen.py',
               ROOT / 'validation/run_opt.py', ROOT / 'validation/provenance.py']
    launch = {'created_utc': now(), 'development_only': True,
              'parent_launch_sha256': digest(parent_path),
              'asset_sha256': parent['asset_sha256'],
              'moment_manifests': parent['moment_manifests'],
              'development_manifest': parent['development_manifest'],
              'development_documents': 8, 'source_sha256': snapshot(sources),
              'probes': PROBES, 'methods': METHODS, 'graph_banks': banks(),
              'gate': {'geomean_nmse_ratio_max_each_model': .80,
                       'nmse_ratio_max_each_probe': 1.05},
              'retained_fraction': .5, 'eta': .01, 'ls_batch_rows': 4,
              'gradient_updates': 0, 'main_confirmation_data_used': False}
    dump(path, launch)
    print('FROZEN', digest(path), flush=True)


def decide(records, gate):
    expected = {(model, layer) for model, layers in PROBES.items() for layer in layers}
    identities = [(r['model'], r['block']) for r in records]
    if len(set(identities)) != len(identities):
        raise ValueError('Duplicate probe')
    ratios, rows = {}, []
    for record in records:
        fits = {f['method']: f for f in record['fits']}
        if set(fits) != set(METHODS):
            raise ValueError('Incomplete method comparison')
        base = fits['partition']['development']['nmse']
        ratio = fits['ring']['development']['nmse'] / base
        if not math.isfinite(ratio) or ratio <= 0:
            raise ValueError('Invalid NMSE ratio')
        rows.append({'model': record['model'], 'block': record['block'],
                     'ring_over_partition': ratio,
                     'unrestricted_over_partition': fits['unrestricted']['development']['nmse'] / base,
                     'routing_audit_passed': all(fits[m]['routing_audit']['passed']
                                                 for m in ('partition', 'ring'))})
    for model in PROBES:
        values = [r['ring_over_partition'] for r in rows if r['model'] == model]
        if values:
            ratios[model] = math.exp(sum(map(math.log, values)) / len(values))
    passed = (set(identities) == expected and all(r['routing_audit_passed'] for r in rows)
              and all(v <= gate['geomean_nmse_ratio_max_each_model'] for v in ratios.values())
              and all(r['ring_over_partition'] <= gate['nmse_ratio_max_each_probe'] for r in rows))
    return {'promote_to_whole_model_pilot': passed, 'geomean_ratios': ratios,
            'rows': rows, 'scope': 'Historical development layer probes; no PPL or physical cost claim'}


@torch.no_grad()
def run():
    launch_path = HERE / 'launch.json'
    launch = json.loads(launch_path.read_text())
    for relative, sha in {**launch['source_sha256'], **launch['asset_sha256']}.items():
        if digest(ROOT / relative) != sha:
            raise RuntimeError(f'Frozen dependency changed: {relative}')
    dest, endpoint_dir = HERE / 'result.json', CACHE / 'routing_graph_screen'
    if dest.exists() or endpoint_dir.exists():
        raise RuntimeError('Preserve prior results and endpoints')
    endpoint_dir.mkdir(parents=True)
    torch.set_num_threads(4)
    torch.manual_seed(421)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    start = time.perf_counter()
    result = {'started_utc': now(), 'status': 'running', 'launch_sha256': digest(launch_path),
              'development_only': True, 'gradient_updates': 0, 'new_ppl_evaluations': 0,
              'hardware_cost_measured': False, 'records': [],
              'gpu': torch.cuda.get_device_name(), 'torch_version': torch.__version__}
    dump(dest, result)
    try:
        held = launch['development_manifest']
        all_tokens = torch.load(ROOT / held['token_path'], map_location='cpu', weights_only=True)
        assert digest_tensor(all_tokens) == held['token_sha256']
        tokens = all_tokens[:8]
        result['development_token_sha256'] = digest_tensor(tokens)
        for model_name, indices in PROBES.items():
            model = OPTForCausalLM.from_pretrained(CACHE / model_name, local_files_only=True,
                       torch_dtype=torch.float16, attn_implementation='eager').eval().cuda()
            model.config.use_cache = False
            val_h, counts = held_moments(model, indices, tokens)
            meta = json.loads((ROOT / launch['moment_manifests'][model_name]).read_text())
            all_h = (torch.load(ROOT / meta['moment_path'], map_location='cpu', weights_only=True)['h']
                     if model_name == 'opt-125m' else None)
            for index in indices:
                torch.cuda.reset_peak_memory_stats()
                w = model.model.decoder.layers[index].fc2.weight.detach().clone()
                if all_h is not None:
                    h = all_h[f'{index}.fc2'].cuda()
                else:
                    h = torch.load(ROOT / meta['layers'][index]['moment_path'],
                                   map_location='cpu', weights_only=True)['h']['fc2'].cuda()
                torch.cuda.synchronize()
                cost_start = time.perf_counter()
                costs = conditional_costs(w, h, eta=launch['eta'])
                torch.cuda.synchronize()
                record = {'model': model_name, 'block': index, 'shape': list(w.shape),
                          'weight_sha256': digest_tensor(w), 'calibration_h_sha256': digest_tensor(h),
                          'development_h_sha256': digest_tensor(val_h[index]),
                          'development_input_rows': counts[index], 'fits': [],
                          'conditional_cost_seconds': time.perf_counter() - cost_start}
                result['records'].append(record)
                saved = {'weight_sha256': record['weight_sha256'], 'fits': {}}
                for method in METHODS:
                    torch.cuda.synchronize()
                    choose_start = time.perf_counter()
                    keep, info = choose_support(costs, method)
                    torch.cuda.synchronize()
                    choose_seconds = time.perf_counter() - choose_start
                    print('FITTING', model_name, index, method, flush=True)
                    fit_start = time.perf_counter()
                    fitted, detail = row_ls_dual(w, h, keep, eta=launch['eta'],
                                                batch_rows=launch['ls_batch_rows'], return_diagnostics=True)
                    torch.cuda.synchronize()
                    fit_seconds = time.perf_counter() - fit_start
                    assert torch.all(keep.reshape(len(w), -1, 8).sum(-1) == 4)
                    assert torch.all(fitted[~keep] == 0)
                    audit = None
                    if method != 'unrestricted':
                        columns, selectors = compile_routes(keep, method, info['graph_ids'])
                        columns = columns.cuda()
                        # Random arithmetic check, independent of the selection cost.
                        x = torch.randn(3, w.shape[1], device=w.device)
                        packed = fitted.float().gather(1, columns)
                        physical = (x[:, columns] * packed).sum(-1)
                        reference = x @ fitted.float().T
                        torch.testing.assert_close(physical, reference, rtol=1e-4, atol=1e-4)
                        audit = {'passed': True, 'max_abs_error': float((physical-reference).abs().max()),
                                 'selectors_sha256': digest_tensor(selectors)}
                    fit = {'method': method, 'selection_seconds': choose_seconds,
                           'ls_seconds': fit_seconds, 'diagnostics': detail,
                           'proxy_cost_sum': info['proxy_cost_sum'], 'routing_audit': audit,
                           'mask_sha256': digest_tensor(keep), 'weight_sha256': digest_tensor(fitted),
                           'calibration': nmse(w, fitted, h), 'development': nmse(w, fitted, val_h[index])}
                    record['fits'].append(fit)
                    saved['fits'][method] = {'weight': fitted.cpu(), 'keep': keep.cpu(), 'selection': info}
                    dump(dest, result)
                    print('RESULT', model_name, index, method, fit['development']['nmse'],
                          'LS_SECONDS', fit_seconds, flush=True)
                endpoint = endpoint_dir / f'{model_name}_block{index}.pt'
                torch.save(saved, endpoint)
                record['endpoint'] = str(endpoint.relative_to(ROOT))
                record['endpoint_sha256'] = digest(endpoint)
                record['peak_allocated_bytes'] = torch.cuda.max_memory_allocated()
                dump(dest, result)
                del costs, h, w, fitted, keep, saved
            del model, val_h, all_h
            torch.cuda.empty_cache()
        result['decision'] = decide(result['records'], launch['gate'])
        result['status'] = 'completed'
    except BaseException:
        result['status'] = 'failed'
        result['error'] = traceback.format_exc()
        raise
    finally:
        result['finished_utc'] = now()
        result['elapsed_seconds'] = time.perf_counter() - start
        dump(dest, result)
    print('DECISION', json.dumps(result['decision']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('freeze', 'run'))
    args = parser.parse_args()
    freeze() if args.action == 'freeze' else run()
