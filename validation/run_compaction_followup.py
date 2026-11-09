"""Physical compaction and matched-control robustness, in an isolated ledger."""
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
from ccpack.hybrid import decode_choices
from ccpack.moderate import partial_pairs
from ccpack.producer_compaction import compact_ffn, relative_error
from validation.prepare_phase3 import digest
from validation.run_opt import CACHE, digest_tensor, evaluate
from validation.run_phase3 import compress as compress125, load_cache
from validation.run_phase4_curves import slice_ffn
from validation import run_opt350 as opt350

LEDGER = ROOT / 'validation/results/compaction_followup.jsonl'
LAUNCH = ROOT / 'validation/compaction_followup_launch.json'
NAMES = opt350.NAMES


def rows(path):
    return [json.loads(s) for s in path.read_text().splitlines()] if path.exists() else []


def append(record):
    record['finished_utc'] = datetime.now(timezone.utc).isoformat()
    with LEDGER.open('a', encoding='utf8') as stream:
        stream.write(json.dumps(record) + '\n')


def prior_result(config):
    model, mode, rho, seed = (config[k] for k in ['model', 'mode', 'rho', 'seed'])
    if model == 'opt350':
        path = ROOT / 'validation/results/opt350_refined.jsonl'
        predicate = lambda r: r['config'] == {'recipe': 'cc_sensitive', 'rho': rho, 'seed': seed}
    elif seed == 0:
        path = ROOT / 'validation/results/hybrid.jsonl'
        predicate = lambda r: r['config'] == {'mode': mode, 'rho': rho, 'seed': 0}
    elif mode == 'graph':
        path = ROOT / 'validation/results/phase4_curves.jsonl'
        predicate = lambda r: all(r['config'][k] == v for k, v in
                                  {'recipe': 'graph_sensitive', 'rho': rho, 'seed': seed}.items())
    else:
        return None
    row = next(r for r in rows(path) if r['status'] == 'completed' and predicate(r))
    return row, path


def hardware(model, counts, model_name):
    shapes, tiles = {}, 0
    for i, block in enumerate(model.model.decoder.layers):
        for name in NAMES:
            m, n = block.get_submodule(name).weight.shape
            effective_n = min(n, counts[f'{i}.{name}'])
            shapes[f'{i}.{name}'] = [m, effective_n]
            tiles += math.ceil(m / 128) * math.ceil(effective_n / 128)
    return {'tiles': tiles, 'effective_shapes': shapes,
            'unchanged_linear_tiles': 2358 if model_name == 'opt125' else 1636,
            'claim': 'Dimensioned packed linear tile work; not GPU or measured array cycles.'}


@torch.no_grad()
def build(model, args, plan):
    support = {}
    if args.model == 'opt125':
        meta, moments = load_cache(args.seed)
        counts, widths = decode_choices(plan['allocation'])
        for i, block in enumerate(model.model.decoder.layers):
            key = f'{i}.fc2'
            if counts[key] < block.fc2.in_features:
                score = block.fc2.weight.float().abs() * moments[key].diag().to('cuda').clamp_min(0).sqrt()
                groups, keep = partial_pairs(score, meta['pairs'][key], counts[key])
                support[i] = (groups, keep.cpu())
        details = compress125(model, counts, meta, moments, False)
        for i, (_, keep) in support.items():
            result = next(x for x in details if x['key'] == f'{i}.fc2')
            assert digest_tensor(keep) == result['mask_sha256']
        graph = [{'block': i, **slice_ffn(b, moments[f'{i}.fc2'].to('cuda'), widths[i])}
                 for i, b in enumerate(model.model.decoder.layers) if widths[i] < 3072]
        return counts, support, meta['calibration_sha256'], {'cc': details, 'graph': graph}
    out = opt350.DEST / f'seed{args.seed}'
    meta = json.loads((out / 'manifest.json').read_text())
    values = json.loads((out / 'sensitivity.json').read_text())
    counts = opt350.allocation('cc_sensitive', args.rho, values)
    assert counts == plan['allocation']
    for i, block in enumerate(model.model.decoder.layers):
        key = f'{i}.fc2'
        if counts[key] < block.fc2.in_features:
            moments = opt350.layer_moments(meta, i)
            score = block.fc2.weight.float().abs() * moments['fc2'].diag().to('cuda').clamp_min(0).sqrt()
            groups, keep = partial_pairs(score, meta['layers'][i]['pairs']['fc2'], counts[key])
            support[i] = (groups, keep.cpu())
    details = opt350.compress(model, 'cc_sensitive', counts, meta)
    for i, (_, keep) in support.items():
        result = next(x for x in details if x['key'] == f'{i}.fc2')
        assert digest_tensor(keep) == result['mask_sha256']
    return counts, support, meta['calibration_sha256'], {'cc': details, 'graph': []}


