"""Reuse development calibration and scores for the declared lower CC budgets."""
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
import pandas as pd
import torch
from transformers import AutoTokenizer, OPTForCausalLM
from validation.main_construction import construct
from validation.main_cost_layout import build_layout
from validation.main_endpoint_cost import packed_mapping_check
from validation.prepare_phase3 import digest
from validation.run_opt import CACHE, digest_tensor, evaluate
from validation.run_phase3 import load_cache


@torch.no_grad()
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--model', choices=['opt-125m', 'opt-350m'], required=True)
    parser.add_argument('--seed', type=int, choices=[0, 1, 2], required=True)
    args = parser.parse_args()
    launchpath = ROOT / 'validation/batch_lower_boundary_launch.json'
    launch = json.loads(launchpath.read_text())
    for name, sha in {**launch['source_sha256'], **launch['asset_sha256']}.items():
        assert digest(ROOT / name) == sha, name
    replay = json.loads((ROOT / f'validation/results/main_replay_{args.model}.json').read_text())
    assert replay['status'] == 'passed' and replay['independent_calibration_opened'] is False
    output = ROOT / f'validation/results/batch_lower_{args.model}_seed{args.seed}.json'
    if output.exists():
        raise RuntimeError('Preserve lower-batch attempts')
    record = {'status': 'running', 'model': args.model, 'seed': args.seed,
              'started_utc': datetime.now(timezone.utc).isoformat(), 'launch_sha256': digest(launchpath),
              'independent_calibration_opened': False, 'confirmation_opened': False,
              'new_scoring_evaluations': 0, 'gradient_updates': 0, 'points': [], 'inputs_sha256': {}}
    def save():
        output.write_text(json.dumps(record, indent=2) + '\n')
    def read(path, lines=False):
        record['inputs_sha256'][str(path.relative_to(ROOT))] = digest(path)
        return list(map(json.loads, path.read_text().splitlines())) if lines else json.loads(path.read_text())
    save()
    try:
        torch.set_num_threads(4)
        torch.manual_seed(args.seed)
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        small = args.model == 'opt-125m'
        if small:
            meta = read(CACHE / f'phase3/cache_seed{args.seed}.json')
            _, all_h = load_cache(args.seed)
            record['inputs_sha256'][meta['moment_path']] = digest(ROOT / meta['moment_path'])
            def moments(index):
                return {k.split('.', 1)[1]: h for k, h in all_h.items() if k.startswith(str(index) + '.')}
            def pairs(index, name):
                return meta['pairs'][f'{index}.{name}']
            values = {'cc': read(CACHE / f'phase3/sensitivity_seed{args.seed}.json')['values']}
        else:
            meta = read(CACHE / f'phase4_opt350/seed{args.seed}/manifest.json')
            def moments(index):
                item = meta['layers'][index]
                path = ROOT / item['moment_path']
                sha = digest(path)
                assert sha == item['moment_sha256']
                record['inputs_sha256'][item['moment_path']] = sha
                return torch.load(path, map_location='cpu', weights_only=True)['h']
            def pairs(index, name):
                return meta['layers'][index]['pairs'][name]
            values = read(CACHE / f'phase4_opt350/seed{args.seed}/sensitivity.json')
        assert meta['status'] == 'completed'
        record['calibration_sha256'] = meta['calibration_sha256']
        original = read(ROOT / ('validation/results/phase3.jsonl' if small else 'validation/results/opt350_phase4.jsonl'), True)
        dense = next(r for r in original if r['status'] == 'completed' and r['config']['recipe'] == 'dense')
        tokenizer = AutoTokenizer.from_pretrained(CACHE / args.model, local_files_only=True, use_fast=False)
        wt = tokenizer('\n\n'.join(pd.read_parquet(CACHE / 'wikitext2/validation.parquet')['text']), return_tensors='pt').input_ids
        hold = read(ROOT / 'validation/phase3_holdout.json')
        c4 = torch.load(ROOT / hold['token_path'], weights_only=True)
        assert digest_tensor(wt) == dense['validation_sha256']
        assert digest_tensor(c4) == dense['heldout_sha256']
        record.update(validation_sha256=digest_tensor(wt), development_c4_sha256=digest_tensor(c4))
        directory = CACHE / 'batch_lower_boundary' / args.model
        directory.mkdir(parents=True, exist_ok=True)
        for ratio in launch['ratios'][args.model]:
            model = OPTForCausalLM.from_pretrained(CACHE / args.model, local_files_only=True,
                torch_dtype=torch.float16, attn_implementation='eager').eval().cuda()
            model.config.use_cache = False
            started = time.perf_counter()
            state, detail = construct(model, {'kind': 'cc_batch_obs', 'budget_ratio': ratio}, {'values': values},
                moments, pairs, model_folder=args.model,
                progress=lambda i: print('LOWER BATCH BLOCK', args.model, args.seed, ratio, i, flush=True))
            torch.cuda.synchronize()
            elapsed = time.perf_counter() - started
            path = directory / f'seed{args.seed}_rho{ratio}.pt'
            if path.exists():
                raise RuntimeError('Preserve lower-batch endpoint')
            torch.save(state, path)
            layout = build_layout(model.config.to_dict(), detail['decoder_shapes'],
                                  {k: v['groups'] for k, v in state.items()}, detail['heads_per_block'])
            assert layout['decoder_tiles'] == detail['decoder_tiles']
            point = {'rho': ratio, 'construction': detail, 'layout': layout,
                     'construction_seconds': elapsed, 'endpoint_path': str(path.relative_to(ROOT)),
                     'endpoint_sha256': digest(path), 'packed_mapping_checks': {}}
            for key, item in state.items():
                point['packed_mapping_checks'][key] = packed_mapping_check(item['weights'].float().numpy(),
                    item['keep'].numpy(), item['groups'])
            del state
            point['validation'] = evaluate(model, wt, 2048)
            point['c4_development'] = evaluate(model, c4.reshape(1, -1), 2048)
            record['points'].append(point)
            save()
            print('LOWER BATCH RESULT', args.model, args.seed, ratio,
                  point['validation']['ppl'], point['c4_development']['ppl'], flush=True)
            del model
            gc.collect()
            torch.cuda.empty_cache()
        record['status'] = 'completed'
    except Exception as exc:
        record.update(status='failed', error=repr(exc), traceback=traceback.format_exc())
        traceback.print_exc()
    record['finished_utc'] = datetime.now(timezone.utc).isoformat()
    save()
    if record['status'] != 'completed':
        raise RuntimeError('Lower-budget failure retained')


if __name__ == '__main__':
    main()
