"""Finite shared-third-direction screen; reuse budgeted fits exactly."""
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
from ccpack.collision_codes import fit_codes
from ccpack.polarity_codes import choose_polarity_codes
from validation.novelty_reopen.run_row_exception_screen import held_moments, nmse
from validation.provenance import snapshot
from validation.routing_graph.run_codes import measure_rounded
from validation.routing_graph.run_screen import HERE, PROBES, digest, dump, now
from validation.run_opt import CACHE, digest_tensor


def freeze():
    path = HERE / 'polarity_launch.json'
    if path.exists():
        raise RuntimeError('Preserve launch')
    parent = json.loads((HERE / 'budget_launch.json').read_text())
    results = json.loads((HERE / 'budget_result.json').read_text())
    assert results['status'] == 'completed'
    assets = dict(parent['asset_sha256'])
    for name in ('budget_launch.json', 'budget_result.json'):
        assets[str((HERE / name).relative_to(ROOT))] = digest(HERE / name)
    for row in results['records']:
        assets[row['endpoint']] = row['endpoint_sha256']
    for name, sha in assets.items():
        assert digest(ROOT / name) == sha, name
    sources = [Path(__file__), HERE / 'POLARITY_PROTOCOL.md', HERE / 'run_codes.py', HERE / 'run_screen.py',
        ROOT / 'ccpack/polarity_codes.py', ROOT / 'ccpack/collision_codes.py',
        ROOT / 'tests/test_polarity_codes.py', ROOT / 'validation/provenance.py',
        ROOT / 'validation/novelty_reopen/run_row_exception_screen.py', ROOT / 'validation/run_opt.py']
    launch = {'created_utc': now(), 'source_sha256': snapshot(sources), 'asset_sha256': assets,
        'moment_manifests': parent['moment_manifests'], 'development_manifest': parent['development_manifest'],
        'probes': PROBES, 'shared_preadds_per_eight': 4, 'selector_bits_per_row_eight': 8, 'eta': .01, 'batch_rows': 4, 'macro_batch': 8,
        'gate': {'geomean_ratio_max_each_model': .95, 'ratio_max_each_layer': 1.05},
        'development_only': True, 'gradient_updates': 0, 'inference_format_changed': True}
    dump(path, launch)
    print('FROZEN', digest(path), flush=True)


def decide(records, gate):
    expected = {(m, i) for m, indices in PROBES.items() for i in indices}
    identities = [(r['model'], r['block']) for r in records]
    if len(identities) != len(set(identities)):
        raise ValueError('Duplicate probe')
    rows, means = [], {}
    for row in records:
        fits = {f['method']: f for f in row['fits']}
        if set(fits) != {'base', 'polarity'}:
            raise ValueError('Missing paired fit')
        ratio = fits['polarity']['rounded_forward']['nmse'] / fits['base']['rounded_forward']['nmse']
        if not math.isfinite(ratio) or ratio <= 0:
            raise ValueError('Invalid ratio')
        rows.append({'model': row['model'], 'block': row['block'], 'rounded_nmse_ratio': ratio})
    for model in PROBES:
        ratios = [r['rounded_nmse_ratio'] for r in rows if r['model'] == model]
        if ratios:
            means[model] = math.exp(sum(map(math.log, ratios))/len(ratios))
    return {'promote': set(identities) == expected and all(x <= gate['geomean_ratio_max_each_model'] for x in means.values())
            and all(r['rounded_nmse_ratio'] <= gate['ratio_max_each_layer'] for r in rows),
            'geomean_ratio': means, 'rows': rows, 'novelty_established': False}