@torch.no_grad()
def main():
    p = argparse.ArgumentParser()
    p.add_argument('--model', choices=['opt125', 'opt350'], required=True)
    p.add_argument('--mode', choices=['cc', 'hybrid', 'graph'], required=True)
    p.add_argument('--rho', type=float, required=True)
    p.add_argument('--seed', type=int, required=True)
    args = p.parse_args()
    config = vars(args)
    launch = json.loads(LAUNCH.read_text())
    plan = next(x for x in launch['plans'] if x['config'] == config)
    for name, sha in {**launch['source_sha256'], **plan['asset_sha256']}.items():
        assert digest(ROOT / name) == sha, name
    existing = [r for r in rows(LEDGER) if r['status'] == 'completed']
    parent_config = {**config, 'variant': 'parent'}
    compact_config = {**config, 'variant': 'compact'}
    parent = next((r for r in existing if r['config'] == parent_config), None)
    provenance = {'launch_sha256': digest(LAUNCH), 'source_sha256': launch['source_sha256'],
                  'development_only': True, 'allocation': plan['allocation']}
    if parent is None:
        historical = prior_result(config)
        if historical:
            prior, path = historical
            if args.model == 'opt125':
                _, widths = decode_choices(plan['allocation'])
                if args.mode == 'graph' and args.seed != 0:
                    assert prior['allocation'] == widths
                else:
                    assert prior['allocation'] == plan['allocation']
            else:
                assert prior['allocation'] == plan['allocation']
            parent = {**provenance, 'config': parent_config, 'status': 'completed',
                      'record_type': 'explicit_historical_reuse',
                      'source_ledger': str(path.relative_to(ROOT)), 'source_ledger_sha256': digest(path),
                      'source_config': prior['config'],
                      **{k: prior[k] for k in ['hardware', 'validation', 'c4_heldout',
                                              'calibration_sha256', 'heldout_sha256', 'validation_sha256']}}
            append(parent)
    if args.mode == 'graph':
        assert parent is not None
        print('Reused exact graph restriction', config, flush=True)
        return
    if any(r['config'] == compact_config for r in existing):
        print('Already completed', compact_config, flush=True)
        return
    torch.set_num_threads(4)
    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    folder = CACHE / ('opt-125m' if args.model == 'opt125' else 'opt-350m')
    tokenizer = AutoTokenizer.from_pretrained(folder, use_fast=False, local_files_only=True)
    wt = tokenizer('\n\n'.join(pd.read_parquet(CACHE / 'wikitext2/validation.parquet')['text']),
                   return_tensors='pt').input_ids
    hold = json.loads((ROOT / 'validation/phase3_holdout.json').read_text())
    c4 = torch.load(ROOT / hold['token_path'], weights_only=True)
    calibration = torch.load(CACHE / f'tokens/c4_seed{args.seed}_n128_t2048.pt', weights_only=True)
    assert digest_tensor(c4) == hold['token_sha256']
    record = {**provenance, 'config': compact_config, 'status': 'started',
              'record_type': 'new_development_evaluation',
              'started_utc': datetime.now(timezone.utc).isoformat(),
              'heldout_sha256': digest_tensor(c4), 'validation_sha256': digest_tensor(wt),
              'calibration_sha256': digest_tensor(calibration)}
    try:
        model = OPTForCausalLM.from_pretrained(folder, torch_dtype=torch.float16,
                                              local_files_only=True, attn_implementation='eager').eval().to('cuda')
        model.config.use_cache = False
        torch.cuda.reset_peak_memory_stats()
        start = time.perf_counter()
        counts, support, calib_sha, details = build(model, args, plan)
        assert calib_sha == record['calibration_sha256']
        parent_hw = hardware(model, counts, args.model)
        if parent is None:
            parent = {**record, 'config': parent_config, 'layers': details,
                      'hardware': parent_hw, 'validation': evaluate(model, wt, 2048),
                      'c4_heldout': evaluate(model, c4.reshape(1, -1), 2048), 'status': 'completed'}
            append(parent)
            print('PARENT RESULT', config, parent['validation']['ppl'], parent['c4_heldout']['ppl'], flush=True)
        else:
            assert parent_hw['tiles'] == parent['hardware']['tiles']
            for key in ['calibration_sha256', 'heldout_sha256', 'validation_sha256']:
                assert parent[key] == record[key]
        # A calibration probe checks finite precision before the full development evaluation.
        before_logits = model(calibration[:1].to('cuda'), use_cache=False).logits.detach().cpu()
        compact_layers = []
        for i, (groups, keep) in support.items():
            b = model.model.decoder.layers[i]
            result = compact_ffn(b, groups, keep.to('cuda'))
            result.update(block=i, up_weight_sha256=digest_tensor(b.fc1.weight),
                          down_weight_sha256=digest_tensor(b.fc2.weight))
            compact_layers.append(result)
        after_logits = model(calibration[:1].to('cuda'), use_cache=False).logits.detach().cpu()
        error = relative_error(after_logits, before_logits)
        record['calibration_logit_check'] = error
        assert error['relative_l2'] <= .002, error
        del before_logits, after_logits
        record['compact_layers'] = compact_layers
        record['parent_layers'] = details
        record['hardware'] = hardware(model, counts, args.model)
        record['removed_fc1_tiles'] = sum(r['removed_fc1_tiles'] for r in compact_layers)
        assert parent_hw['tiles'] - record['hardware']['tiles'] == record['removed_fc1_tiles']
        record['compression_and_checks_seconds'] = time.perf_counter() - start
        record['validation'] = evaluate(model, wt, 2048)
        record['c4_heldout'] = evaluate(model, c4.reshape(1, -1), 2048)
        record['ppl_ratios_to_parent'] = {split: record[split]['ppl'] / parent[split]['ppl']
                                           for split in ['validation', 'c4_heldout']}
        record['equivalence_gate_passed'] = all(abs(math.log(r)) <= .001
                                               for r in record['ppl_ratios_to_parent'].values())
        record['peak_allocated_MiB'] = torch.cuda.max_memory_allocated() / 2**20
        record['status'] = 'completed'
        print('COMPACT RESULT', config, record['hardware']['tiles'], record['validation']['ppl'],
              record['c4_heldout']['ppl'], record['ppl_ratios_to_parent'], flush=True)
    except Exception as error:
        record.update(status='failed', error=repr(error), traceback=traceback.format_exc())
        traceback.print_exc()
    finally:
        append(record)
    if record['status'] != 'completed' or not record.get('equivalence_gate_passed'):
        raise RuntimeError('Retained failed execution or numerical-equivalence gate; inspect before continuing')


if __name__ == '__main__':
    main()
