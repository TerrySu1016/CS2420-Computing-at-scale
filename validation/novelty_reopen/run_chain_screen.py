"""Freeze and run the overlapping-candidate screen, preserving prior evidence."""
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
from ccpack.chain_cc import drop_one_ls, nested_four_blocks, packed_chain_reference
from ccpack.conditional_packing import conditional_packing
from ccpack.moderate import partial_pairs
from validation.novelty_reopen.run_row_exception_screen import HERE, PROBES, now, held_moments, nmse
from validation.prepare_phase3 import digest
from validation.provenance import snapshot
from validation.run_opt import CACHE, digest_tensor


def freeze():
    path = HERE/'chain_launch.json'
    if path.exists():
        raise RuntimeError('Preserve existing launch')
    old_path = HERE/'row_exception_launch.json'
    old = json.loads(old_path.read_text())
    sources = dict(old['source_sha256'])
    sources.update(snapshot([Path(__file__), ROOT/'ccpack/chain_cc.py', ROOT/'tests/test_chain_cc.py', HERE/'CHAIN_PROTOCOL.md']))
    launch = {'created_utc': now(), 'status': 'frozen', 'development_only': True,
              'parent_launch_sha256': digest(old_path), 'source_sha256': sources,
              'asset_sha256': old['asset_sha256'], 'moment_manifests': old['moment_manifests'],
              'development_manifest': old['development_manifest'], 'development_documents': 8,
              'probes': PROBES, 'retained_fraction': 0.75,
              'methods': ['disjoint_obs_two', 'nested_chain_one', 'nested_chain_two', 'contiguous_three_four'],
              'gate': {'geomean_nmse_ratio_max_each_model': 0.90, 'nmse_ratio_max_each_probe': 1.05},
              'main_confirmation_data_used': False, 'gradient_updates': 0}
    path.write_text(json.dumps(launch, indent=2)+'\n', encoding='utf-8')
    print('FROZEN', digest(path), flush=True)


def decide(records, gate):
    rows = []
    for record in records:
        fits = {f['method']: f for f in record['fits']}
        base = fits['disjoint_obs_two']['development']['nmse']
        rows.append({'model': record['model'], 'block': record['block'],
                     'nested_two_over_disjoint': fits['nested_chain_two']['development']['nmse']/base,
                     'contiguous_over_disjoint': fits['contiguous_three_four']['development']['nmse']/base,
                     'nested_one_over_disjoint': fits['nested_chain_one']['development']['nmse']/base})
    means = {m: math.exp(sum(math.log(x['nested_two_over_disjoint']) for x in rows if x['model'] == m)/3) for m in PROBES}
    passed = (len(rows) == 6 and all(v <= gate['geomean_nmse_ratio_max_each_model'] for v in means.values())
              and all(x['nested_two_over_disjoint'] <= gate['nmse_ratio_max_each_probe'] for x in rows))
    return {'promote_to_whole_model_pilot': passed, 'geomean_ratios': means, 'rows': rows,
            'scope': 'Six local development probes; no whole-model quality or net physical saving established'}


