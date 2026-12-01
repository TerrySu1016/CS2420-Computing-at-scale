"""LC-CC on OPT-350M under the existing 350M recipe (development evidence).

Identical to `run_opt350.py --recipe cc_sensitive` (same calibration caches, RIA pairs,
partial_pairs selection, sensitivity allocation, 18,432-tile accounting, evaluation sets) except
that each combined pair may use the streams {x_a, x_b, x_a + c x_b, x_a - c x_b} and the weights
are fitted with ccpack.lc.lc_ls instead of row_ls_dual. CC numbers come from the existing
350M ledgers (run `python validation/run_opt350.py --recipe cc_sensitive --rho R --seed S`).

  python validation/run_lc350.py --rho 0.75 --seed 0
  python validation/compare_lc350.py
"""
import argparse, json, math, sys, time, traceback
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import pandas as pd
import torch
from ccpack.moderate import partial_pairs
from ccpack.lc import combined_pairs, lc_shapes, lc_ls, packed_lc_forward, shape_fractions
from validation import run_opt350 as r350
from validation.run_opt import CACHE, prepare_tokens, digest_tensor, evaluate
from validation.prepare_phase3 import digest

LEDGER = ROOT / 'validation/results/lc350_development.jsonl'


@torch.no_grad()
def compress_lc350(model, counts, meta, c_method='grid', grid_points=41, batch_rows=4, device='cuda',
                   moments_fn=None, log=print):
    """LC for every OPT-350M linear layer whose count is below its width (keys like '3.fc2')."""
    moments_fn = moments_fn or r350.layer_moments
    details = []; verified = False
    for i, b in enumerate(model.model.decoder.layers):
        names = [n for n in r350.NAMES if f'{i}.{n}' in counts]
        if not names:
            continue
        moments = moments_fn(meta, i)
        for name in names:
            module = b.get_submodule(name); w = module.weight.detach().clone(); key = f'{i}.{name}'; count = counts[key]
            if count == w.shape[1]:
                continue
            h = moments[name].to(device).float()
            score = w.float().abs() * h.diag().clamp_min(0).sqrt()
            groups, _ = partial_pairs(score, meta['layers'][i]['pairs'][name], count)
            pairs = combined_pairs(groups).to(device)
            t0 = time.perf_counter()
            da, db, choice, cinfo = lc_shapes(w, h, pairs, method=c_method, grid_points=grid_points, return_info=True)
            cinfo['seconds'] = time.perf_counter() - t0
            exact, diag = lc_ls(w.double(), h, pairs, da, db, batch_rows=batch_rows, return_diagnostics=True)
            assert diag['max_constraint_solve_relative_residual'] < 1e-6, diag
            updated = exact.to(w.dtype)
            rec = {'key': key, 'groups': count, 'combined_pairs': int(len(pairs)), 'c_selection': cinfo,
                   'shape_fractions': shape_fractions(choice), 'weight_sha256': digest_tensor(updated),
                   'max_constraint_solve_relative_residual': diag['max_constraint_solve_relative_residual']}
            if not verified:
                probe = torch.randn((6, w.shape[1]), device=device, dtype=torch.float64)
                torch.testing.assert_close(packed_lc_forward(exact, pairs, da, db, probe), probe @ exact.T, rtol=1e-9, atol=1e-9)
                verified = True; rec['packed_execution_checked'] = True
            module.weight.copy_(updated)
            delta = updated.float() - w.float()
            energy = torch.sum((w.float() @ h) * w.float()).item(); error = torch.sum((delta @ h) * delta).item()
            rec.update(calibration_local_nmse=error / max(energy, 1e-20), calibration_error=error, calibration_energy=energy)
            details.append(rec)
        log('Compressed OPT350 block (LC)', i, flush=True)
    return details


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--rho', type=float, required=True); ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--c-method', choices=['grid', 'refine', 'alternate'], default='grid')
    ap.add_argument('--grid-points', type=int, default=41)
    ap.add_argument('--batch-rows', type=int, default=4, help='lower if the GPU runs out of memory')
    args = ap.parse_args()
    config = {'packing': 'lc', 'recipe': 'cc_sensitive', 'rho': args.rho, 'seed': args.seed}
    if (args.c_method, args.grid_points) != ('grid', 41):
        config.update(c_method=args.c_method, grid_points=args.grid_points)
    if LEDGER.exists() and any(r.get('config') == config and r.get('status') == 'completed' for r in map(json.loads, LEDGER.read_text().splitlines())):
        print('Already recorded', config); return
    torch.set_num_threads(4); torch.manual_seed(args.seed); torch.backends.cuda.matmul.allow_tf32 = False
    tokenizer = r350.AutoTokenizer.from_pretrained(CACHE / 'opt-350m', use_fast=False, local_files_only=True)
    _, calibration, info = prepare_tokens(tokenizer, args.seed, 128, 2048)
    wt = tokenizer('\n\n'.join(pd.read_parquet(CACHE / 'wikitext2/validation.parquet')['text']), return_tensors='pt').input_ids
    hold = json.loads((ROOT / 'validation/phase3_holdout.json').read_text()); c4 = torch.load(ROOT / hold['token_path'], weights_only=True)
    paths = [Path(__file__), ROOT / 'ccpack/lc.py', ROOT / 'validation/run_opt350.py', ROOT / 'validation/prepare_opt350.py']
    rec = {'config': config, 'started_utc': datetime.now(timezone.utc).isoformat(), 'status': 'started', 'model': 'facebook/opt-350m',
           'calibration_sha256': info['token_sha256'], 'validation_sha256': digest_tensor(wt), 'heldout_sha256': digest_tensor(c4),
           'code_sha256': {str(p.relative_to(ROOT)): digest(p) for p in paths}, 'development_only': True, 'no_gradient_retraining': True,
           'precision': 'FP16 weights/inference; FP32 moments; FP64 LC solve; TF32 disabled'}
    try:
        model = r350.OPTForCausalLM.from_pretrained(CACHE / 'opt-350m', torch_dtype=torch.float16, local_files_only=True,
                                                    attn_implementation='eager').eval().to('cuda')
        model.config.use_cache = False
        torch.cuda.reset_peak_memory_stats(); start = time.perf_counter()
        out = r350.DEST / f'seed{args.seed}'; meta = json.loads((out / 'manifest.json').read_text())
        assert meta['status'] == 'completed' and meta['calibration_sha256'] == info['token_sha256']
        sp = out / 'sensitivity.json'
        if not sp.exists():
            raise FileNotFoundError(f'{sp} missing: run  python validation/run_opt350.py --recipe sensitivity --seed {args.seed}')
        values = json.loads(sp.read_text()); assert values['status'] == 'completed'
        counts = r350.allocation('cc_sensitive', args.rho, values); rec['allocation'] = counts
        rec['layers'] = compress_lc350(model, counts, meta, args.c_method, args.grid_points, args.batch_rows)
        rec['compression_seconds'] = time.perf_counter() - start
        shapes = {n: list(p.shape) for n, p in model.named_parameters() if '.layers.' in n and p.ndim == 2}
        tiles = sum(math.ceil(m / 128) * math.ceil(counts[k.split('.layers.', 1)[1].removesuffix('.weight')] / 128) for k, (m, n) in shapes.items())
        assert tiles == r350.tile_cap(args.rho)
        sel = [r['c_selection'] for r in rec['layers']]
        rec['c_selection_summary'] = {k: sum(s[k] for s in sel) for k in ('proxy_select', 'proxy_grid', 'proxy_final', 'seconds')}
        rec['hardware'] = {'tiles': tiles, 'dense_tiles': 18432, 'claim': 'Tile work only; routing and other operators excluded.',
                           'edge_multiply_adds_per_token': 2 * sum(r['combined_pairs'] for r in rec['layers'])}
        rec['pooled_calibration_local_nmse'] = sum(r['calibration_error'] for r in rec['layers']) / sum(r['calibration_energy'] for r in rec['layers'])
        rec['validation'] = evaluate(model, wt, 2048); rec['c4_heldout'] = evaluate(model, c4.reshape(1, -1), 2048)
        rec['peak_allocated_MiB'] = torch.cuda.max_memory_allocated() / 2 ** 20; rec['status'] = 'completed'
        print('RESULT', config, 'WikiText', round(rec['validation']['ppl'], 4), 'C4', round(rec['c4_heldout']['ppl'], 4), flush=True)
    except Exception as e:
        rec.update(status='failed', error=repr(e), traceback=traceback.format_exc()); traceback.print_exc()
    finally:
        rec['finished_utc'] = datetime.now(timezone.utc).isoformat()
        with LEDGER.open('a') as f: f.write(json.dumps(rec) + '\n')
    if rec['status'] != 'completed': raise RuntimeError('Retained failed LC 350M attempt')


if __name__ == '__main__':
    main()
