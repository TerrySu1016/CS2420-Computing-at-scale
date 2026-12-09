"""Development-only HSP-style prototype with identical-solver pure controls."""
import argparse
import json
import math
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

from ccpack.frontier import tile_cap
from ccpack.hybrid import decode_choices
from validation.prepare_phase3 import digest
from validation.provenance import snapshot
from validation.run_opt import CACHE, digest_tensor, evaluate
from validation.run_phase3 import compress, load_cache
from validation.run_phase4_curves import slice_ffn

LEDGER = ROOT / 'validation/results/hybrid.jsonl'


@torch.no_grad()
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=['graph', 'cc', 'hybrid'], required=True)
    parser.add_argument('--rho', type=float, choices=[.875, .85, .75], required=True)
    args = parser.parse_args()
    config = {**vars(args), 'seed': 0}
    old = list(map(json.loads, LEDGER.read_text().splitlines())) if LEDGER.exists() else []
    if any(r['config'] == config and r['status'] == 'completed' for r in old):
        return
    launch_path = ROOT / 'validation/hybrid_launch.json'
    launch = json.loads(launch_path.read_text())
    plan = next(x for x in launch['allocations'] if x['rho'] == args.rho and x['mode'] == args.mode)
    counts, widths = decode_choices(plan)
    for path, sha in launch['sensitivity_sha256'].items():
        assert digest(ROOT / path) == sha
    if args.mode == 'graph':
        source = ROOT / 'validation/results/phase4_curves.jsonl'
        prior = next(r for r in map(json.loads, source.read_text().splitlines())
                     if r['status'] == 'completed' and r['config']['recipe'] == 'graph_sensitive'
                     and r['config']['seed'] == 0 and r['config']['rho'] == args.rho)
        assert prior['allocation'] == widths
        record = {'config': config, 'status': 'completed', 'record_type': 'explicit_historical_reuse',
                  'allocation': plan, 'source_ledger_sha256': digest(source), 'source_config': prior['config'],
                  'launch_sha256': digest(launch_path),
                  **{k: prior[k] for k in ['hardware', 'validation', 'c4_heldout', 'calibration_sha256',
                                         'heldout_sha256', 'validation_sha256']}}
        with LEDGER.open('a') as stream:
            stream.write(json.dumps(record) + '\n')
        print('Reused exact graph control', args.rho, flush=True)
        return
    torch.set_num_threads(4)
    torch.manual_seed(0)
    np.random.seed(0)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    meta, moments = load_cache(0)
    tokenizer = AutoTokenizer.from_pretrained(CACHE / 'opt-125m', use_fast=False, local_files_only=True)
    wt = tokenizer('\n\n'.join(pd.read_parquet(CACHE / 'wikitext2/validation.parquet')['text']), return_tensors='pt').input_ids
    held = json.loads((ROOT / 'validation/phase3_holdout.json').read_text())
    c4 = torch.load(ROOT / held['token_path'], weights_only=True)
    assert digest_tensor(c4) == held['token_sha256']
    source_paths = [Path(__file__), ROOT / 'ccpack/hybrid.py', ROOT / 'validation/run_phase3.py',
                    ROOT / 'validation/run_phase4_curves.py', ROOT / 'validation/HYBRID_PROTOCOL.md']
    sources = snapshot(source_paths)
    for name, sha in sources.items():
        assert launch['source_sha256'][name] == sha
    record = {'config': config, 'status': 'started', 'record_type': 'new_development_evaluation',
              'started_utc': datetime.now(timezone.utc).isoformat(), 'source_sha256': sources,
              'launch_sha256': digest(launch_path), 'allocation': plan,
              'calibration_sha256': meta['calibration_sha256'], 'heldout_sha256': held['token_sha256'],
              'validation_sha256': digest_tensor(wt), 'moment_sha256': meta['moment_sha256']}
    try:
        model = OPTForCausalLM.from_pretrained(CACHE / 'opt-125m', torch_dtype=torch.float16,
                                              local_files_only=True, attn_implementation='eager').eval().to('cuda')
        model.config.use_cache = False
        torch.cuda.reset_peak_memory_stats()
        start = time.perf_counter()
        record['cc_layers'] = compress(model, counts, meta, moments, False)
        record['graph_layers'] = [{'block': i, **slice_ffn(b, moments[f'{i}.fc2'].to('cuda'), widths[i])}
                                  for i, b in enumerate(model.model.decoder.layers) if widths[i] < 3072]
        cc_keys = {k for k, n in counts.items() if n < (3072 if k.endswith('.fc2') else 768)}
        tiles = 0
        cc_tiles = 0
        shapes = {}
        for i, b in enumerate(model.model.decoder.layers):
            for name in ['self_attn.q_proj', 'self_attn.k_proj', 'self_attn.v_proj', 'self_attn.out_proj', 'fc1', 'fc2']:
                key = f'{i}.{name}'
                m, n = b.get_submodule(name).weight.shape
                if key in cc_keys:
                    n = counts[key]
                    cc_tiles += math.ceil(m / 128) * math.ceil(n / 128)
                shapes[key] = [m, n]
                tiles += math.ceil(m / 128) * math.ceil(n / 128)
        assert tiles == tile_cap(args.rho) == plan['tiles']
        record['hardware'] = {'tiles': tiles, 'head_tiles': 2358, 'effective_shapes': shapes,
                              'cc_operator_tiles': cc_tiles, 'selector_architecture_required': bool(cc_keys),
                              'area_accounting': 'Global alpha-2 provisioning; no per-layer selector area rebate.',
                              'claim': 'Work proxy; additional routing, clock, full MAC and memory costs remain external.'}
        record['compression_seconds'] = time.perf_counter() - start
        record['validation'] = evaluate(model, wt, 2048)
        record['c4_heldout'] = evaluate(model, c4.reshape(1, -1), 2048)
        record['peak_allocated_MiB'] = torch.cuda.max_memory_allocated() / 2**20
        record['status'] = 'completed'
        print('HYBRID RESULT', config, record['validation']['ppl'], record['c4_heldout']['ppl'], flush=True)
    except Exception as error:
        record.update(status='failed', error=repr(error), traceback=traceback.format_exc())
        traceback.print_exc()
    finally:
        record['finished_utc'] = datetime.now(timezone.utc).isoformat()
        with LEDGER.open('a') as stream:
            stream.write(json.dumps(record) + '\n')
    if record['status'] != 'completed':
        raise RuntimeError('Retained failed hybrid attempt')


if __name__ == '__main__':
    main()
