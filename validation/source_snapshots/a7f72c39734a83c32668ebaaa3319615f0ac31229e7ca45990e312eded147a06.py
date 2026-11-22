"""Resource-constrained and same-format ablation development screen."""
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
from ccpack.budgeted_collision import choose_budget_codes
from ccpack.collision_codes import fit_codes
from validation.novelty_reopen.run_row_exception_screen import nmse
from validation.provenance import snapshot
from validation.routing_graph.run_codes import measure_rounded
from validation.routing_graph.run_screen import HERE, PROBES, digest, dump, now
from validation.run_opt import CACHE, digest_tensor


def freeze():
    target = HERE / 'budget_launch.json'
    if target.exists():
        raise RuntimeError('Preserve existing launch')
    parent = json.loads((HERE / 'codes_launch.json').read_text())
    results = json.loads((HERE / 'codes_result.json').read_text())
    if results['status'] != 'completed':
        raise ValueError('Parent screen must finish first')
    assets = dict(parent['asset_sha256'])
    for name in ('codes_launch.json', 'codes_result.json'):
        assets[str((HERE / name).relative_to(ROOT))] = digest(HERE / name)
    for relative, sha in assets.items():
        assert digest(ROOT / relative) == sha
    sources = [Path(__file__), HERE / 'BUDGET_PROTOCOL.md', HERE / 'run_codes.py', HERE / 'run_screen.py',
               ROOT / 'ccpack/budgeted_collision.py', ROOT / 'ccpack/collision_codes.py',
               ROOT / 'tests/test_budgeted_collision.py', ROOT / 'validation/provenance.py',
               ROOT / 'validation/run_opt.py', ROOT / 'validation/novelty_reopen/run_row_exception_screen.py']
    dump(target, {'created_utc': now(), 'development_only': True, 'asset_sha256': assets,
        'source_sha256': snapshot(sources), 'moment_manifests': parent['moment_manifests'],
        'development_manifest': parent['development_manifest'], 'probes': PROBES,
        'modes': ['joint', 'pair_first', 'fixed'], 'rich_pairs': 2, 'eta': .01,
        'batch_rows': 4, 'gate': {'quality_geomean_max': .8, 'algorithm_geomean_max': .95,
                               'every_layer_max': 1.05}, 'main_confirmation_data_used': False})
    print('FROZEN', digest(target), flush=True)


def decide(records, parent_records, gate):
    rows = []
    for r in records:
        fits = {f['method']: f['rounded_forward']['nmse'] for f in r['fits']}
        if set(fits) != {'joint', 'pair_first', 'fixed'}:
            raise ValueError('Missing same-format control')
        parent = next(p for p in parent_records if (p['model'], p['block']) == (r['model'], r['block']))
        base = min(f['rounded_forward']['nmse'] for f in parent['fits'] if f['method'] != 'sum_difference_four')
        rows.append({'model': r['model'], 'block': r['block'],
                     'quality_ratio': fits['joint'] / base,
                     'algorithm_ratio': fits['joint'] / min(fits['pair_first'], fits['fixed'])})
    identities = [(r['model'], r['block']) for r in rows]
    expected = {(m, i) for m, indices in PROBES.items() for i in indices}
    if len(set(identities)) != len(identities):
        raise ValueError('Duplicate probe')
    means = {key: {m: math.exp(sum(math.log(r[key+'_ratio']) for r in rows if r['model'] == m) /
                    sum(r['model'] == m for r in rows)) for m in PROBES}
             for key in ('quality', 'algorithm')}
    complete = set(identities) == expected
    decisions = {key + '_gate_passed': complete and all(v <= gate[key+'_geomean_max'] for v in means[key].values())
                 and all(r[key+'_ratio'] <= gate['every_layer_max'] for r in rows)
                 for key in means}
    return {**decisions, 'rows': rows, 'geomean_ratios': means,
            'scope': 'Logical routing resource budget; pre-add physical costs and novelty unverified'}


