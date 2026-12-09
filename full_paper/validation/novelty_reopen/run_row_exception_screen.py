"""Bounded, separately sealed development screen; never edits main evidence."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import torch
from transformers import OPTForCausalLM
from ccpack.conditional_packing import conditional_packing
from ccpack.dual_ls import row_ls_dual
from ccpack.moderate import partial_pairs
from ccpack.row_exception import row_exception_mask
from validation.prepare_phase3 import digest
from validation.provenance import snapshot
from validation.run_opt import CACHE, digest_tensor

HERE = Path(__file__).resolve().parent
SOURCES = [Path(__file__), ROOT/'ccpack/row_exception.py', ROOT/'tests/test_row_exception.py',
           HERE/'PROTOCOL.md', ROOT/'ccpack/conditional_packing.py', ROOT/'ccpack/cheap_selection.py',
           ROOT/'ccpack/dual_ls.py', ROOT/'ccpack/moderate.py', ROOT/'validation/run_opt.py',
           ROOT/'validation/prepare_phase3.py', ROOT/'validation/provenance.py']
PROBES = {'opt-125m': [0, 5, 11], 'opt-350m': [0, 11, 23]}


def now():
    return datetime.now(timezone.utc).isoformat()


def assets():
    held_path = ROOT/'validation/phase3_holdout.json'
    held = json.loads(held_path.read_text())
    paths = [held_path, ROOT/held['token_path']]
    manifests = {}
    for model in PROBES:
        meta_path = (CACHE/'phase3/cache_seed0.json' if model == 'opt-125m'
                     else CACHE/'phase4_opt350/seed0/manifest.json')
        meta = json.loads(meta_path.read_text())
        paths += [meta_path, CACHE/model/'pytorch_model.bin', CACHE/model/'config.json']
        if model == 'opt-125m':
            paths.append(ROOT/meta['moment_path'])
        else:
            paths += [ROOT/meta['layers'][i]['moment_path'] for i in PROBES[model]]
        manifests[model] = str(meta_path.relative_to(ROOT))
    return {str(p.relative_to(ROOT)): digest(p) for p in paths}, manifests, held


def freeze():
    dest = HERE/'row_exception_launch.json'
    if dest.exists():
        raise RuntimeError('Preserve existing launch')
    asset_sha, manifests, held = assets()
    result = {'created_utc': now(), 'status': 'frozen', 'development_only': True,
              'calibration_seed': 0, 'probes': PROBES, 'retained_fraction': 0.625,
              'k': 8, 'proxy_exception_counts': [0, 1, 2, 4, 8],
              'ls_methods': ['shared_e0', 'exceptions_e2', 'independent_e8', 'uniform_e2', 'obs_two_fit'],
              'development_documents': 8, 'development_manifest': held,
              'source_sha256': snapshot(SOURCES), 'asset_sha256': asset_sha,
              'moment_manifests': manifests,
              'gate': {'gap_closed_min': 0.80, 'passing_probes_min': 4, 'passing_per_model_min': 2,
                       'nmse_ratio_max_every_probe': 1.25},
              'main_confirmation_data_used': False, 'gradient_updates': 0}
    dest.write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    print('FROZEN', digest(dest), flush=True)


@torch.no_grad()
def held_moments(model, indices, tokens):
    stats, counts, handles = {}, {}, []
    for i in indices:
        layer = model.model.decoder.layers[i].fc2
        stats[i] = torch.zeros((layer.in_features, layer.in_features), device='cuda')
        counts[i] = 0
        def hook(_module, args, _output, index=i):
            x = args[0].reshape(-1, args[0].shape[-1]).float()
            stats[index].addmm_(x.T, x)
            counts[index] += len(x)
        handles.append(layer.register_forward_hook(hook))
    try:
        for j, ids in enumerate(tokens):
            # Avoid materializing the vocabulary logits for an input-moment probe.
            model.model.decoder(ids[None].cuda(), use_cache=False)
            print('DEVELOPMENT MOMENTS', model.config._name_or_path, j+1, flush=True)
    finally:
        for handle in handles:
            handle.remove()
    return {i: stats[i].div_(counts[i]) for i in indices}, counts


def nmse(weight, updated, h):
    w, delta = weight.float(), updated.float()-weight.float()
    energy = float(((w@h)*w).sum())
    error = float(((delta@h)*delta).sum())
    if not energy > 0 or error < -1e-6*energy:
        raise FloatingPointError('Invalid quadratic reconstruction energy')
    return {'error': error, 'energy': energy, 'nmse': max(0.0, error)/energy}


def decide(records, gate):
    rows = []
    for record in records:
        cases = {x['method']: x for x in record['fits']}
        base = cases['independent_e8']['development']['nmse']
        shared = cases['shared_e0']['development']['nmse']
        candidate = cases['exceptions_e2']['development']['nmse']
        gap = shared-base
        closed = (shared-candidate)/gap if gap > 0 else None
        ratio = candidate/base if base > 0 else None
        rows.append({'model': record['model'], 'block': record['block'], 'gap_closed': closed,
                     'candidate_over_independent': ratio,
                     'candidate_over_obs_two_fit': candidate/cases['obs_two_fit']['development']['nmse'],
                     'gap_pass': closed is not None and closed >= gate['gap_closed_min'],
                     'ratio_pass': ratio is not None and ratio <= gate['nmse_ratio_max_every_probe']})
    enough = len(rows) == 6
    passed = enough and all(x['ratio_pass'] for x in rows) and sum(x['gap_pass'] for x in rows) >= gate['passing_probes_min']
    passed = passed and all(sum(x['gap_pass'] for x in rows if x['model'] == m) >= gate['passing_per_model_min'] for m in PROBES)
    return {'promote_to_whole_model_pilot': bool(passed), 'rows': rows,
            'interpretation': 'Local development screen only; no PPL, physical cost, novelty or publication claim'}


@torch.no_grad()
def run():
    launch_path = HERE/'row_exception_launch.json'
    launch = json.loads(launch_path.read_text())
    for path, sha in {**launch['source_sha256'], **launch['asset_sha256']}.items():
        if digest(ROOT/path) != sha:
            raise RuntimeError(f'Frozen dependency changed: {path}')
    dest = HERE/'row_exception_result.json'
    endpoint_dir = CACHE/'row_exception_screen'
    if dest.exists() or endpoint_dir.exists():
        raise RuntimeError('Preserve prior execution/endpoint; do not silently retry')
    endpoint_dir.mkdir(parents=True)
    torch.set_num_threads(4)
    torch.manual_seed(0)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    result = {'started_utc': now(), 'status': 'running', 'launch_sha256': digest(launch_path),
              'development_only': True, 'gradient_updates': 0, 'new_ppl_evaluations': 0,
              'hardware_cost_measured': False, 'records': [], 'model_resources': [],
              'torch_version': torch.__version__, 'gpu': torch.cuda.get_device_name(),
              'allow_fp16_reduced_precision_reduction': torch.backends.cuda.matmul.allow_fp16_reduced_precision_reduction}
    def write():
        dest.write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    write()
    start = time.perf_counter()
    try:
        held = launch['development_manifest']
        all_tokens = torch.load(ROOT/held['token_path'], map_location='cpu', weights_only=True)
        assert digest_tensor(all_tokens) == held['token_sha256']
        tokens = all_tokens[:launch['development_documents']]
        assert list(tokens.shape) == [8, 2048]
        result['development_token_sha256'] = digest_tensor(tokens)
        for model_name, indices in PROBES.items():
            begin = time.perf_counter()
            model = OPTForCausalLM.from_pretrained(CACHE/model_name, local_files_only=True,
                    torch_dtype=torch.float16, attn_implementation='eager').eval().cuda()
            model.config.use_cache = False
            torch.cuda.reset_peak_memory_stats()
            val_h, val_counts = held_moments(model, indices, tokens)
            meta = json.loads((ROOT/launch['moment_manifests'][model_name]).read_text())
            all_h = (torch.load(ROOT/meta['moment_path'], map_location='cpu', weights_only=True)['h']
                     if model_name == 'opt-125m' else None)
            for index in indices:
                key = f'{index}.fc2'
                layer = model.model.decoder.layers[index].fc2
                w = layer.weight.detach().clone()
                if all_h is not None:
                    h = all_h[key].cuda()
                    pair_partition = meta['pairs'][key]
                else:
                    info = meta['layers'][index]
                    h = torch.load(ROOT/info['moment_path'], map_location='cpu', weights_only=True)['h']['fc2'].cuda()
                    pair_partition = info['pairs']['fc2']
                count = int(w.shape[1]*launch['retained_fraction'])
                assert count % 128 == 0
                groups, _ = partial_pairs(w.float().abs()*h.diag().clamp_min(0).sqrt(), pair_partition, count)
                record = {'model': model_name, 'block': index, 'shape': list(w.shape), 'retained_per_row': count,
                          'groups_sha256': digest_tensor(torch.tensor([j for g in groups for j in g])),
                          'calibration_h_sha256': digest_tensor(h), 'development_h_sha256': digest_tensor(val_h[index]),
                          'development_input_rows': val_counts[index], 'proxies': [], 'fits': []}
                masks = {}
                for e in launch['proxy_exception_counts']:
                    keep, free, audit = row_exception_mask(w, h, groups, k=8, exceptions=e)
                    masks[e] = (keep, free, audit)
                    record['proxies'].append(audit)
                uniform = row_exception_mask(w, h, groups, k=8, exceptions=2, policy='uniform')
                record['proxies'].append(uniform[2])
                saved = {'groups': groups, 'fits': {}}
                for method in launch['ls_methods']:
                    torch.cuda.synchronize()
                    fit_start = time.perf_counter()
                    if method == 'obs_two_fit':
                        updated, keep, actual_groups, _, diagnostics = conditional_packing(w, h, pair_partition, count, 'obs_parallel')
                        assert actual_groups == groups
                        free, audit = torch.ones(len(w), device=w.device, dtype=torch.bool), None
                        fits = 2
                    else:
                        e = {'shared_e0': 0, 'exceptions_e2': 2, 'independent_e8': 8}.get(method)
                        keep, free, audit = uniform if method == 'uniform_e2' else masks[e]
                        updated, diagnostics = row_ls_dual(w, h, keep, return_diagnostics=True)
                        if diagnostics['kept_kkt_relative_residual'] > 1e-3:
                            raise AssertionError('Fixed-support solve failed KKT tolerance')
                        fits = 1
                    torch.cuda.synchronize()
                    assert torch.isfinite(updated).all() and torch.all(updated[~keep] == 0)
                    assert torch.all(keep.sum(1) == count)
                    fit = {'method': method, 'ls_fits': fits, 'seconds': time.perf_counter()-fit_start,
                           'mask_sha256': digest_tensor(keep), 'weight_sha256': digest_tensor(updated),
                           'exception_rows_sha256': digest_tensor(free), 'diagnostics': diagnostics,
                           'selector_accounting': audit, 'calibration': nmse(w, updated, h),
                           'development': nmse(w, updated, val_h[index])}
                    record['fits'].append(fit)
                    saved['fits'][method] = {'weight': updated.cpu(), 'keep': keep.cpu(), 'free_rows': free.cpu()}
                    print('FIT', model_name, index, method, 'seconds', round(fit['seconds'], 2),
                          'dev_nmse', fit['development']['nmse'], flush=True)
                    del updated
                endpoint = endpoint_dir/f'{model_name}_block{index}.pt'
                torch.save(saved, endpoint)
                record.update(endpoint_path=str(endpoint.relative_to(ROOT)), endpoint_sha256=digest(endpoint))
                result['records'].append(record)
                write()
                del w, h, masks, saved, uniform
            result['model_resources'].append({'model': model_name, 'seconds': time.perf_counter()-begin,
                  'peak_allocated_MiB': torch.cuda.max_memory_allocated()/2**20})
            del model, val_h, all_h
            torch.cuda.empty_cache()
        result['decision'] = decide(result['records'], launch['gate'])
        result['status'] = 'completed'
    except Exception as exc:
        result.update(status='failed', error=repr(exc), traceback=traceback.format_exc())
        traceback.print_exc()
    result.update(finished_utc=now(), seconds=time.perf_counter()-start)
    write()
    if result['status'] != 'completed':
        raise RuntimeError('Failed attempt preserved')
    print('DECISION', json.dumps(result['decision']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['freeze', 'run'])
    args = parser.parse_args()
    freeze() if args.action == 'freeze' else run()
