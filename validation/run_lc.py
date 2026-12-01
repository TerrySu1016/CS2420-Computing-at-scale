"""LC-CC vs select-CC on OPT-125M under the Phase-4 fair recipe; development evidence.

Identical to run_phase4_curves.py --recipe cc_sensitive (same calibration moments,
RIA pair partition, partial_pairs selection, sensitivity allocation, integer tile
budget, evaluation sets) except the per-pair cell may use one of four streams
{x_a, x_b, x_a + c x_b, x_a - c x_b} instead of two. Tile work is unchanged.

  python validation/run_lc.py --packing dense --seed 0
  python validation/run_lc.py --packing cc --rho 0.75 --seed 0     # re-derives the historical CC point
  python validation/run_lc.py --packing lc --rho 0.75 --seed 0
"""
import argparse, json, math, sys, time, traceback
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd
import torch
from ccpack.frontier import cc_counts, tile_cap
from ccpack.moderate import work_record
from ccpack.torch_methods import row_ls
from ccpack.lc import combined_pairs, lc_shapes, lc_ls, packed_lc_forward, shape_fractions
from validation.run_opt import CACHE, digest_tensor
from validation.prepare_phase3 import DIRECTORY, digest
from validation.run_phase3 import module, load_cache, score_and_mask

LEDGER = ROOT / 'validation/results/lc_development.jsonl'


@torch.no_grad()
def compress_packed(model, counts, meta, moments, packing, device='cuda', log=print, c_method='grid', grid_points=41):
    """Compress every layer with count < width. packing: 'cc' (row_ls) or 'lc'; c_method/grid_points: see ccpack.lc.lc_shapes."""
    records = []; verified = False
    for key, count in counts.items():
        layer = module(model, key); m, n = layer.weight.shape
        if count == n:
            continue
        w = layer.weight.detach().clone(); h = moments[key].to(device).float()
        groups, keep = score_and_mask(model, key, h, meta['pairs'][key], count)
        rec = {'key': key, 'shape': [m, n], 'groups': count, 'combined_pairs': n - count}
        if packing == 'cc':
            updated = row_ls(w, h, keep)
            assert torch.all(updated[~keep] == 0)
        else:
            pairs = combined_pairs(groups).to(device)
            t0 = time.perf_counter()
            da, db, choice, cinfo = lc_shapes(w, h, pairs, method=c_method, grid_points=grid_points, return_info=True)
            cinfo['seconds'] = time.perf_counter() - t0
            exact, diag = lc_ls(w.double(), h, pairs, da, db, return_diagnostics=True)
            assert diag['max_constraint_solve_relative_residual'] < 1e-6, diag
            updated = exact.to(w.dtype)
            if not verified:   # execute one layer the way the array would (FP64 solution, exact check)
                probe = torch.randn((6, n), device=device, dtype=torch.float64)
                torch.testing.assert_close(packed_lc_forward(exact, pairs, da, db, probe),
                                           probe @ exact.T, rtol=1e-9, atol=1e-9)
                verified = True; rec['packed_execution_checked'] = True
            # storing the effective weight in the model dtype rounds w_b = c*w_a slightly; record it
            probe = torch.randn((6, n), device=device, dtype=torch.float64)
            ref = probe @ exact.T
            rec['storage_cast_relative_output_error'] = float((probe @ updated.double().T - ref).norm() / ref.norm())
            mixed = choice >= 2
            rec.update(shape_fractions=shape_fractions(choice),
                       pairs_using_mixed_streams=float(mixed.any(0).double().mean()),
                       max_constraint_solve_relative_residual=diag['max_constraint_solve_relative_residual'],
                       c_selection=cinfo)
        layer.weight.copy_(updated)
        delta = updated.float() - w.float()
        energy = torch.sum((w.float() @ h) * w.float()).item(); error = torch.sum((delta @ h) * delta).item()
        rec.update(calibration_local_nmse=error / max(energy, 1e-20), calibration_error=error,
                   calibration_energy=energy, effective_weight_sha256=digest_tensor(updated))
        records.append(rec); log('Compressed', key, packing, count, f"nmse={rec['calibration_local_nmse']:.4g}")
    return records


def lc_bits(counts):
    """Extra storage for LC versus select-CC: 2-bit stream index per pair cell (CC: 1 bit) and one FP16 c per pair."""
    from ccpack.moderate import matrix_shape
    cells = sum(matrix_shape(k.split('.', 1)[1])[0] * (matrix_shape(k.split('.', 1)[1])[1] - g) for k, g in counts.items())
    pairs = sum(matrix_shape(k.split('.', 1)[1])[1] - g for k, g in counts.items())
    return {'lc_stream_index_bits': 2 * cells, 'cc_selector_bits': cells, 'lc_scale_bits_fp16': 16 * pairs,
            'edge_multiply_adds_per_token': 2 * pairs}


