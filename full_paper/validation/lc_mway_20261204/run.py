"""Finite, resume-safe multi-column LC experiments; all large outputs on C:."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import gc
import hashlib
import json
import math
from pathlib import Path
import shutil
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import pandas as pd
import torch
from transformers import AutoTokenizer
from ccpack.lc_mway import compress, decode, MwayLCLinear, cost_counts
from ccpack.moderate import partial_pairs
from ccpack.mway import partial_mway
from ccpack.torch_methods import ria_groups
from validation.lc_20261201.run import load_model, prepare, allocate, sha, save, ACTIVE, FAMILIES, CACHE
from validation.run_opt import evaluate, digest_tensor


def map_tensors(value, device):
    if torch.is_tensor(value):
        return value.to(device)
    if isinstance(value, dict):
        return {k: map_tensors(v, device) for k, v in value.items()}
    if isinstance(value, list):
        return [map_tensors(v, device) for v in value]
    return value


def source_manifest(out):
    paths = ['ccpack/lc_mway.py', 'validation/lc_mway_20261204/run.py',
             'validation/lc_mway_20261204/PROTOCOL.md', 'ccpack/linear_combination.py',
             'ccpack/mway.py', 'ccpack/moderate.py', 'ccpack/torch_methods.py',
             'validation/lc_20261201/run.py', 'validation/run_opt.py']
    result = {}
    (out/'sources').mkdir(exist_ok=True)
    for name in paths:
        p = ROOT/name; digest = sha(p); result[name] = digest
        destination = out/'sources'/(digest+p.suffix)
        if not destination.exists():
            shutil.copyfile(p, destination)
    return result


def partition(score, pairs, size, model, seed, key, provenance, out):
    if size == 2:
        return pairs, {'kind': 'identical_reference_pairs'}
    historical = CACHE/f'phase4_alpha/a{size}_seed{seed}'/(key+'.json')
    if model == '125m' and historical.exists() and 'moment_sha256' in provenance:
        cached = json.loads(historical.read_text())
        if cached['moment_sha256'] == provenance['moment_sha256']:
            return cached['partition'], {'kind': 'verified_historical_alpha_partition',
                                         'source': str(historical.relative_to(ROOT)), 'sha256': sha(historical)}
    cache = out/'partitions'/f'{model}_a{size}_s{seed}'/(key+'.json')
    identity = digest_tensor(score)
    if cache.exists():
        cached = json.loads(cache.read_text()); assert cached['score_sha256'] == identity
    else:
        start = time.perf_counter()
        p, _ = ria_groups(score, size, name=key, fast=False, lsa=True)
        cached = dict(partition=p, score_sha256=identity, seconds=time.perf_counter()-start)
        save(cache, cached)
    return cached['partition'], {'kind': 'new_ria_partition', 'sha256': sha(cache)}


@torch.no_grad()
def job(args):
    torch.set_num_threads(4); torch.manual_seed(args.seed)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    out = Path(args.output).resolve(); out.mkdir(parents=True, exist_ok=True)
    config = dict(model=args.model, seed=args.seed, rho=args.rho, max_group=args.max_group,
                  representation='axes_plus_full_signed_sums', shared_scale='fixed_one')
    key = f'opt{args.model}_lc_a{args.max_group}_r{args.rho:g}_s{args.seed}'
    path = out/(key+'.json')
    sources = source_manifest(out)
    previous = json.loads(path.read_text()) if path.exists() else None
    if previous and previous['status'] == 'completed':
        assert previous['source_sha256'] == sources, 'Source changed; use a new output directory'
        print('Already completed', key, flush=True); return
    if previous:
        shutil.copyfile(path, out/(key+'.previous.'+str(time.time_ns())+'.json'))
    started = time.perf_counter()
    record = dict(config=config, status='running', started_utc=datetime.now(timezone.utc).isoformat(),
                  source_sha256=sources, no_gradient_retraining=True, development_only=True,
                  gpu=torch.cuda.get_device_name(), torch=torch.__version__,
                  precision='FP32 anchored LS; FP16 coefficients and every prefix pre-add; GPU quality reference only',
                  batch_rows=args.batch_rows, layers=[])
    save(path, record)
    try:
        model, location = load_model(args.model)
        tokenizer = AutoTokenizer.from_pretrained(location, use_fast=False, local_files_only=True)
        tokens = torch.load(CACHE/f'tokens/c4_seed{args.seed}_n128_t2048.pt', weights_only=True)
        c4 = torch.load(CACHE/'tokens/c4_seed38_n64_t2048.pt', weights_only=True)
        wt = tokenizer('\n\n'.join(pd.read_parquet(CACHE/'wikitext2/validation.parquet')['text']), return_tensors='pt').input_ids
        record.update(calibration_sha256=digest_tensor(tokens), heldout_sha256=digest_tensor(c4),
                      validation_sha256=digest_tensor(wt), model_location=str(location))
        shapes = {f'{i}.{n}': list(b.get_submodule(n).weight.shape)
                  for i, b in enumerate(model.model.decoder.layers) for n in FAMILIES}
        unchanged = {n: list(p.shape) for n, p in model.named_parameters() if p.ndim == 2 and
                     (n == 'lm_head.weight' or 'project_in.weight' in n or 'project_out.weight' in n)}
        unchanged['lm_head.weight'] = list(model.lm_head.weight.shape)
        pairs, values, load, provenance = prepare(model, tokens, args.model, args.seed, out/'cache', True)
        record['preparation'] = provenance
        counts, cap, dense = allocate(model, args.rho, values)
        record['allocation'] = counts
        epdir = out/'endpoint_data'/key; epdir.mkdir(parents=True, exist_ok=True)
        eligible_previous = previous if previous and previous['source_sha256'] == sources and previous.get('preparation') == provenance else None
        prior_layers = {r['key']: r for r in eligible_previous['layers']} if eligible_previous else {}
        torch.cuda.reset_peak_memory_stats(); fit_start = time.perf_counter()
        for i, block in enumerate(model.model.decoder.layers):
            moments = load(i)
            for name in ACTIVE:
                keymod = f'{i}.{name}'; module = block.get_submodule(name)
                w = module.weight.detach()
                if counts[keymod] == w.shape[1]:
                    continue
                h = moments[name].to('cuda')
                score = w.float().abs()*h.diag().clamp_min(0).sqrt()
                part, origin = partition(score, pairs[keymod], args.max_group, args.model,
                                         args.seed, keymod, provenance, out)
                groups, keep = (partial_pairs(score, part, counts[keymod]) if args.max_group == 2
                                else partial_mway(score, part, counts[keymod]))
                mask_hash = digest_tensor(keep)
                group_hash = hashlib.sha256(json.dumps(groups, separators=(',', ':')).encode()).hexdigest()
                ep = epdir/(keymod+'.pt')
                old = prior_layers.get(keymod)
                if old and ep.exists() and old['endpoint_sha256'] == sha(ep):
                    assert old['mask_sha256'] == mask_hash and old['group_sha256'] == group_hash
                    endpoint = map_tensors(torch.load(ep, map_location='cpu', weights_only=True), 'cuda')
                    info = {**old, 'resumed_layer': True}
                else:
                    endpoint, info = compress(w, h, groups, keep, batch_rows=args.batch_rows)
                    info.update(key=keymod, mask_sha256=mask_hash, group_sha256=group_hash,
                                partition_origin=origin, effective_weight_sha256=digest_tensor(decode(endpoint)),
                                cost=cost_counts(endpoint), groups=groups)
                    if module.bias is not None:
                        endpoint['bias'] = module.bias.detach().clone()
                    torch.save(map_tensors(endpoint, 'cpu'), ep)
                    info['endpoint_sha256'] = sha(ep)
                    info['endpoint_file'] = ep.relative_to(out).as_posix()
                parent, _, leaf = name.rpartition('.')
                owner = block.get_submodule(parent) if parent else block
                setattr(owner, leaf, MwayLCLinear(endpoint, module.bias).eval())
                record['layers'].append(info)
                save(path, record)
                print('Compressed', keymod, 'group', args.max_group, 'hist', info['cost']['group_size_histogram'],
                      'objective/CC', info['selected_objective_sum']/info['cc_objective_sum'], flush=True)
                del endpoint, module, w, h, score
            del moments
            gc.collect(); torch.cuda.empty_cache()
        torch.cuda.synchronize()
        record['compression_seconds'] = time.perf_counter()-fit_start
        record['search_seconds'] = sum(r['search_seconds'] for r in record['layers'])
        tiles = sum(math.ceil(shapes[k][0]/128)*math.ceil(n/128) for k, n in counts.items())
        head = sum(math.ceil(m/128)*math.ceil(n/128) for m, n in unchanged.values())
        assert tiles == cap
        aggregate = {k: sum(r['cost'][k] for r in record['layers']) for k in
                     ('coefficient_bits', 'direction_bits_minimum', 'input_map_bits', 'candidate_streams', 'prefix_adds_per_token')}
        histogram = Counter()
        for r in record['layers']:
            histogram.update(r['cost']['group_size_histogram'])
        record['hardware'] = dict(tiles=tiles, dense_tiles=dense, unchanged_linear_tiles=head,
                                  whole_linear_tile_ratio=(tiles+head)/(dense+head),
                                  compressed_operator_cost_counts=aggregate, group_size_histogram=dict(histogram),
                                  max_preadd_dependent_stages=max(r['cost']['preadd_max_dependent_stages'] for r in record['layers']),
                                  scope='Tile counts and analytical candidate-bank costs, not synthesized area or measured systolic speedup')
        save(path, record)
        print('Full encoded evaluation', key, flush=True)
        record['validation'] = evaluate(model, wt, 2048); save(path, record)
        record['c4_heldout'] = evaluate(model, c4.reshape(1, -1), 2048)
        assert math.isfinite(record['validation']['ppl']) and math.isfinite(record['c4_heldout']['ppl'])
        record.update(status='completed', peak_allocated_MiB=torch.cuda.max_memory_allocated()/2**20)
        print('RESULT', key, record['validation']['ppl'], record['c4_heldout']['ppl'], flush=True)
    except Exception as exc:
        record.update(status='failed', error=repr(exc), traceback=traceback.format_exc())
        raise
    finally:
        record.update(finished_utc=datetime.now(timezone.utc).isoformat(), total_seconds=time.perf_counter()-started)
        save(path, record)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--model', choices=['125m', '350m', '1.3b'], default='125m')
    parser.add_argument('--max-group', type=int, choices=[2, 4, 8], required=True)
    parser.add_argument('--rho', type=float, default=.75)
    parser.add_argument('--seed', type=int, default=0)
    parser.add_argument('--batch-rows', type=int, default=4)
    parser.add_argument('--output', default='C:/CCResearch/lc_mway_20261204')
    job(parser.parse_args())
