"""Finish the all-linear experiment using actual SparseGPT selected supports."""
import argparse
import copy
import json
import os
from pathlib import Path
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import torch
from transformers import OPTForCausalLM
from ccpack.coded_linear import CodedLinear
from ccpack.collision_codes import choose_codes, fit_codes
from ccpack.dual_ls import row_ls_dual
from ccpack.sparsegpt_mask_audit import audited_sparsegpt_class
from validation.provenance import snapshot
from validation.routing_graph.run_all_linear import METHODS, NAMES, summarize
from validation.routing_graph.run_screen import HERE, digest, dump, now
from validation.run_opt import CACHE, digest_tensor, evaluate


def freeze():
    path = HERE / 'all_linear_continuation_launch.json'
    if path.exists():
        raise RuntimeError('Preserve continuation')
    failed = json.loads((HERE / 'all_linear_result.json').read_text())
    assert failed['status'] == 'failed' and 'AssertionError' in failed['error']
    assert len(failed['methods']['partition']['layers']) == 72
    assert len(failed['methods']['sparsegpt_static']['layers']) == 11
    sources = [Path(__file__), HERE / 'ALL_LINEAR_CONTINUATION.md',
               ROOT / 'ccpack/sparsegpt_mask_audit.py', ROOT / 'tests/test_sparsegpt_mask_audit.py']
    dump(path, {'created_utc': now(), 'source_sha256': snapshot(sources),
        'parent_launch_sha256': digest(HERE / 'all_linear_launch.json'),
        'failed_result_sha256': digest(HERE / 'all_linear_result.json'),
        'change': 'Observe actual SparseGPT selected mask; weight kernel unchanged',
        'endpoint_directory': str(Path(os.environ['LOCALAPPDATA']) / 'cc-research-cache/20261122-routing/all_linear_continuation')})
    print('FROZEN', digest(path), flush=True)


