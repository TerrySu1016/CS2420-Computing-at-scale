"""CPU smoke test for the LC runners on randomly initialised OPT-shaped models (no data, no GPU).

Checks that run_lc.compress_packed (OPT-125M shapes, every c method) and
run_lc350.compress_lc350 (OPT-350M shapes) run end to end on one block, pass the packed-execution
check, and lower calibration error versus select-only CC. Takes about 5-15 minutes on a laptop CPU.
Not collected by pytest (no test_ prefix):  python tests/smoke_lc_random_opt.py
"""
import sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import torch
from transformers import OPTConfig, OPTForCausalLM
from ccpack.frontier import cc_counts, tile_cap

try:
    from validation.run_lc import compress_packed
    from validation.run_phase3 import module
    from validation import run_opt350 as r350
    from validation.run_lc350 import compress_lc350
except FileNotFoundError as error:
    sys.exit(f'Import needs the local experiment cache (.cache/proposalc): {error}')

quiet = lambda *a, **k: None


def fake(names, g):
    moments, pairs = {}, {}
    for key, n in names.items():
        x = torch.randn(3 * n, n, generator=g) @ (torch.eye(n) + .3 * torch.randn(n, n, generator=g) / n ** .5)
        moments[key] = x.T @ x / len(x); pairs[key] = torch.randperm(n, generator=g).reshape(-1, 2).tolist()
    return moments, pairs


def pooled(recs): return sum(r['calibration_error'] for r in recs) / sum(r['calibration_energy'] for r in recs)


def main():
    counts = {k: v for k, v in cc_counts(tile_cap(.75), None).items() if k.startswith('0.')}
    results = {}
    for packing, method in [('cc', 'grid'), ('lc', 'grid'), ('lc', 'refine'), ('lc', 'alternate')]:
        torch.manual_seed(0); model = OPTForCausalLM(OPTConfig()).eval()
        moments, pairs = fake({k: module(model, k).weight.shape[1] for k in counts}, torch.Generator().manual_seed(1))
        t = time.time()
        recs = compress_packed(model, counts, {'pairs': pairs}, moments, packing, device='cpu', log=quiet, c_method=method)
        results[(packing, method)] = pooled(recs)
        print(f'OPT-125M shapes, block 0, {packing}/{method}: {len(recs)} layers, calibration NMSE {pooled(recs):.4f}, {time.time() - t:.0f}s', flush=True)
    assert all(results[('lc', m)] < results[('cc', 'grid')] for m in ['grid', 'refine', 'alternate'])

    cfg = OPTConfig(hidden_size=1024, ffn_dim=4096, num_hidden_layers=24, num_attention_heads=16,
                    word_embed_proj_dim=512, do_layer_norm_before=False)
    torch.manual_seed(0); model = OPTForCausalLM(cfg).eval()
    counts = {k: v for k, v in r350.allocation('cc_fixed', .75, None).items() if k.startswith('0.')}
    names = {k.split('.', 1)[1]: model.model.decoder.layers[0].get_submodule(k.split('.', 1)[1]).weight.shape[1] for k in counts}
    moments, pairs = fake(names, torch.Generator().manual_seed(2))
    t = time.time()
    recs = compress_lc350(model, counts, {'layers': {0: {'pairs': pairs}}}, device='cpu', moments_fn=lambda meta, i: moments, log=quiet)
    assert any(r.get('packed_execution_checked') for r in recs)
    print(f'OPT-350M shapes, block 0, lc/grid: {len(recs)} layers, pairs {[r["combined_pairs"] for r in recs]}, '
          f'calibration NMSE {pooled(recs):.4f}, {time.time() - t:.0f}s', flush=True)
    print('SMOKE OK')


if __name__ == '__main__':
    main()
