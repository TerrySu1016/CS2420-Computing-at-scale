"""Construct independent moments only after the final recipe launch is sealed."""
import argparse, json, sys, time, traceback
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import torch
from transformers import OPTForCausalLM
from ccpack.torch_methods import ria_groups
from validation.layerwise_calibration import iter_opt_moments
from validation.prepare_phase3 import digest
from validation.provenance import snapshot
from validation.run_opt import CACHE, digest_tensor


@torch.no_grad()
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--model', choices=['opt-125m', 'opt-350m'], required=True)
    parser.add_argument('--seed', choices=[5, 6, 7], type=int, required=True)
    args = parser.parse_args()
    launch_path = ROOT / 'validation/main_confirmation_launch.json'
    if not launch_path.exists():
        raise RuntimeError('Final recipe and comparator launch must be frozen before opening new calibration')
    launch = json.loads(launch_path.read_text())
    assert launch['status'] == 'frozen' and launch['numerical_recipe_locked'] is True
    assert args.model in launch['models'] and args.seed in launch['seeds']
    assert launch['seeds'] == [5, 6, 7]
    for name, sha in {**launch['source_sha256'], **launch['asset_sha256']}.items():
        assert digest(ROOT / name) == sha, name
    assert launch['source_sha256'].get(str(Path(__file__).relative_to(ROOT))) == digest(Path(__file__))
    metadata_path = ROOT / 'validation/main_calibration_data.json'
    assert digest(metadata_path) == launch['calibration_manifest_sha256']
    metadata = json.loads(metadata_path.read_text())
    group = metadata['groups'][str(args.seed)]
    path = ROOT / group['token_path']
    assert digest(path) == group['file_sha256']
    directory = CACHE / 'main_confirmation' / args.model / f'seed{args.seed}'
    if directory.exists():
        raise RuntimeError('Preserve independent-construction attempt; inspect a failure before retrying')
    directory.mkdir(parents=True)
    record = {'started_utc': datetime.now(timezone.utc).isoformat(), 'model': args.model, 'seed': args.seed,
              'launch_sha256': digest(launch_path), 'calibration_manifest_sha256': digest(metadata_path),
              'calibration_file_sha256': group['file_sha256'], 'calibration_token_sha256': group['token_sha256'],
              'source_sha256': snapshot([Path(__file__), ROOT / 'validation/layerwise_calibration.py',
                                         ROOT / 'ccpack/torch_methods.py']), 'layers': [],
              'evaluation_documents_read': False}
    destination = directory / 'moments_manifest.json'
    try:
        torch.set_num_threads(4)
        torch.manual_seed(args.seed)
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        tokens = torch.load(path, map_location='cpu', weights_only=True)
        assert digest_tensor(tokens) == group['token_sha256'] and list(tokens.shape) == [128, 2048]
        model = OPTForCausalLM.from_pretrained(CACHE / args.model, local_files_only=True,
                    torch_dtype=torch.float16, attn_implementation='eager').eval().cuda()
        model.config.use_cache = False
        record['dense_model_sha256'] = digest(CACHE / args.model / 'pytorch_model.bin')
        torch.cuda.reset_peak_memory_stats()
        start = time.perf_counter()
        for index, moments, counts in iter_opt_moments(model, tokens, device='cuda'):
            moment_path = directory / f'layer{index}.pt'
            torch.save({'h': moments, 'counts': counts}, moment_path)
            pairs, timings = {}, {}
            for name in ['fc2', 'self_attn.q_proj', 'self_attn.k_proj', 'self_attn.out_proj']:
                weight = model.model.decoder.layers[index].get_submodule(name).weight
                score = weight.float().abs() * moments[name].diag().clamp_min(0).sqrt().cuda()
                begin = time.perf_counter()
                pairs[name], _ = ria_groups(score, 2, name=f'{index}.{name}', fast=False, lsa=True)
                timings[name] = time.perf_counter() - begin
                del score
            record['layers'].append({'block': index, 'moment_path': str(moment_path.relative_to(ROOT)),
                'moment_sha256': digest(moment_path), 'pairs': pairs, 'group_seconds': timings,
                'counts': counts, 'zero_moment_diagonals': {k: int((h.diag() == 0).sum()) for k, h in moments.items()}})
            destination.write_text(json.dumps({**record, 'status': 'checkpoint'}, indent=2) + '\n')
            print('INDEPENDENT MOMENTS', args.model, args.seed, index, time.perf_counter() - start, flush=True)
        record.update(status='completed', seconds=time.perf_counter() - start,
                      peak_allocated_MiB=torch.cuda.max_memory_allocated() / 2**20)
    except Exception as exc:
        record.update(status='failed', error=repr(exc), traceback=traceback.format_exc())
        traceback.print_exc()
    record['finished_utc'] = datetime.now(timezone.utc).isoformat()
    destination.write_text(json.dumps(record, indent=2) + '\n')
    if record['status'] != 'completed':
        raise RuntimeError('Independent construction failure preserved')


if __name__ == '__main__':
    main()