@torch.no_grad()
def run():
    launch_path, dest = HERE / 'budget_launch.json', HERE / 'budget_result.json'
    launch = json.loads(launch_path.read_text())
    for relative, sha in {**launch['source_sha256'], **launch['asset_sha256']}.items():
        if digest(ROOT / relative) != sha:
            raise ValueError(f'Frozen dependency changed: {relative}')
    endpoint_dir = CACHE / 'budget_collision_screen'
    if dest.exists() or endpoint_dir.exists():
        raise RuntimeError('Preserve prior attempts')
    endpoint_dir.mkdir(parents=True)
    parent = json.loads((HERE / 'codes_result.json').read_text())
    torch.set_num_threads(4)
    torch.manual_seed(421)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    start = time.perf_counter()
    result = {'started_utc': now(), 'status': 'running', 'launch_sha256': digest(launch_path),
              'development_only': True, 'gradient_updates': 0, 'records': []}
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
            meta = json.loads((ROOT / launch['moment_manifests'][model_name]).read_text())
            all_h = (torch.load(ROOT / meta['moment_path'], map_location='cpu', weights_only=True)['h']
                     if model_name == 'opt-125m' else None)
            records, endpoints = {}, {}
            for index in indices:
                w = model.model.decoder.layers[index].fc2.weight.detach().clone()
                h = (all_h[f'{index}.fc2'].cuda() if all_h is not None else
                     torch.load(ROOT / meta['layers'][index]['moment_path'], map_location='cpu',
                                weights_only=True)['h']['fc2'].cuda())
                record = {'model': model_name, 'block': index, 'shape': list(w.shape), 'fits': [],
                          'weight_sha256': digest_tensor(w), 'calibration_h_sha256': digest_tensor(h)}
                result['records'].append(record)
                records[index], endpoints[index] = record, {}
                for mode in launch['modes']:
                    torch.cuda.synchronize()
                    begin = time.perf_counter()
                    pairs, codes, info = choose_budget_codes(w, h, rich_pairs=2, mode=mode, eta=.01)
                    torch.cuda.synchronize()
                    selection_seconds = time.perf_counter()-begin
                    assert torch.all(info['rich_pair_mask'].reshape(-1, 4).sum(-1) == 2)
                    assert torch.all(codes[:, ~info['rich_pair_mask']] < 2)
                    begin = time.perf_counter()
                    fitted, coefficients, detail = fit_codes(w, h, pairs, codes, eta=.01, batch_rows=4)
                    torch.cuda.synchronize()
                    record['fits'].append({'method': mode, 'selection_seconds': selection_seconds,
                        'ls_seconds': time.perf_counter()-begin, 'diagnostics': detail,
                        'proxy_cost_sum': info['proxy_cost_sum'], 'calibration': nmse(w, fitted, h),
                        'effective_weight_sha256': digest_tensor(fitted)})
                    endpoints[index][mode] = {'weight': fitted.cpu(), 'coefficients': coefficients.cpu(),
                        'pairs': pairs.cpu(), 'codes': codes.cpu(), 'rich_pair_mask': info['rich_pair_mask'].cpu()}
                    print('FITTED', model_name, index, mode, flush=True)
                    dump(dest, result)
                path = endpoint_dir / f'{model_name}_block{index}.pt'
                torch.save(endpoints[index], path)
                record['endpoint'], record['endpoint_sha256'] = str(path.relative_to(ROOT)), digest(path)
            measure_rounded(model, tokens, records, endpoints)
            for record in records.values():
                print('RESULT', json.dumps({'model': model_name, 'block': record['block'],
                    'nmse': {f['method']: f['rounded_forward']['nmse'] for f in record['fits']}}), flush=True)
            dump(dest, result)
            del model, all_h, endpoints, w, h, fitted, coefficients
            torch.cuda.empty_cache()
        result['decision'] = decide(result['records'], parent['records'], launch['gate'])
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
