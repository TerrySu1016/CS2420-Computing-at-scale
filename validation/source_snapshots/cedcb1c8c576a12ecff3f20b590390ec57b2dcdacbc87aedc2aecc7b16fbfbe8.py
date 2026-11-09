"""Full-pipeline calibration, grouping and fixed-support compensation controls."""
import argparse
import json
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd
import torch
from transformers import AutoTokenizer, OPTForCausalLM
from ccpack.core import optimize_groups, pack
from ccpack.frontier import cc_counts, graph_widths
from ccpack.moderate import partial_pairs, work_record
from ccpack.torch_methods import row_ls, ria_groups
from validation import run_phase3 as phase3
from validation import run_phase4_curves as curves
from validation.prepare_phase3 import calibrate, digest
from validation.provenance import snapshot
from validation.run_opt import CACHE, prepare_tokens, digest_tensor, evaluate

LEDGER = ROOT / 'validation/results/component_ablations.jsonl'


@torch.no_grad()
def prepare_small(model, tokens, count):
    directory = CACHE / f'phase4_components/n{count}'
    directory.mkdir(parents=True, exist_ok=True)
    meta_path, moment_path = directory / 'cache_seed0.json', directory / 'moments_seed0.pt'
    if meta_path.exists():
        meta = json.loads(meta_path.read_text())
        assert meta['calibration_sha256'] == digest_tensor(tokens)
    else:
        meta = {'seed': 0, 'calibration_sequences': count, 'calibration_sha256': digest_tensor(tokens),
                'pairs': {}, 'pair_seconds': {}}
    if moment_path.exists():
        assert digest(moment_path) == meta['moment_sha256']
        moments = torch.load(moment_path, weights_only=True)['h']
    else:
        start = time.perf_counter()
        moments, counts = calibrate(model, tokens)
        torch.save({'h': moments, 'counts': counts}, moment_path)
        meta.update(moment_sha256=digest(moment_path), moment_path=str(moment_path.relative_to(ROOT)),
                    calibration_seconds=time.perf_counter() - start)
        meta_path.write_text(json.dumps(meta, indent=2))
    if meta.get('status') != 'completed':
        for i, block in enumerate(model.model.decoder.layers):
            for name in ['fc2', 'self_attn.q_proj', 'self_attn.k_proj', 'self_attn.out_proj']:
                key = f'{i}.{name}'
                if key in meta['pairs']:
                    continue
                h = moments[key].to('cuda')
                score = block.get_submodule(name).weight.float().abs() * h.diag().clamp_min(0).sqrt()
                start = time.perf_counter()
                meta['pairs'][key] = ria_groups(score, 2, name=key, fast=False, lsa=True)[0]
                meta['pair_seconds'][key] = time.perf_counter() - start
                meta_path.write_text(json.dumps(meta, indent=2))
        meta['status'] = 'completed'
        meta_path.write_text(json.dumps(meta, indent=2))
    # These globals are redirected only within this separate experiment process.
    phase3.DIRECTORY = directory
    curves.DIRECTORY = directory
    cc = phase3.sensitivity(0, model, tokens, meta, moments)
    graph = curves.graph_sensitivity(0, model, tokens, meta, moments)
    return meta, moments, cc['values'], graph['values']


