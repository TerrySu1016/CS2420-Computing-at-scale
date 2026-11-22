"""Resume only the unfinished endpoint after D: checkpoint storage exhaustion."""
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
from validation.provenance import snapshot
from validation.routing_graph.run_screen import HERE, digest, dump, now
from validation.routing_graph.run_whole_model import summarize
from validation.run_opt import CACHE, digest_tensor, evaluate


def freeze():
    path = HERE / 'whole_continuation_launch.json'
    if path.exists():
        raise RuntimeError('Preserve continuation launch')
    failed = json.loads((HERE / 'whole_result.json').read_text())
    assert failed['status'] == 'failed' and 'file write failed' in failed['error']
    sources = snapshot([Path(__file__), HERE / 'WHOLE_CONTINUATION.md'])
    dump(path, {'created_utc': now(), 'source_sha256': sources,
        'parent_launch_sha256': digest(HERE / 'whole_launch.json'),
        'failed_result_sha256': digest(HERE / 'whole_result.json'),
        'changes': 'Output storage location only; resume incomplete checkpoints and missing evaluation',
        'new_endpoint_directory': str(Path(os.environ['LOCALAPPDATA']) / 'cc-research-cache/20261122-routing/whole_continuation')})
    print('FROZEN', digest(path), flush=True)


@torch.no_grad()
def run():
    continuation_path = HERE / 'whole_continuation_launch.json'
    continuation = json.loads(continuation_path.read_text())
    launch = json.loads((HERE / 'whole_launch.json').read_text())
    assert digest(HERE / 'whole_launch.json') == continuation['parent_launch_sha256']
    assert digest(HERE / 'whole_result.json') == continuation['failed_result_sha256']
    for relative, sha in {**launch['source_sha256'], **launch['asset_sha256'], **continuation['source_sha256']}.items():
        assert digest(ROOT / relative) == sha, relative
    result = copy.deepcopy(json.loads((HERE / 'whole_result.json').read_text()))
    result['failed_attempt_sha256'] = continuation['failed_result_sha256']
    result['continuation_launch_sha256'] = digest(continuation_path)
    result['initial_attempt_error'] = result.pop('error')
    result['resumed_utc'], result['status'] = now(), 'running'
    dest, directory = HERE / 'whole_completed.json', Path(continuation['new_endpoint_directory'])
    if dest.exists() or directory.exists():
        raise RuntimeError('Preserve prior continuation')
    directory.mkdir(parents=True)
    record = next(r for r in result['records'] if r['model'] == 'opt-350m')
    method = record['methods']['sum_difference_four']
    assert not method['evaluation']
    completed = {r['block']: r for r in method['layers']}
    assert set(completed) == set(range(17))
    for r in completed.values():
        assert digest(ROOT / r['endpoint']) == r['endpoint_sha256']
    torch.set_num_threads(4)
    torch.manual_seed(421)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    start = time.perf_counter()
    dump(dest, result)
    try:
        model = OPTForCausalLM.from_pretrained(CACHE / 'opt-350m', local_files_only=True,
                    torch_dtype=torch.float16, attn_implementation='eager').eval().cuda()
        model.config.use_cache = False
        meta = json.loads((ROOT / launch['moment_manifests']['opt-350m']).read_text())
        locals_ = json.loads((HERE / 'codes_result.json').read_text())
        local = next(r for r in locals_['records'] if r['model'] == 'opt-350m' and r['block'] == 23)
        for index, block in enumerate(model.model.decoder.layers):
            begin = time.perf_counter()
            if index in completed:
                endpoint = torch.load(ROOT / completed[index]['endpoint'], map_location='cpu', weights_only=True)
                endpoint = {k: v.cuda() for k, v in endpoint.items()}
            else:
                h = torch.load(ROOT / meta['layers'][index]['moment_path'], map_location='cpu', weights_only=True)['h']['fc2'].cuda()
                if index == 23:
                    assert digest(ROOT / local['endpoint']) == local['endpoint_sha256']
                    assert digest_tensor(h) == local['calibration_h_sha256']
                    endpoint = torch.load(ROOT / local['endpoint'], map_location='cpu', weights_only=True)['sum_difference_four']
                    endpoint = {k: v.cuda() for k, v in endpoint.items()}
                else:
                    w = block.fc2.weight.detach().clone()
                    pairs, codes, _ = choose_codes(w, h)
                    fitted, coefficients, _ = fit_codes(w, h, pairs, codes, batch_rows=4)
                    endpoint = {'weight': fitted, 'coefficients': coefficients, 'pairs': pairs, 'codes': codes}
                    del w, pairs, codes, fitted, coefficients
                path = directory / f'opt-350m_sum_difference_four_layer{index}.pt'
                torch.save({k: v.cpu() for k, v in endpoint.items()}, path)
                method['layers'].append({'block': index, 'reused_without_refit': index == 23,
                    'calibration_h_sha256': digest_tensor(h), 'seconds': time.perf_counter()-begin,
                    'endpoint': str(path), 'endpoint_sha256': digest(path), 'continuation': True})
                del h
            block.fc2 = CodedLinear(endpoint['coefficients'], endpoint['pairs'], endpoint['codes'], block.fc2.bias)
            del endpoint
            print('RESTORED' if index in completed else 'COMPLETED', index, flush=True)
            dump(dest, result)
        tokens = torch.load(ROOT / launch['token_path'], map_location='cpu', weights_only=True)
        for name, value in tokens.items():
            assert digest_tensor(value) == launch['token_sha256'][name]
            method['evaluation'][name] = evaluate(model, value, 2048, max_windows=16)
            print('RESULT', name, method['evaluation'][name]['ppl'], flush=True)
            dump(dest, result)
        result['decision'] = summarize(result['records'], launch['gate'])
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