def main():
    from transformers import AutoTokenizer, OPTForCausalLM
    from validation.run_opt import prepare_tokens, evaluate
    ap = argparse.ArgumentParser()
    ap.add_argument('--packing', choices=['dense', 'cc', 'lc'], required=True)
    ap.add_argument('--rho', type=float, default=1.0)
    ap.add_argument('--seed', type=int, required=True)
    ap.add_argument('--allocation', choices=['sensitive', 'fixed'], default='sensitive')
    ap.add_argument('--c-method', choices=['grid', 'refine', 'alternate'], default='grid')
    ap.add_argument('--grid-points', type=int, default=41)
    args = ap.parse_args()
    config = {k: v for k, v in vars(args).items() if k not in ('c_method', 'grid_points')}
    if args.packing == 'lc' and (args.c_method, args.grid_points) != ('grid', 41):  # default keeps v1 ledger keys
        config.update(c_method=args.c_method, grid_points=args.grid_points)
    if args.packing == 'dense': config.update(rho=1.0, allocation=None)
    else: config['tile_cap'] = tile_cap(args.rho)
    done = [json.loads(l) for l in LEDGER.read_text().splitlines()] if LEDGER.exists() else []
    if any(r.get('config') == config and r.get('status') == 'completed' for r in done):
        print('Already recorded', config); return
    torch.set_num_threads(4); torch.manual_seed(args.seed); np.random.seed(args.seed)
    torch.backends.cuda.matmul.allow_tf32 = False; torch.backends.cudnn.allow_tf32 = False
    tokenizer = AutoTokenizer.from_pretrained(CACHE / 'opt-125m', use_fast=False, local_files_only=True)
    _, calibration, info = prepare_tokens(tokenizer, args.seed, 128, 2048)
    held = json.loads((ROOT / 'validation/phase3_holdout.json').read_text())
    c4 = torch.load(ROOT / held['token_path'], weights_only=True); assert digest_tensor(c4) == held['token_sha256']
    text = pd.read_parquet(CACHE / 'wikitext2/validation.parquet')['text'].tolist()
    wt = tokenizer('\n\n'.join(text), return_tensors='pt').input_ids
    paths = [Path(__file__), ROOT / 'ccpack/lc.py', ROOT / 'ccpack/torch_methods.py', ROOT / 'ccpack/frontier.py', ROOT / 'validation/run_phase3.py']
    rec = {'config': config, 'started_utc': datetime.now(timezone.utc).isoformat(), 'record_type': 'lc_development',
           'calibration_sha256': info['token_sha256'], 'heldout_sha256': held['token_sha256'],
           'validation_sha256': digest_tensor(wt), 'code_sha256': {str(p.relative_to(ROOT)): digest(p) for p in paths},
           'no_gradient_retraining': True}
    try:
        model = OPTForCausalLM.from_pretrained(CACHE / 'opt-125m', torch_dtype=torch.float16, local_files_only=True,
                                               attn_implementation='eager').eval().to('cuda')
        model.config.use_cache = False
        torch.cuda.reset_peak_memory_stats(); start = time.perf_counter()
        if args.packing != 'dense':
            meta, moments = load_cache(args.seed); assert meta['calibration_sha256'] == info['token_sha256']
            rec['moment_sha256'] = meta['moment_sha256']
            scores = None
            if args.allocation == 'sensitive':
                sp = DIRECTORY / f'sensitivity_seed{args.seed}.json'
                if not sp.exists():
                    raise FileNotFoundError(f'{sp} missing: run  python validation/run_phase3.py --recipe sensitivity --seed {args.seed}')
                sens = json.loads(sp.read_text()); assert sens['moment_sha256'] == meta['moment_sha256']
                scores = sens['values']; rec['sensitivity_sha256'] = digest(sp)
            counts = cc_counts(tile_cap(args.rho), scores); rec['allocation'] = counts
            rec['layers'] = compress_packed(model, counts, meta, moments, args.packing,
                                            c_method=args.c_method, grid_points=args.grid_points)
            rec['hardware'] = work_record(counts, 'cc'); assert rec['hardware']['tiles'] == tile_cap(args.rho)
            if args.packing == 'lc':
                rec['hardware']['lc_extra'] = lc_bits(counts)
                sel = [r['c_selection'] for r in rec['layers'] if 'c_selection' in r]
                rec['c_selection_summary'] = {'proxy_select': sum(s['proxy_select'] for s in sel), 'proxy_grid': sum(s['proxy_grid'] for s in sel),
                                              'proxy_final': sum(s['proxy_final'] for s in sel), 'seconds': sum(s['seconds'] for s in sel)}
            rec['pooled_calibration_local_nmse'] = (sum(r['calibration_error'] for r in rec['layers'])
                                                    / sum(r['calibration_energy'] for r in rec['layers']))
        torch.cuda.synchronize(); rec['compression_seconds'] = time.perf_counter() - start
        rec['validation'] = evaluate(model, wt, 2048); rec['c4_heldout'] = evaluate(model, c4.reshape(1, -1), 2048)
        rec['peak_allocated_MiB'] = torch.cuda.max_memory_allocated() / 2 ** 20; rec['status'] = 'completed'
        print('RESULT', config, 'WikiText', round(rec['validation']['ppl'], 4), 'C4', round(rec['c4_heldout']['ppl'], 4), flush=True)
    except Exception as error:
        rec.update(status='failed', error=repr(error), traceback=traceback.format_exc()); traceback.print_exc()
    finally:
        rec['finished_utc'] = datetime.now(timezone.utc).isoformat()
        with LEDGER.open('a') as f: f.write(json.dumps(rec) + '\n')
    if rec.get('status') != 'completed': raise RuntimeError('Retained failed LC attempt')


if __name__ == '__main__':
    main()
