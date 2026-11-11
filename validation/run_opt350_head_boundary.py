"""Extend only the budget axis of the completed development head/FFN grid."""
import argparse
import gc
import json
import math
from datetime import datetime, timezone
from pathlib import Path
import sys
import time
import traceback
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import pandas as pd
import torch
from transformers import AutoTokenizer
from validation.run_opt350_head_ffn import load_model
from validation.run_opt350 import tile_cap
from validation.run_head_ffn_baseline import choose, head_option
from validation.run_phase4_curves import slice_ffn
from validation.run_opt import CACHE, digest_tensor, evaluate
from validation.prepare_phase3 import digest


@torch.no_grad()
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', type=int, choices=[0, 1, 2], required=True)
    args = parser.parse_args()
    launchpath = ROOT / 'validation/opt350_head_boundary_launch.json'
    launch = json.loads(launchpath.read_text())
    assert launch['status'] == 'frozen' and launch['ratios'] == [.80, .825, .85, .875]
    for name, sha in {**launch['source_sha256'], **launch['asset_sha256']}.items():
        assert digest(ROOT / name) == sha, name
    originalpath = ROOT / f'validation/results/opt350_head_ffn_seed{args.seed}.json'
    original = json.loads(originalpath.read_text())
    assert original['status'] == 'completed' and original['seed'] == args.seed
    assert original['launch_sha256'] == launch['parent_launch_sha256']
    scorepath = ROOT / original['candidate_path']
    assert digest(scorepath) == original['candidate_sha256']
    tables = json.loads(scorepath.read_text())
    assert tables['candidate_lists'] == original['candidate_lists']
    output = ROOT / f'validation/results/opt350_head_boundary_seed{args.seed}.json'
    if output.exists():
        raise RuntimeError('Preserve the additional head-boundary attempt')
    record = {'status': 'running', 'seed': args.seed, 'started_utc': datetime.now(timezone.utc).isoformat(),
              'launch_sha256': digest(launchpath), 'parent_result_sha256': digest(originalpath),
              'parent_launch_sha256': original['launch_sha256'], 'candidate_path': original['candidate_path'],
              'candidate_sha256': original['candidate_sha256'], 'candidate_scores_reused_exactly': True,
              'new_scoring_evaluations': 0, 'development_only': True, 'gradient_recovery': False,
              'confirmation_opened': False, 'points': []}
    output.write_text(json.dumps(record, indent=2) + '\n')
    try:
        torch.set_num_threads(4)
        torch.manual_seed(args.seed)
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        manifestpath = CACHE / f'phase4_opt350/seed{args.seed}/manifest.json'
        manifest = json.loads(manifestpath.read_text())
        assert manifest['status'] == 'completed'
        record['moment_manifest_sha256'] = digest(manifestpath)
        tokenizer = AutoTokenizer.from_pretrained(CACHE / 'opt-350m', local_files_only=True, use_fast=False)
        wt = tokenizer('\n\n'.join(pd.read_parquet(CACHE / 'wikitext2/validation.parquet')['text']), return_tensors='pt').input_ids
        hold = json.loads((ROOT / 'validation/phase3_holdout.json').read_text())
        c4 = torch.load(ROOT / hold['token_path'], weights_only=True)
        assert digest_tensor(wt) == original['validation_sha256']
        assert digest_tensor(c4) == original['development_c4_sha256']
        record.update(validation_sha256=digest_tensor(wt), development_c4_sha256=digest_tensor(c4))
        for rho in launch['ratios']:
            selected = choose(tables['candidate_lists'], tile_cap(rho))
            pure = choose([[c for c in cs if len(c['heads']) == 16] for cs in tables['candidate_lists']], tile_cap(rho))
            assert selected['proxy'] <= pure['proxy'] + 1e-12
            model = load_model()
            start = time.perf_counter()
            for choice, block in zip(selected['choices'], model.model.decoder.layers):
                info = manifest['layers'][choice['block']]
                path = ROOT / info['moment_path']
                assert digest(path) == info['moment_sha256']
                moments = torch.load(path, map_location='cpu', weights_only=True)['h']
                if len(choice['heads']) < 16:
                    head_option(block, moments['self_attn.out_proj'].cuda(), choice['heads'])
                if choice['width'] < 4096:
                    slice_ffn(block, moments['fc2'].cuda(), choice['width'])
                del moments
            shapes = {f'{i}.{name}': list(m.weight.shape) for i, b in enumerate(model.model.decoder.layers)
                      for name, m in b.named_modules() if isinstance(m, torch.nn.Linear)}
            tiles = sum(math.ceil(m / 128) * math.ceil(n / 128) for m, n in shapes.values())
            assert tiles == selected['decoder_tiles'] <= tile_cap(rho)
            endpoint = CACHE / f'opt350_head_ffn/boundary_seed{args.seed}_rho{rho}.pt'
            if endpoint.exists():
                raise RuntimeError('Preserve the additional physical endpoint')
            torch.save({'decoder_state': {n: t.detach().cpu().clone() for n, t in model.state_dict().items()
                        if n.startswith('model.decoder.layers.')}, 'choice': selected,
                        'launch_sha256': digest(launchpath)}, endpoint)
            point = {'rho': rho, 'choice': selected, 'pure_ffn_proxy_control': pure,
                     'endpoint_path': str(endpoint.relative_to(ROOT)), 'endpoint_sha256': digest(endpoint),
                     'construction_seconds': time.perf_counter() - start,
                     'hardware': {'decoder_tiles': tiles, 'shapes': shapes,
                         'heads_per_block': [b.self_attn.num_heads for b in model.model.decoder.layers],
                         'unchanged_head_tiles': 1572, 'unchanged_embedding_projection_tiles': 64},
                     'validation': evaluate(model, wt, 2048),
                     'c4_development': evaluate(model, c4.reshape(1, -1), 2048)}
            record['points'].append(point)
            output.write_text(json.dumps(record, indent=2) + '\n')
            print('HEAD BOUNDARY', args.seed, rho, point['validation']['ppl'], point['c4_development']['ppl'], flush=True)
            del model
            gc.collect()
            torch.cuda.empty_cache()
        record['status'] = 'completed'
    except Exception as exc:
        record.update(status='failed', error=repr(exc), traceback=traceback.format_exc())
        traceback.print_exc()
    record['finished_utc'] = datetime.now(timezone.utc).isoformat()
    output.write_text(json.dumps(record, indent=2) + '\n')
    if record['status'] != 'completed':
        raise RuntimeError('Additional boundary failure retained')


if __name__ == '__main__':
    main()