@torch.no_grad()
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--method', choices=['ria', 'graph', 'fixed', 'swap', 'ria_no_ls'], required=True)
    parser.add_argument('--ncal', type=int, choices=[32, 64, 128], required=True)
    args = parser.parse_args()
    assert args.ncal == 128 or args.method in ['ria', 'graph']
    config = {**vars(args), 'seed': 0, 'rho': .875}
    if LEDGER.exists() and any(r['config'] == config and r['status'] == 'completed'
                               for r in map(json.loads, LEDGER.read_text().splitlines())):
        return
    launch = ROOT / 'validation/component_ablation_launch.json'
    frozen = json.loads(launch.read_text())
    source_paths = [Path(__file__), ROOT / 'ccpack/core.py', ROOT / 'ccpack/torch_methods.py',
                    ROOT / 'validation/run_phase3.py', ROOT / 'validation/run_phase4_curves.py',
                    ROOT / 'validation/prepare_phase3.py', ROOT / 'validation/COMPONENT_ABLATION_PROTOCOL.md']
    sources = snapshot(source_paths)
    for name, sha in sources.items():
        assert frozen['source_sha256'][name] == sha
    if args.ncal == 128 and args.method in ['ria', 'graph']:
        source = ROOT / 'validation/results/phase4_curves.jsonl'
        method = 'cc_sensitive' if args.method == 'ria' else 'graph_sensitive'
        old = next(r for r in map(json.loads, source.read_text().splitlines()) if r['status'] == 'completed'
                   and r['config']['recipe'] == method and r['config']['rho'] == .875 and r['config']['seed'] == 0)
        record = {'config': config, 'record_type': 'explicit_historical_reuse', 'status': 'completed',
                  'source_config': old['config'], 'source_ledger_sha256': digest(source),
                  'launch_sha256': digest(launch),
                  **{k: old[k] for k in ['hardware', 'validation', 'c4_heldout', 'heldout_sha256',
                                        'validation_sha256', 'calibration_sha256']}}
        with LEDGER.open('a') as stream:
            stream.write(json.dumps(record) + '\n')
        return
    torch.set_num_threads(4)
    torch.manual_seed(0)
    np.random.seed(0)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    tokenizer = AutoTokenizer.from_pretrained(CACHE / 'opt-125m', use_fast=False, local_files_only=True)
    _, all_tokens, _ = prepare_tokens(tokenizer, 0, 128, 2048)
    tokens = all_tokens[:args.ncal]
    wt = tokenizer('\n\n'.join(pd.read_parquet(CACHE / 'wikitext2/validation.parquet')['text']), return_tensors='pt').input_ids
    held = json.loads((ROOT / 'validation/phase3_holdout.json').read_text())
    c4 = torch.load(ROOT / held['token_path'], weights_only=True)
    assert digest_tensor(c4) == held['token_sha256']
    record = {'config': config, 'started_utc': datetime.now(timezone.utc).isoformat(), 'source_sha256': sources,
              'launch_sha256': digest(launch), 'heldout_sha256': held['token_sha256'],
              'validation_sha256': digest_tensor(wt), 'calibration_sha256': digest_tensor(tokens)}
    try:
        model = OPTForCausalLM.from_pretrained(CACHE / 'opt-125m', torch_dtype=torch.float16,
                                              local_files_only=True, attn_implementation='eager').eval().to('cuda')
        model.config.use_cache = False
        torch.cuda.reset_peak_memory_stats()
        if args.ncal < 128:
            meta, moments, cc, graph = prepare_small(model, tokens, args.ncal)
        else:
            meta, moments = phase3.load_cache(0)
            cc = json.loads((CACHE / 'phase3/sensitivity_seed0.json').read_text())['values']
            graph = json.loads((CACHE / 'phase4/graph_sensitivity_seed0.json').read_text())['values']
        assert meta['calibration_sha256'] == record['calibration_sha256']
        record['moment_sha256'] = meta['moment_sha256']
        start = time.perf_counter()
        if args.method == 'graph':
            widths = graph_widths(4536, graph)
            record['allocation'] = widths
            record['layers'] = [{'block': i, **curves.slice_ffn(b, moments[f'{i}.fc2'].to('cuda'), widths[i])}
                                for i, b in enumerate(model.model.decoder.layers)]
            record['hardware'] = {'tiles': 4536, 'head_tiles': 2358}
        else:
            counts = cc_counts(4536, cc)
            record['allocation'] = counts
            details = []
            verified = False
            for key, count in counts.items():
                layer = phase3.module(model, key)
                w = layer.weight.detach().clone()
                if count == w.shape[1]:
                    continue
                h = moments[key].to('cuda')
                score = w.float().abs() * h.diag().clamp_min(0).sqrt()
                pairs = meta['pairs'][key]
                group_record = {}
                if args.method in ['fixed', 'swap']:
                    pairs = [list(range(i, i + 2)) for i in range(0, w.shape[1], 2)]
                    if args.method == 'swap':
                        pairs, group_record = optimize_groups(score.square().cpu().numpy(), pairs,
                                                             proposals=4 * w.shape[1], seed=0)
                groups, keep = partial_pairs(score, pairs, count)
                updated = w * keep if args.method == 'ria_no_ls' else row_ls(w, h, keep)
                assert torch.isfinite(updated).all() and torch.all(updated[~keep] == 0)
                if not verified:
                    packed, _ = pack(updated.float().cpu().numpy(), groups, allowed=keep.cpu().numpy())
                    probe = np.random.default_rng(2420).normal(size=(w.shape[1], 4)).astype('float32')
                    np.testing.assert_allclose(packed.matmul(probe), updated.float().cpu().numpy() @ probe,
                                               rtol=3e-4, atol=8e-5)
                    verified = True
                layer.weight.copy_(updated)
                details.append({'key': key, 'mask_sha256': digest_tensor(keep), 'weight_sha256': digest_tensor(updated),
                                'groups': groups, 'grouping_diagnostics': group_record})
            record['layers'] = details
            record['hardware'] = work_record(counts, 'cc')
            record['reference_execution_checked'] = verified
        record['compression_seconds'] = time.perf_counter() - start
        record['validation'] = evaluate(model, wt, 2048)
        record['c4_heldout'] = evaluate(model, c4.reshape(1, -1), 2048)
        record['peak_allocated_MiB'] = torch.cuda.max_memory_allocated() / 2**20
        record['status'] = 'completed'
        print('ABLATION RESULT', config, record['validation']['ppl'], record['c4_heldout']['ppl'], flush=True)
    except Exception as error:
        record.update(status='failed', error=repr(error), traceback=traceback.format_exc())
        traceback.print_exc()
    finally:
        record['finished_utc'] = datetime.now(timezone.utc).isoformat()
        with LEDGER.open('a') as stream:
            stream.write(json.dumps(record) + '\n')
    if record['status'] != 'completed':
        raise RuntimeError('Retained failed component ablation')


if __name__ == '__main__':
    main()
