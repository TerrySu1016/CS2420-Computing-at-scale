"""Reuse exact head/FFN choices at the declared finer 125M budgets."""
import argparse
from datetime import datetime, timezone
import gc
import json
from pathlib import Path
import sys
import traceback
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import pandas as pd
import torch
from transformers import AutoTokenizer, OPTForCausalLM
from validation.main_construction import construct
from validation.main_cost_layout import build_layout
from validation.prepare_phase3 import digest
from validation.run_opt import CACHE, digest_tensor, evaluate
from validation.run_phase3 import load_cache


@torch.no_grad()
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', type=int, choices=[0, 1, 2], required=True)
    args = parser.parse_args()
    launchpath = ROOT / 'validation/opt125_head_midpoints_launch.json'
    launch = json.loads(launchpath.read_text())
    for name, sha in {**launch['source_sha256'], **launch['asset_sha256']}.items():
        assert digest(ROOT / name) == sha, name
    replay = json.loads((ROOT / 'validation/results/main_replay_opt-125m.json').read_text())
    assert replay['status'] == 'passed' and replay['independent_calibration_opened'] is False
    output = ROOT / f'validation/results/opt125_head_midpoints_seed{args.seed}.json'
    if output.exists():
        raise RuntimeError('Preserve midpoint attempt')
    record = {'status': 'running', 'seed': args.seed, 'launch_sha256': digest(launchpath),
              'started_utc': datetime.now(timezone.utc).isoformat(), 'new_scoring_evaluations': 0,
              'confirmation_opened': False, 'gradient_updates': 0, 'points': []}
    def save():
        output.write_text(json.dumps(record, indent=2) + '\n')
    save()
    try:
        torch.set_num_threads(4)
        torch.manual_seed(args.seed)
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        parentpath = ROOT / f'validation/results/opt125_head_grid_seed{args.seed}.json'
        parent = json.loads(parentpath.read_text())
        assert parent['status'] == 'completed'
        assert digest(ROOT / parent['candidate_path']) == parent['candidate_sha256']
        meta, all_h = load_cache(args.seed)
        record.update(parent_result_sha256=digest(parentpath), candidate_sha256=parent['candidate_sha256'],
            candidate_path=parent['candidate_path'], calibration_sha256=meta['calibration_sha256'],
            moment_manifest_sha256=digest(CACHE / f'phase3/cache_seed{args.seed}.json'))
        def moments(index):
            return {k.split('.', 1)[1]: h for k, h in all_h.items() if k.startswith(str(index) + '.')}
        def pairs(index, name):
            raise AssertionError('Structural construction must not request CC pairs')
        tokenizer = AutoTokenizer.from_pretrained(CACHE / 'opt-125m', local_files_only=True, use_fast=False)
        wt = tokenizer('\n\n'.join(pd.read_parquet(CACHE / 'wikitext2/validation.parquet')['text']), return_tensors='pt').input_ids
        hold = json.loads((ROOT / 'validation/phase3_holdout.json').read_text())
        c4 = torch.load(ROOT / hold['token_path'], weights_only=True)
        assert digest_tensor(wt) == parent['validation_sha256']
        assert digest_tensor(c4) == parent['development_c4_sha256']
        record.update(validation_sha256=digest_tensor(wt), development_c4_sha256=digest_tensor(c4))
        directory = CACHE / 'opt125_head_grid' / 'midpoints'
        directory.mkdir(exist_ok=True)
        for ratio in launch['ratios']:
            model = OPTForCausalLM.from_pretrained(CACHE / 'opt-125m', local_files_only=True,
                torch_dtype=torch.float16, attn_implementation='eager').eval().cuda()
            model.config.use_cache = False
            saved, detail = construct(model, {'kind': 'heads_ffn', 'budget_ratio': ratio},
                {'lists': parent['candidate_lists']}, moments, pairs, model_folder='opt-125m',
                progress=lambda i: print('HEAD MIDPOINT BLOCK', args.seed, ratio, i, flush=True))
            path = directory / f'seed{args.seed}_rho{ratio}.pt'
            if path.exists():
                raise RuntimeError('Preserve midpoint endpoint')
            torch.save(saved, path)
            layout = build_layout(model.config.to_dict(), detail['decoder_shapes'], {}, detail['heads_per_block'])
            assert layout['decoder_tiles'] == detail['decoder_tiles']
            del saved
            point = {'rho': ratio, 'construction': detail, 'layout': layout,
                'endpoint_path': str(path.relative_to(ROOT)), 'endpoint_sha256': digest(path),
                'validation': evaluate(model, wt, 2048), 'c4_development': evaluate(model, c4.reshape(1, -1), 2048)}
            record['points'].append(point)
            save()
            print('HEAD MIDPOINT RESULT', args.seed, ratio, point['validation']['ppl'], point['c4_development']['ppl'], flush=True)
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
        raise RuntimeError('Midpoint failure retained')


if __name__ == '__main__':
    main()
