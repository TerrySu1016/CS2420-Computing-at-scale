"""Build fresh-calibration scores and initializers after the main recipe freezes."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys
import time
import traceback
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import torch
from transformers import OPTForCausalLM
from validation.main_construction import candidate_scores, construct
from validation.prepare_phase3 import digest
from validation.run_opt import CACHE, digest_tensor


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--model', required=True, choices=['opt-125m', 'opt-350m'])
    parser.add_argument('--seed', required=True, type=int, choices=[5, 6, 7])
    parser.add_argument('--stage', required=True, choices=['scores', 'initializer'])
    parser.add_argument('--name')
    args = parser.parse_args()
    launchpath = ROOT / 'validation/main_confirmation_launch.json'
    if not launchpath.exists():
        raise RuntimeError('Freeze the final recipe before opening new calibration')
    launch = json.loads(launchpath.read_text())
    assert launch['status'] == 'frozen' and launch['numerical_recipe_locked'] is True
    assert launch['seeds'] == [5, 6, 7] and args.model in launch['models']
    for name, sha in {**launch['source_sha256'], **launch['asset_sha256']}.items():
        assert digest(ROOT / name) == sha, name
    for source in [Path(__file__), ROOT / 'validation/main_construction.py']:
        assert any((ROOT / name).resolve() == source.resolve() and sha == digest(source)
                   for name, sha in launch['source_sha256'].items())
    designs = [p for p in launch['endpoint_plans'] if p['model_folder'] == args.model and p['seed'] == args.seed]
    supported = ['cc_score_ls', 'cc_batch_obs', 'ffn_quadratic', 'ffn_grid', 'heads_ffn']
    selected = [p for p in designs if p['initializer']['kind'] in supported]
    assert selected, 'No declared supported initializer'
    if args.stage == 'initializer':
        assert args.name and re.fullmatch('[a-z0-9_]+', args.name)
        design = next(p for p in selected if p['name'] == args.name)
    else:
        assert args.name is None
        design = None
    base = CACHE / 'main_confirmation' / args.model / f'seed{args.seed}'
    momentpath = base / 'moments_manifest.json'
    moments = json.loads(momentpath.read_text())
    assert moments['status'] == 'completed' and moments['launch_sha256'] == digest(launchpath)
    assert moments['seed'] == args.seed and moments['model'] == args.model
    meta_path = ROOT / 'validation/main_calibration_data.json'
    assert digest(meta_path) == launch['calibration_manifest_sha256'] == moments['calibration_manifest_sha256']
    group = json.loads(meta_path.read_text())['groups'][str(args.seed)]
    tokenpath = ROOT / group['token_path']
    assert digest(tokenpath) == group['file_sha256'] == moments['calibration_file_sha256']
    scorepath = base / 'candidate_scores.json'
    directory = ROOT / 'validation/results/main_initializers'
    directory.mkdir(exist_ok=True)
    destination = scorepath if args.stage == 'scores' else directory / f'{args.name}.json'
    if destination.exists():
        raise RuntimeError('Preserve prior independent-construction attempt')
    record = {'started_utc': datetime.now(timezone.utc).isoformat(), 'model': args.model, 'seed': args.seed,
              'parent_main_launch_sha256': digest(launchpath), 'design': design, 'stage': args.stage,
              'moment_manifest_sha256': digest(momentpath), 'calibration_manifest_sha256': digest(meta_path),
              'calibration_token_sha256': group['token_sha256'], 'evaluation_data_read': False,
              'status': 'running', 'recipe_complete': False, 'recovery_updates': 0}
    destination.write_text(json.dumps(record, indent=2) + '\n')
    try:
        torch.set_num_threads(4)
        torch.manual_seed(args.seed)
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        folder = CACHE / args.model
        assert digest(folder / 'pytorch_model.bin') == moments['dense_model_sha256']
        model = OPTForCausalLM.from_pretrained(folder, local_files_only=True, torch_dtype=torch.float16,
            attn_implementation='eager').eval().cuda()
        model.config.use_cache = False
        torch.cuda.reset_peak_memory_stats()
        start = time.perf_counter()

        def moment_reader(index):
            info = moments['layers'][index]
            assert info['block'] == index
            path = ROOT / info['moment_path']
            assert digest(path) == info['moment_sha256']
            return torch.load(path, map_location='cpu', weights_only=True)['h']

        def pair_reader(index, name):
            return moments['layers'][index]['pairs'][name]

        def checkpoint(data):
            record['checkpoint'] = data
            destination.write_text(json.dumps(record, indent=2) + '\n')
            print('MAIN CONSTRUCTION', args.model, args.seed, args.stage,
                  data['completed_blocks'] if isinstance(data, dict) else data, flush=True)

        if args.stage == 'scores':
            tokens = torch.load(tokenpath, map_location='cpu', weights_only=True)
            assert list(tokens.shape) == [128, 2048] and digest_tensor(tokens) == group['token_sha256']
            kinds = {p['initializer']['kind'] for p in selected}
            record['scores'] = candidate_scores(model, tokens, moment_reader, pair_reader,
                model_folder=args.model, need_cc=any(k.startswith('cc_') for k in kinds),
                need_ffn=any(k in ['ffn_quadratic', 'ffn_grid', 'heads_ffn'] for k in kinds),
                need_heads='heads_ffn' in kinds, progress=checkpoint)
            record['scored_initializer_kinds'] = sorted(kinds)
        else:
            scores = json.loads(scorepath.read_text())
            assert scores['status'] == 'completed' and scores['parent_main_launch_sha256'] == digest(launchpath)
            assert scores['moment_manifest_sha256'] == digest(momentpath)
            assert design['initializer']['kind'] in scores['scored_initializer_kinds']
            saved, detail = construct(model, design['initializer'], scores['scores'], moment_reader,
                                      pair_reader, model_folder=args.model, progress=checkpoint)
            target_directory = base / 'initializers'
            target_directory.mkdir(exist_ok=True)
            endpoint = target_directory / f'{args.name}.pt'
            if endpoint.exists():
                raise RuntimeError('Preserve initializer artifact')
            torch.save(saved, endpoint)
            record.update(endpoint_path=str(endpoint.relative_to(ROOT)), endpoint_sha256=digest(endpoint),
                          candidate_scores_sha256=digest(scorepath), construction=detail,
                          recipe_complete=design['recovery']['updates'] == 0)
        record.update(status='completed', seconds=time.perf_counter() - start,
                      peak_allocated_MiB=torch.cuda.max_memory_allocated() / 2**20)
        record.pop('checkpoint', None)
    except Exception as exc:
        record.update(status='failed', error=repr(exc), traceback=traceback.format_exc())
        traceback.print_exc()
    record['finished_utc'] = datetime.now(timezone.utc).isoformat()
    destination.write_text(json.dumps(record, indent=2) + '\n')
    if record['status'] != 'completed':
        raise RuntimeError('Independent construction failure retained')


if __name__ == '__main__':
    main()