@torch.no_grad()
def run():
    launch_path = HERE / 'polarity_launch.json'
    launch = json.loads(launch_path.read_text())
    for relative, sha in {**launch['source_sha256'], **launch['asset_sha256']}.items():
        if digest(ROOT / relative) != sha:
            raise ValueError(f'Frozen dependency changed: {relative}')
    dest = HERE / 'polarity_result.json'
    endpoint_dir = Path(os.environ['LOCALAPPDATA']) / 'cc-research-cache/20261122-polarity'
    if dest.exists() or endpoint_dir.exists():
        raise RuntimeError('Preserve prior attempt')
    endpoint_dir.mkdir(parents=True)
    prior = json.loads((HERE / 'budget_result.json').read_text())
    base_records = {(r['model'], r['block']): r for r in prior['records']}
    torch.set_num_threads(4)
    torch.manual_seed(421)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    begin = time.perf_counter()
    result = {'status': 'running', 'started_utc': now(), 'launch_sha256': digest(launch_path),
        'gpu': torch.cuda.get_device_name(), 'records': [], 'new_ppl_evaluations': 0}
    dump(dest, result)
    try:
        held = launch['development_manifest']
        all_tokens = torch.load(ROOT / held['token_path'], map_location='cpu', weights_only=True)
        assert digest_tensor(all_tokens) == held['token_sha256']
        tokens = all_tokens[:8]
        for model_name, indices in PROBES.items():
            model = OPTForCausalLM.from_pretrained(CACHE / model_name, local_files_only=True,
                torch_dtype=torch.float16, attn_implementation='eager').eval().cuda()
            val_h, _ = held_moments(model, indices, tokens)
            meta = json.loads((ROOT / launch['moment_manifests'][model_name]).read_text())
            all_h = (torch.load(ROOT / meta['moment_path'], map_location='cpu', weights_only=True)['h']
                     if model_name == 'opt-125m' else None)
            records, endpoints = {}, {}
            for index in indices:
                parent = base_records[model_name, index]
                w = model.model.decoder.layers[index].fc2.weight.detach().clone()
                h = (all_h[f'{index}.fc2'].cuda() if all_h is not None else
                     torch.load(ROOT / meta['layers'][index]['moment_path'], map_location='cpu', weights_only=True)['h']['fc2'].cuda())
                assert digest_tensor(h) == parent['calibration_h_sha256']
                base = torch.load(ROOT / parent['endpoint'], map_location='cpu', weights_only=True)['joint']
                base = {k: v.cuda() for k, v in base.items()}
                recode_start = time.perf_counter()
                pairs, codes, detail = choose_polarity_codes(w, h)
                polarity = detail.pop('polarity_code')
                fitted, coefficients, fit_detail = fit_codes(w, h, pairs, codes, batch_rows=4)
                endpoint = {'weight': fitted.cpu(), 'coefficients': coefficients.cpu(),
                            'pairs': pairs.cpu(), 'codes': codes.cpu(), 'polarity_code': polarity.cpu()}
                path = endpoint_dir / f'{model_name}-{index}.pt'
                torch.save(endpoint, path)
                base_fit = next(f for f in parent['fits'] if f['method'] == 'joint')
                record = {'model': model_name, 'block': index, 'endpoint': str(path), 'endpoint_sha256': digest(path),
                    'parent_endpoint_sha256': parent['endpoint_sha256'], 'calibration_h_sha256': digest_tensor(h),
                    'development_h_sha256': digest_tensor(val_h[index]), 'seconds': time.perf_counter()-recode_start,
                    'detail': detail, 'fit_detail': fit_detail, 'fits': [
                        {'method': 'base', 'calibration': base_fit['calibration'], 'development': nmse(w,base['weight'],val_h[index]),
                         'reused_without_refit': True},
                        {'method': 'polarity', 'calibration': nmse(w, fitted, h), 'development': nmse(w, fitted, val_h[index])}]}
                records[index] = record
                result['records'].append(record)
                endpoints[index] = {'base': {k: v.cpu() for k, v in base.items()}, 'polarity': endpoint}
                print('POLARITY', model_name, index, record['fits'][1]['development']['nmse'] / record['fits'][0]['development']['nmse'], flush=True)
                dump(dest, result)
            measure_rounded(model, tokens, records, endpoints)
            for index, item in records.items():
                expected = next(f for f in base_records[model_name,index]['fits'] if f['method']=='joint')['rounded_forward']['nmse']
                observed = next(f for f in item['fits'] if f['method']=='base')['rounded_forward']['nmse']
                assert math.isclose(observed,expected,rel_tol=1e-5,abs_tol=1e-10), (observed,expected)
            dump(dest, result)
            del model, val_h, all_h, endpoints, w, h, fitted, coefficients, base
            torch.cuda.empty_cache()
        result['decision'] = decide(result['records'], launch['gate'])
        result['status'] = 'completed'
    except BaseException:
        result.update(status='failed', error=traceback.format_exc())
        raise
    finally:
        result.update(finished_utc=now(), seconds=time.perf_counter()-begin)
        dump(dest, result)
    print('DECISION', json.dumps(result['decision']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('freeze', 'run'))
    args = parser.parse_args()
    freeze() if args.action == 'freeze' else run()