@torch.no_grad()
def run():
    launch_path = HERE/'chain_launch.json'
    launch = json.loads(launch_path.read_text())
    for path, sha in {**launch['source_sha256'], **launch['asset_sha256']}.items():
        if digest(ROOT/path) != sha:
            raise RuntimeError(f'Frozen dependency changed: {path}')
    dest, endpoint_dir = HERE/'chain_result.json', CACHE/'chain_screen'
    if dest.exists() or endpoint_dir.exists():
        raise RuntimeError('Preserve existing results/attempts')
    endpoint_dir.mkdir(parents=True)
    torch.set_num_threads(4)
    torch.manual_seed(0)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    result = {'started_utc': now(), 'status': 'running', 'launch_sha256': digest(launch_path),
              'development_only': True, 'gradient_updates': 0, 'new_ppl_evaluations': 0,
              'hardware_cost_measured': False, 'records': [], 'model_resources': []}
    def write():
        dest.write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    write()
    start = time.perf_counter()
    try:
        held = launch['development_manifest']
        tokens = torch.load(ROOT/held['token_path'], map_location='cpu', weights_only=True)
        assert digest_tensor(tokens) == held['token_sha256']
        tokens = tokens[:8]
        result['development_token_sha256'] = digest_tensor(tokens)
        for model_name, indices in PROBES.items():
            begin = time.perf_counter()
            model = OPTForCausalLM.from_pretrained(CACHE/model_name, local_files_only=True,
                    torch_dtype=torch.float16, attn_implementation='eager').eval().cuda()
            model.config.use_cache = False
            torch.cuda.reset_peak_memory_stats()
            val_h, counts = held_moments(model, indices, tokens)
            meta = json.loads((ROOT/launch['moment_manifests'][model_name]).read_text())
            all_h = (torch.load(ROOT/meta['moment_path'], map_location='cpu', weights_only=True)['h']
                     if model_name == 'opt-125m' else None)
            for index in indices:
                key = f'{index}.fc2'
                layer = model.model.decoder.layers[index].fc2
                w = layer.weight.detach().clone()
                if all_h is not None:
                    h, pairs = all_h[key].cuda(), meta['pairs'][key]
                else:
                    info = meta['layers'][index]
                    h = torch.load(ROOT/info['moment_path'], map_location='cpu', weights_only=True)['h']['fc2'].cuda()
                    pairs = info['pairs']['fc2']
                count = 3*w.shape[1]//4
                groups, _ = partial_pairs(w.float().abs()*h.diag().clamp_min(0).sqrt(), pairs, count)
                nested = nested_four_blocks(groups, w.shape[1], w.device)
                record = {'model': model_name, 'block': index, 'shape': list(w.shape), 'retained_per_row': count,
                          'calibration_h_sha256': digest_tensor(h), 'development_h_sha256': digest_tensor(val_h[index]),
                          'development_input_rows': counts[index], 'fits': [],
                          'logical_accounting': {'original_selecting_lanes': w.shape[1]//4,
                              'chain_selecting_lanes': 3*w.shape[1]//4,
                              'original_selector_bits': w.numel()//4,
                              'chain_deletion_code_bits': w.numel()//2,
                              'chain_lane_input_endpoints': 3*w.shape[1]//2,
                              'original_unique_inputs': w.shape[1], 'chain_unique_inputs': w.shape[1],
                              'physical_mapping_and_timing_measured': False}}
                saved = {'nested_blocks': nested.cpu(), 'original_groups': groups, 'fits': {}}
                for method in launch['methods']:
                    torch.cuda.synchronize()
                    fit_start = time.perf_counter()
                    blocks = None
                    if method == 'disjoint_obs_two':
                        updated, keep, actual, _, audit = conditional_packing(w, h, pairs, count, 'obs_parallel')
                        assert actual == groups
                    else:
                        blocks = torch.arange(w.shape[1], device=w.device).reshape(-1, 4) if method == 'contiguous_three_four' else nested
                        updated, keep, audit = drop_one_ls(w, h, blocks, fits=1 if method == 'nested_chain_one' else 2)
                    torch.cuda.synchronize()
                    assert torch.all(keep.sum(1) == count)
                    fit = {'method': method, 'seconds': time.perf_counter()-fit_start, 'diagnostics': audit,
                           'mask_sha256': digest_tensor(keep), 'weight_sha256': digest_tensor(updated),
                           'calibration': nmse(w, updated, h), 'development': nmse(w, updated, val_h[index])}
                    if blocks is not None:
                        generator = torch.Generator(device='cuda').manual_seed(20261111)
                        x = torch.randn((3, w.shape[1]), generator=generator, device=w.device)
                        reference = x@updated.float().T
                        packed = packed_chain_reference(updated.float(), keep, blocks, x)
                        torch.testing.assert_close(packed, reference, rtol=3e-4, atol=3e-5)
                        fit['packed_reference_max_abs_error'] = float((packed-reference).abs().max())
                        fit['packed_reference_passed'] = True
                    record['fits'].append(fit)
                    saved['fits'][method] = {'weight': updated.cpu(), 'keep': keep.cpu(),
                                            'blocks': None if blocks is None else blocks.cpu()}
                    print('CHAIN FIT', model_name, index, method, fit['development']['nmse'], flush=True)
                    del updated
                path = endpoint_dir/f'{model_name}_block{index}.pt'
                torch.save(saved, path)
                record.update(endpoint_path=str(path.relative_to(ROOT)), endpoint_sha256=digest(path))
                result['records'].append(record)
                write()
                del w, h, saved, nested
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
    print('CHAIN DECISION', json.dumps(result['decision']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['freeze', 'run'])
    args = parser.parse_args()
    freeze() if args.action == 'freeze' else run()
