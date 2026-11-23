"""End-to-end check on the RTL systolic array: run OPT-125M with every fc2 layer computed by the
cycle-level simulation of fp16_dyn_array.sv (dynamic CC, alpha=4, cheap |x| edge rule).

For one WikiText-2 validation window of T tokens it reports the next-token loss / perplexity of
  dense         original model, FP32 software
  dyn-software  dynamic CC as in the report (FP32 software hook, |x| rule)
  dyn-oracle    numpy model of the hardware (FP16 inputs, FP32 FMA chain in array order)
  dyn-RTL       all 12 fc2 layers computed by the simulated array
and per layer: RTL vs oracle output bits (must be identical), RTL vs software error, cycles.
Also runs the dense (alpha=1) array on one layer for the bit check and the measured cycle ratio.

Usage:  python dynamic_cc/array_e2e.py --T 256 --rows 16 --cols 16
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import torch
import torch.nn.functional as F

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / 'hardware'))
import dyncc_full as D  # noqa: E402
import dyn_array_sim as A  # noqa: E402
from transformers import AutoModelForCausalLM, AutoTokenizer  # noqa: E402


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def nll(model, ids):
    with torch.no_grad():
        logits = model(ids, use_cache=False).logits[:, :-1]
    return F.cross_entropy(logits.float().reshape(-1, logits.shape[-1]), ids[:, 1:].reshape(-1)).item()


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--T', type=int, default=256)
    p.add_argument('--window', type=int, default=0)
    p.add_argument('--rows', type=int, default=16)
    p.add_argument('--cols', type=int, default=16)
    p.add_argument('--alpha', type=int, default=4)
    p.add_argument('--layers', default='all')
    p.add_argument('--dense-layer', type=int, default=6)
    p.add_argument('--out', default=str(HERE / 'results' / 'array_e2e.json'))
    args = p.parse_args()
    a = args.alpha
    dev = torch.device('cpu')
    tok = AutoTokenizer.from_pretrained('facebook/opt-125m', use_fast=False)
    model = AutoModelForCausalLM.from_pretrained('facebook/opt-125m', dtype=torch.float32).eval()
    layers = model.model.decoder.layers
    L = len(layers)

    gpath = HERE.parent / '.cache' / 'dyncc' / f'opt125m_coact{a}_seed0.pt'
    if gpath.exists():
        groups = torch.load(gpath)
    else:
        calib = D.c4_calibration(tok, 0, 128, 2048, HERE.parent / '.cache' / 'dyncc')
        D.RULE['name'] = 'mag'
        cargs = SimpleNamespace(full=False, static=False, alphas=[a], fast_ria=True)
        cdev = torch.device('mps' if torch.backends.mps.is_available() else 'cpu')
        arts = D.calibrate(model.to(cdev), calib, cargs, cdev, 0)
        model.to(dev)
        groups = [art[f'coact{a}'].cpu() for art in arts]
        torch.save(groups, gpath)
    log('groups ready')

    val = D.wikitext_ids(tok, 'validation')
    ids = val[:, args.window * args.T:(args.window + 1) * args.T]
    res = dict(T=args.T, rows=args.rows, cols=args.cols, alpha=a, window=args.window, rule='cheap |x|', layers={})

    res['dense_nll'] = nll(model, ids)
    log('dense', res['dense_nll'])

    # software dynamic CC (report hook, |x| rule)
    D.RULE['name'] = 'mag'
    hs = [layers[i].fc2.register_forward_pre_hook(
        D.make_dyn_hook(groups[i], a, layers[i].fc2.weight.detach().float().norm(dim=0), None, dev)) for i in range(L)]
    res['dyn_software_nll'] = nll(model, ids)
    for h in hs:
        h.remove()
    log('dyn software', res['dyn_software_nll'])

    sel = range(L) if args.layers == 'all' else [int(s) for s in args.layers.split(',')]
    ng = layers[0].fc2.in_features // a

    def grouped(i, x):
        perm = groups[i]
        Wf = layers[i].fc2.weight.detach()
        Wg = Wf[:, perm].reshape(Wf.shape[0], ng, a).numpy().astype(np.float16)
        Xg = x.reshape(-1, Wf.shape[1])[:, perm].reshape(-1, ng, a).permute(1, 2, 0).numpy().astype(np.float16)
        return Wg, Xg

    def soft_out(i, x):
        Wf = layers[i].fc2.weight.detach()
        perm = groups[i].to(dev)
        sw = torch.ones(ng, a)
        xs, k, _, _ = D.dyn_select(x.reshape(-1, Wf.shape[1]), perm, torch.argsort(perm), a, sw)
        return xs @ Wf.T, k

    for mode in ('oracle', 'rtl'):
        def mk(i):
            def hook(mod, inp, out):
                x = inp[0]
                Wg, Xg = grouped(i, x)
                if mode == 'oracle':
                    y = A.oracle(Wg, Xg)
                else:
                    t0 = time.time()
                    y, info = A.run_array(Wg, Xg, rows=args.rows, cols=args.cols, name=f'e2e_l{i}')
                    yo = A.oracle(Wg, Xg)
                    ys, k = soft_out(i, x)
                    ys = ys.numpy().T
                    rel = float(np.linalg.norm(y - ys) / np.linalg.norm(ys))
                    rec = dict(bits_mismatch=int((y.view(np.uint32) != yo.view(np.uint32)).sum()), outputs=int(y.size),
                               rel_err_vs_software=rel, sim_seconds=round(time.time() - t0, 1),
                               active_line_frac=float((k >= 1).float().mean()), conflict_frac_of_active=float(
                                   (k >= 2).sum() / max((k >= 1).sum(), 1)), **info,
                               formula_cycles=A.cycle_formula(a, args.rows, args.cols, Wg.shape[0], ng, Xg.shape[2]))
                    res['layers'][i] = rec
                    log('layer', i, rec)
                y = torch.from_numpy(np.ascontiguousarray(y.T)).reshape(out.shape) + mod.bias.detach()
                return y
            return hook
        hs = [layers[i].fc2.register_forward_hook(mk(i)) for i in sel]
        res[f'dyn_{mode}_nll'] = nll(model, ids)
        for h in hs:
            h.remove()
        log(mode, res[f'dyn_{mode}_nll'])
        Path(args.out).write_text(json.dumps(res, indent=2))

    # dense (alpha=1) array on one layer: bit check + measured cycles for the same layer and tokens
    i = args.dense_layer
    cap = {}
    h = layers[i].fc2.register_forward_pre_hook(lambda m, inp: cap.setdefault('x', inp[0].detach()))
    nll(model, ids); h.remove()
    Wf = layers[i].fc2.weight.detach()
    Wg1 = Wf.numpy().astype(np.float16)[:, :, None]
    Xg1 = cap['x'].reshape(-1, Wf.shape[1]).T.numpy().astype(np.float16)[:, None, :]
    t0 = time.time()
    y1, info1 = A.run_array(Wg1, Xg1, rows=args.rows, cols=args.cols, name=f'dense_l{i}')
    yo1 = A.oracle(Wg1, Xg1)
    yref = (cap['x'].reshape(-1, Wf.shape[1]) @ Wf.T).numpy().T
    res['dense_array_layer'] = dict(layer=i, bits_mismatch=int((y1.view(np.uint32) != yo1.view(np.uint32)).sum()),
                                    rel_err_vs_fp32=float(np.linalg.norm(y1 - yref) / np.linalg.norm(yref)),
                                    sim_seconds=round(time.time() - t0, 1), **info1,
                                    formula_cycles=A.cycle_formula(1, args.rows, args.cols, Wg1.shape[0], Wg1.shape[1], Xg1.shape[2]))
    log('dense array layer', res['dense_array_layer'])
    for k in ('dense', 'dyn_software', 'dyn_oracle', 'dyn_rtl'):
        res[f'{k}_ppl'] = math.exp(res[f'{k}_nll'])
    Path(args.out).write_text(json.dumps(res, indent=2))
    log('DONE', {k: v for k, v in res.items() if k.endswith('_ppl')})


if __name__ == '__main__':
    main()
