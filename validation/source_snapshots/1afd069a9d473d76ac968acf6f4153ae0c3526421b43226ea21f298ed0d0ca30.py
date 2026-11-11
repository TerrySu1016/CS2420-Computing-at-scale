"""Audit the prepared independent constructor on real historical development inputs."""
import argparse
from datetime import datetime, timezone
import gc
import json
from pathlib import Path
import sys
import time
import traceback
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import torch
from transformers import OPTForCausalLM
from ccpack.torch_methods import ria_groups
from validation.main_construction import candidate_scores, construct
from validation.layerwise_calibration import iter_opt_moments
from validation.prepare_phase3 import digest
from validation.run_opt import CACHE, digest_tensor
from validation.run_phase3 import load_cache


class FirstBlockComplete(Exception):
    pass


@torch.no_grad()
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--model', choices=['opt-125m', 'opt-350m'], required=True)
    args = parser.parse_args()
    launchpath = ROOT / 'validation/main_replay_launch.json'
    launch = json.loads(launchpath.read_text())
    for p, sha in {**launch['source_sha256'], **launch['asset_sha256']}.items():
        assert digest(ROOT / p) == sha, p
    destination = ROOT / f'validation/results/main_replay_{args.model}.json'
    assert not destination.exists(), 'Preserve previous replay'
    record = {'status': 'running', 'model': args.model, 'seed': 0,
              'started_utc': datetime.now(timezone.utc).isoformat(),
              'launch_sha256': digest(launchpath), 'inputs_sha256': {},
              'new_quality_evaluations': 0, 'independent_calibration_opened': False,
              'moments': [], 'groups': [], 'scores': [], 'endpoints': []}

    def save():
        destination.write_text(json.dumps(record, indent=2) + '\n')

    def read(path, lines=False):
        record['inputs_sha256'][str(path.relative_to(ROOT))] = digest(path)
        return list(map(json.loads, path.read_text().splitlines())) if lines else json.loads(path.read_text())

    def load():
        model = OPTForCausalLM.from_pretrained(CACHE / args.model, local_files_only=True,
            torch_dtype=torch.float16, attn_implementation='eager').eval().cuda()
        model.config.use_cache = False
        return model

    save()
    try:
        torch.set_num_threads(4)
        torch.manual_seed(0)
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        small = args.model == 'opt-125m'
        tokenpath = CACHE / 'tokens/c4_seed0_n128_t2048.pt'
        tokenmeta = read(tokenpath.with_suffix('.json'))
        record['inputs_sha256'][str(tokenpath.relative_to(ROOT))] = digest(tokenpath)
        tokens = torch.load(tokenpath, weights_only=True)
        assert list(tokens.shape) == [128, 2048] and digest_tensor(tokens) == tokenmeta['token_sha256']
        if small:
            meta = read(CACHE / 'phase3/cache_seed0.json')
            _, all_h = load_cache(0)
            record['inputs_sha256'][meta['moment_path']] = digest(ROOT / meta['moment_path'])

            def moments(index):
                return {k.split('.', 1)[1]: h for k, h in all_h.items() if k.startswith(str(index) + '.')}

            def pairs(index, name):
                return meta['pairs'][f'{index}.{name}']
        else:
            meta = read(CACHE / 'phase4_opt350/seed0/manifest.json')

            def moments(index):
                item = meta['layers'][index]
                path = ROOT / item['moment_path']
                sha = digest(path)
                assert sha == item['moment_sha256']
                record['inputs_sha256'][item['moment_path']] = sha
                return torch.load(path, map_location='cpu', weights_only=True)['h']

            def pairs(index, name):
                return meta['layers'][index]['pairs'][name]

        assert meta['calibration_sha256'] == digest_tensor(tokens)
        model = load()
        for index, actual, counts in iter_opt_moments(model, tokens, device='cuda'):
            expected = moments(index)
            assert actual.keys() == expected.keys()
            for key, observed in actual.items():
                same = torch.equal(observed, expected[key])
                record['moments'].append({'block': index, 'name': key, 'exact': same,
                    'max_abs_difference': float((observed - expected[key]).abs().max()),
                    'count': counts[key]})
                assert same and counts[key] == tokens.numel(), (index, key)
            if index == 0:
                for key in ['fc2', 'self_attn.q_proj', 'self_attn.k_proj', 'self_attn.out_proj']:
                    weight = model.model.decoder.layers[0].get_submodule(key).weight
                    score = weight.float().abs() * actual[key].diag().clamp_min(0).sqrt().cuda()
                    grouping, _ = ria_groups(score, 2, name='0.' + key, fast=False, lsa=True)
                    same = grouping == pairs(0, key)
                    record['groups'].append({'key': '0.' + key, 'exact': same})
                    assert same, key
                    del score
            save()
            print('MAIN REPLAY MOMENTS', args.model, index, flush=True)
            del actual, expected

        head_record = read(ROOT / ('validation/results/opt125_head_grid_seed0.json' if small else
                                   'validation/results/opt350_head_ffn_seed0.json'))
        assert head_record['status'] == 'completed'
        if small:
            cc_scores = read(CACHE / 'phase3/sensitivity_seed0.json')['values']
            graph_scores = read(CACHE / 'phase4/graph_sensitivity_seed0.json')['values']
        else:
            values = read(CACHE / 'phase4_opt350/seed0/sensitivity.json')
            cc_scores, graph_scores = values['cc'], values['graph']
        tables = head_record['candidate_tables']
        lists = head_record['candidate_lists']
        captured = {}

        def first_moments(index):
            if index == 1:
                raise FirstBlockComplete()
            assert index == 0
            return moments(index)

        try:
            candidate_scores(model, tokens, first_moments, pairs, model_folder=args.model,
                need_cc=True, need_ffn=True, need_heads=True, progress=lambda x: captured.update(x))
        except FirstBlockComplete:
            pass
        assert captured['completed_blocks'] == 1

        def compare(label, actual, expected):
            difference = abs(actual - expected)
            record['scores'].append({'name': label, 'actual': actual, 'expected': expected,
                                     'absolute_difference': difference})
            assert difference <= 1e-8 + 1e-6 * abs(expected), label

        for key, value in captured['values']['cc'].items():
            compare('cc/' + key, value, cc_scores[key])
        for kind, field in [('ffn', 'width'), ('heads', 'heads')]:
            original = {str(x[field]): x['proxy'] for x in tables[0][kind]}
            for item in captured['tables'][0][kind]:
                compare(kind + '/' + str(item[field]), item['proxy'], original[str(item[field])])
        save()
        del model
        gc.collect()
        torch.cuda.empty_cache()
        scores = {'values': {'cc': cc_scores, 'graph': graph_scores}, 'lists': lists, 'tables': tables}
        batch_rows = read(ROOT / ('validation/results/opt125_moderate_batch.jsonl' if small else
                                 'validation/results/opt350_batch_transfer.jsonl'), True)
        batch = next(r for r in batch_rows if r['config']['seed'] == 0 and r['status'] == 'completed')
        head = next(p for p in head_record['points'] if p['rho'] == (.775 if small else .90))
        for kind, ratio, parent in [('cc_batch_obs', .82 if small else .875, batch),
                                     ('heads_ffn', .775 if small else .90, head)]:
            model = load()
            state, detail = construct(model, {'kind': kind, 'budget_ratio': ratio}, scores,
                moments, pairs, model_folder=args.model,
                progress=lambda i: print('MAIN REPLAY ENDPOINT', args.model, kind, i, flush=True))
            path = ROOT / parent['endpoint_path']
            sha = digest(path)
            assert sha == parent['endpoint_sha256']
            record['inputs_sha256'][parent['endpoint_path']] = sha
            reference = torch.load(path, map_location='cpu', weights_only=True)
            tensors = 0
            if kind == 'cc_batch_obs':
                assert state.keys() == reference.keys()
                for key, item in state.items():
                    assert item['groups'] == reference[key]['groups'] and item['rotated'] == reference[key]['rotated']
                    for field in ['weights', 'keep']:
                        assert torch.equal(item[field], reference[key][field]), (key, field)
                        tensors += 1
            else:
                assert state['decoder_state'].keys() == reference['decoder_state'].keys()
                for key, tensor in state['decoder_state'].items():
                    assert torch.equal(tensor, reference['decoder_state'][key]), key
                    tensors += 1
                assert detail['choice'] == parent['choice']
            record['endpoints'].append({'kind': kind, 'ratio': ratio, 'exact': True,
                'compared_tensors': tensors, 'endpoint_sha256': sha, 'decoder_tiles': detail['decoder_tiles']})
            save()
            del model, state, reference
            gc.collect()
            torch.cuda.empty_cache()
        record['status'] = 'passed'
    except Exception as exc:
        record.update(status='failed', error=repr(exc), traceback=traceback.format_exc())
        traceback.print_exc()
    record['finished_utc'] = datetime.now(timezone.utc).isoformat()
    save()
    if record['status'] != 'passed':
        raise RuntimeError('Development replay failure retained')
    print('MAIN REPLAY PASSED', args.model, flush=True)


if __name__ == '__main__':
    main()