@torch.no_grad()
def run():
    cp = HERE / 'all_linear_continuation_launch.json'
    continuation = json.loads(cp.read_text())
    launch = json.loads((HERE / 'all_linear_launch.json').read_text())
    assert digest(HERE / 'all_linear_launch.json') == continuation['parent_launch_sha256']
    assert digest(HERE / 'all_linear_result.json') == continuation['failed_result_sha256']
    for relative, sha in {**launch['source_sha256'], **launch['asset_sha256'], **continuation['source_sha256']}.items():
        assert digest(ROOT / relative) == sha, relative
    result = copy.deepcopy(json.loads((HERE / 'all_linear_result.json').read_text()))
    result['failed_attempt_sha256'] = continuation['failed_result_sha256']
    result['initial_attempt_error'] = result.pop('error')
    result['continuation_launch_sha256'] = digest(cp)
    result['status'], result['resumed_utc'] = 'running', now()
    dest, directory = HERE / 'all_linear_completed.json', Path(continuation['endpoint_directory'])
    if dest.exists() or directory.exists():
        raise RuntimeError('Preserve earlier continuation')
    directory.mkdir(parents=True)
    for method in result['methods'].values():
        for layer in method['layers']:
            assert digest(ROOT / layer['endpoint']) == layer['endpoint_sha256']
    whole = json.loads((HERE / 'whole_completed.json').read_text())
    parent = next(r for r in whole['records'] if r['model'] == 'opt-125m')
    meta = json.loads((ROOT / launch['moment_manifest']).read_text())
    all_h = torch.load(ROOT / meta['moment_path'], map_location='cpu', weights_only=True)['h']
    tokens = torch.load(ROOT / launch['token_path'], map_location='cpu', weights_only=True)
    for key, value in tokens.items():
        assert digest_tensor(value) == launch['token_sha256'][key]
    torch.set_num_threads(4)
    torch.manual_seed(421)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    start = time.perf_counter()
    dump(dest, result)
    try:
        for method in METHODS:
            if method in result['methods'] and len(result['methods'][method]['evaluation']) == 2:
                assert len(result['methods'][method]['layers']) == 72
                print('REUSED COMPLETE METHOD', method, flush=True)
                continue
            record = result['methods'].setdefault(method, {'layers': [], 'evaluation': {}})
            completed = {(r['block'], r['name']): r for r in record['layers']}
            model = OPTForCausalLM.from_pretrained(CACHE / 'opt-125m', local_files_only=True,
                        torch_dtype=torch.float16, attn_implementation='eager').eval().cuda()
            model.config.use_cache = False
            for index, block in enumerate(model.model.decoder.layers):
                for name in NAMES:
                    layer = block.get_submodule(name)
                    w, h = layer.weight.detach().clone(), all_h[f'{index}.{name}'].cuda()
                    begin = time.perf_counter()
                    key = (index, name)
                    if key in completed:
                        old = completed[key]
                        assert digest_tensor(h) == old['calibration_h_sha256']
                        saved = torch.load(ROOT / old['endpoint'], map_location='cpu', weights_only=True)
                        endpoint = {k: v.cuda() for k, v in saved.items()}
                        assert torch.all(endpoint['keep'].reshape(len(w), -1, 4).sum(-1) == 2)
                    else:
                        detail = {}
                        if method == 'sparsegpt_static':
                            solver = audited_sparsegpt_class()(layer)
                            solver.H = h.clone()*2
                            solver.fasterprune(.5, prunen=2, prunem=4, blocksize=128, percdamp=.01)
                            fitted, mask = layer.weight.detach().clone(), solver.recorded_keep
                            assert torch.all(mask.reshape(len(w), -1, 4).sum(-1) == 2)
                            assert torch.all(fitted[~mask] == 0)
                            detail['numerically_zero_selected_slots'] = int(((fitted == 0) & mask).sum())
                            endpoint = {'weight': fitted, 'keep': mask}
                            solver.free()
                            del solver, fitted, mask
                        elif method == 'sparsegpt_mask_ls':
                            old = next(r for r in result['methods']['sparsegpt_static']['layers']
                                       if (r['block'], r['name']) == key)
                            assert digest(ROOT / old['endpoint']) == old['endpoint_sha256']
                            saved = torch.load(ROOT / old['endpoint'], map_location='cpu', weights_only=True)
                            mask = saved['keep'].cuda()
                            endpoint = {'weight': row_ls_dual(w, h, mask, batch_rows=4), 'keep': mask}
                            del mask
                        elif name == 'fc2':
                            old = parent['methods'][method]['layers'][index]
                            assert digest_tensor(h) == old['calibration_h_sha256']
                            saved = torch.load(ROOT / old['endpoint'], map_location='cpu', weights_only=True)
                            endpoint = {k: v.cuda() for k, v in saved.items()}
                            detail['reused_fc2_without_refit'] = True
                        else:
                            pairs, codes, _ = choose_codes(w, h)
                            fitted, coefficients, _ = fit_codes(w, h, pairs, codes, batch_rows=4)
                            endpoint = {'weight': fitted, 'coefficients': coefficients, 'pairs': pairs, 'codes': codes}
                            del pairs, codes, fitted, coefficients
                        path = directory / f'{method}_{index}_{name}.pt'
                        torch.save({k: v.cpu() for k, v in endpoint.items()}, path)
                        record['layers'].append({'block': index, 'name': name, 'seconds': time.perf_counter()-begin,
                            'calibration_h_sha256': digest_tensor(h), 'endpoint': str(path),
                            'endpoint_sha256': digest(path), 'continuation': True, **detail})
                    if method == 'sum_difference_four':
                        owner_name, _, leaf = name.rpartition('.')
                        owner = block.get_submodule(owner_name) if owner_name else block
                        setattr(owner, leaf, CodedLinear(endpoint['coefficients'], endpoint['pairs'], endpoint['codes'], layer.bias))
                    else:
                        layer.weight.data.copy_(endpoint['weight'])
                    del w, h, endpoint
                print('BLOCK', method, index, flush=True)
                dump(dest, result)
            assert len(record['layers']) == 72
            for key, value in tokens.items():
                if key not in record['evaluation']:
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
        result['continuation_seconds'] = time.perf_counter()-start
        result['elapsed_seconds'] += result['continuation_seconds']
        dump(dest, result)
    print('DECISION', json.dumps(result['decision']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('freeze', 'run'))
    args = parser.parse_args()
    freeze() if args.action == 'freeze' else run()
