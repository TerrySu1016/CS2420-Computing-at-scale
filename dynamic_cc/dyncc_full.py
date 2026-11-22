"""Full test of activation-aware (dynamic) column combining on OPT models.

Idea: OPT's FFN uses ReLU, so on any token most inputs to fc2 are exactly zero.
Group fc2 input channels (neurons) that rarely fire together, let each group of
alpha channels share one systolic-array line (each cell stores the alpha weights
of its group), and on every token route the one active input of each group into
that line (value + log2(alpha)-bit tag). If several channels of a group fire on
the same token (a conflict), keep the one with the largest |x|*||W[:,j]|| and
drop the rest. No weights are changed and nothing is retrained.

Compared against, at the same number of array cells:
  * static CC + LS: the team's method (official RIA groups via ccpack, keep the
    best weight per row per group, exact anchored row-wise LS via ccpack.row_ls)
  * 2:4 sparsity (Wanda score, no permutation) + the same LS
  * dynamic CC with S2TA-style contiguous groups (no co-firing grouping)
  * dynamic CC with random groups
and a full-model setting (fc2 + static CC pairs + LS on attention projections).

Conventions follow the team repo (validation/run_opt.py): C4 train shard 00000,
128 x 2048 calibration windows sampled with python Random(seed), dense
(non-sequential) calibration moments H = X^T X, WikiText-2 validation in
non-overlapping 2048 windows, PPL = exp(mean of per-window mean FP32 NLL).

Usage (Colab T4):  python dynamic_cc/dyncc_full.py --model facebook/opt-1.3b --seeds 0 1 2 --static --full
"""
import argparse
import gzip
import hashlib
import json
import math
import os
import random
import sys
import time
from pathlib import Path

import torch
import torch.nn.functional as F
from torch import nn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ccpack.torch_methods import fixed_mask_obs, ria_groups, row_ls  # noqa: E402  (team code, unchanged)

from transformers import AutoModelForCausalLM, AutoTokenizer  # noqa: E402

TILES = (128, 32)


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


# ----------------------------------------------------------------------------- data
def wikitext_ids(tok, split):
    from datasets import load_dataset
    ds = load_dataset('Salesforce/wikitext', 'wikitext-2-raw-v1', split=split)
    return tok('\n\n'.join(ds['text']), return_tensors='pt').input_ids


def c4_calibration(tok, seed, n, seqlen, cache_dir):
    """Same sampler as team validation/run_opt.py prepare_tokens."""
    cache_dir = Path(cache_dir); cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / f'c4_{tok.name_or_path.replace("/", "_")}_seed{seed}_n{n}_t{seqlen}.pt'
    if path.exists():
        return torch.load(path)
    from huggingface_hub import hf_hub_download
    f = hf_hub_download('allenai/c4', 'en/c4-train.00000-of-01024.json.gz', repo_type='dataset')
    if not hasattr(c4_calibration, 'texts'):
        log('reading C4 shard 00000 ...')
        with gzip.open(f, 'rt', encoding='utf-8') as fh:
            c4_calibration.texts = [json.loads(line)['text'] for line in fh]
    texts = c4_calibration.texts
    rng = random.Random(seed)
    samples = []
    for _ in range(n):
        while True:
            doc = rng.randint(0, len(texts) - 1)
            ids = tok(texts[doc], return_tensors='pt').input_ids
            if ids.shape[1] > seqlen:
                break
        off = rng.randint(0, ids.shape[1] - seqlen - 1)
        samples.append(ids[:, off:off + seqlen])
    calib = torch.cat(samples, 0)
    del c4_calibration.texts   # ~several GB of Python strings; Colab has ~12 GB RAM
    import gc; gc.collect()
    torch.save(calib, path)
    return calib


def wikitext_calibration(train_ids, seed, n, seqlen):
    g = torch.Generator().manual_seed(seed)
    starts = torch.randint(0, train_ids.shape[1] - seqlen - 1, (n,), generator=g)
    return torch.cat([train_ids[:, s:s + seqlen] for s in starts.tolist()], 0)


def sha(t):
    return hashlib.sha256(t.cpu().numpy().tobytes()).hexdigest()[:16]


# ----------------------------------------------------------------------------- eval
@torch.no_grad()
def ppl(model, ids, seqlen, dev, max_windows=0):
    n = ids.shape[1] // seqlen
    if max_windows:
        n = min(n, max_windows)
    losses = []
    for i in range(n):
        x = ids[:, i * seqlen:(i + 1) * seqlen].to(dev)
        logits = model(x, use_cache=False).logits[:, :-1]
        loss = F.cross_entropy(logits.float().reshape(-1, logits.shape[-1]), x[:, 1:].reshape(-1))
        losses.append(loss.item())
        del logits
    return math.exp(sum(losses) / len(losses))


def run_lmeval(model, tok, tasks, limit, bs, dev):
    from lm_eval import simple_evaluate
    from lm_eval.models.huggingface import HFLM
    lm = HFLM(pretrained=model, tokenizer=tok, batch_size=bs, max_length=2048, device=str(dev))
    res = simple_evaluate(model=lm, tasks=tasks, num_fewshot=0, batch_size=bs, limit=limit,
                          bootstrap_iters=1000, random_seed=0, numpy_random_seed=0, torch_random_seed=0)
    out = {}
    for t, r in res['results'].items():
        for k, v in r.items():
            if isinstance(v, (int, float)) and k.split(',')[0] in ('acc', 'acc_norm', 'acc_stderr', 'acc_norm_stderr'):
                out[f'{t}/{k.split(",")[0]}'] = v
    return out


# ----------------------------------------------------------------------------- dynamic CC core
def dyn_select(x2, perm, inv, alpha, sw):
    """x2 [T, K]. Returns masked x2 (one surviving input per group per token) and
    the per-group active counts k [T, K/alpha]. Exactly what the packed array computes."""
    K = x2.shape[1]; ng = K // alpha
    xg = x2[:, perm].view(-1, ng, alpha)
    act = xg != 0
    k = act.sum(-1)
    score = (act.to(xg.dtype) if RULE['name'] == 'first' else xg.abs()) * sw
    keep = torch.zeros_like(act).scatter_(-1, score.argmax(-1, keepdim=True), True) & act
    out = (xg * keep).view(-1, K)[:, inv]
    return out, k, score, keep


class DynStats:
    KEYS = ['group_tok', 'active_groups', 'conflict_groups', 'active_uses', 'dropped_uses',
            'energy_all', 'energy_kept'] + [f'tile{t}_slots' for t in TILES] + \
           [f'tile{t}_extra' for t in TILES] + [f'tile{t}_idle' for t in TILES]

    def __init__(self, L):
        self.s = [dict.fromkeys(self.KEYS, 0.0) for _ in range(L)]

    def summary(self):
        tot = {k: sum(d[k] for d in self.s) for k in self.KEYS}
        r = dict(
            group_activity=tot['active_groups'] / max(tot['group_tok'], 1),
            conflict_rate_of_active_groups=tot['conflict_groups'] / max(tot['active_groups'], 1),
            dropped_fraction_of_active_inputs=tot['dropped_uses'] / max(tot['active_uses'], 1),
            dropped_energy_fraction=1 - tot['energy_kept'] / max(tot['energy_all'], 1e-30),
            serialize_extra_cycles_per_group=tot['dropped_uses'] / max(tot['group_tok'], 1),
            per_layer_dropped_inputs=[round(d['dropped_uses'] / max(d['active_uses'], 1), 5) for d in self.s],
        )
        for t in TILES:   # lockstep tile of t lines: a token needs max_k cycles in that tile
            r[f'tile{t}_serialize_extra_cycle_fraction'] = tot[f'tile{t}_extra'] / max(tot[f'tile{t}_slots'], 1)
            r[f'tile{t}_all_idle_fraction'] = tot[f'tile{t}_idle'] / max(tot[f'tile{t}_slots'], 1)
        return r


def make_dyn_hook(perm, alpha, colnorm, stats_d, dev):
    perm_d = perm.to(dev); inv = torch.argsort(perm).to(dev)
    K = perm.numel(); ng = K // alpha
    sw = colnorm[perm].to(dev).view(ng, alpha)
    if RULE['name'] == 'mag':      # cheap edge rule: keep the largest |x| (no per-input scale)
        sw = torch.ones_like(sw)
    elif RULE['name'] == 'first':  # cheapest: fixed priority, keep the lowest-index active input
        sw = torch.linspace(2.0, 1.0, alpha, device=dev).expand(ng, alpha).contiguous()

    def hook(mod, inp):
        x = inp[0]; shp = x.shape
        x2 = x.reshape(-1, K)
        out, k, score, keep = dyn_select(x2, perm_d, inv, alpha, sw.to(x.dtype))
        if stats_d is not None:
            sc = score.float()
            stats_d['group_tok'] += k.numel()
            stats_d['active_groups'] += (k >= 1).sum().item()
            stats_d['conflict_groups'] += (k >= 2).sum().item()
            ks = k.sum().item()
            stats_d['active_uses'] += ks
            stats_d['dropped_uses'] += ks - (k >= 1).sum().item()
            stats_d['energy_all'] += sc.square().sum().item()
            stats_d['energy_kept'] += (sc * keep).square().sum().item()
            for t in TILES:
                if ng % t == 0:
                    kt = k.view(k.shape[0], ng // t, t).amax(-1)
                    stats_d[f'tile{t}_slots'] += kt.numel()
                    stats_d[f'tile{t}_extra'] += (kt - 1).clamp(min=0).sum().item()
                    stats_d[f'tile{t}_idle'] += (kt == 0).sum().item()
        return (out.reshape(shp),) + tuple(inp[1:])
    return hook


def greedy_groups(G, alpha, order):
    """Prelim greedy (CPU): assign columns in `order` to the non-full group whose
    members have the smallest summed co-activation energy G with the new column."""
    K = G.shape[0]; ng = K // alpha
    costT = torch.zeros(ng, K, dtype=torch.float32)      # costT[g, j] = sum_{m in g} G[m, j]
    size = torch.zeros(ng, dtype=torch.long)
    members = [[] for _ in range(ng)]
    big = torch.finfo(torch.float32).max
    full = torch.zeros(ng, dtype=torch.bool)
    for j in order.tolist():
        c = costT[:, j].clone()
        c[full] = big
        gi = int(torch.argmin(c))
        members[gi].append(j); size[gi] += 1
        if size[gi] >= alpha:
            full[gi] = True
        costT[gi] += G[j]
    return torch.tensor(sum(members, []), dtype=torch.long)


# ----------------------------------------------------------------------------- calibration + artifacts
class Catcher(nn.Module):
    def __init__(self, m, store):
        super().__init__(); self.m = m; self.store = store

    def forward(self, *args, **kw):
        x = args[0] if args else kw.pop('hidden_states')
        self.store['inps'].append(x.detach().cpu())
        self.store['kw'] = {k: v for k, v in kw.items()}
        raise ValueError('caught')


def solve_dev(dev):
    return dev if dev.type == 'cuda' else torch.device('cpu')   # cholesky/RIA unsupported on MPS


def static_one_of_alpha(W, H, alpha, sdev, lsa):
    """Team static CC: official RIA groups (ccpack.ria_groups) + keep the best Wanda
    score per row per group + exact anchored row LS (ccpack.row_ls)."""
    Wf = W.float().to(sdev); Hf = H.to(sdev)
    score = Wf.abs() * Hf.diagonal().clamp(min=0).sqrt()[None, :]
    groups, _ = ria_groups(score, alpha, lsa=lsa)
    G = torch.tensor(groups, dtype=torch.long, device=sdev)            # [ng, alpha]
    pick = score[:, G].argmax(-1)                                       # [m, ng]
    cols = G[None].expand(W.shape[0], -1, -1).gather(-1, pick.unsqueeze(-1)).squeeze(-1)
    keep = torch.zeros_like(Wf, dtype=torch.bool).scatter_(1, cols, True)
    return ls(Wf, Hf, keep)


def nm_24(W, H, sdev):
    Wf = W.float().to(sdev); Hf = H.to(sdev)
    score = (Wf.abs() * Hf.diagonal().clamp(min=0).sqrt()[None, :]).view(W.shape[0], -1, 4)
    keep = torch.zeros_like(score, dtype=torch.bool).scatter_(-1, score.topk(2, dim=-1).indices, True)
    return ls(Wf, Hf, keep.view_as(Wf))


REPAIR = {'mode': 'ls'}
RULE = {'name': 'score'}


def ls(Wf, Hf, keep):
    if REPAIR['mode'] == 'obs':   # team's fixed-mask SparseGPT-style OBS update (one factorization per layer)
        return fixed_mask_obs(Wf, Hf, keep, eta=.01).half()   # stays on GPU when solving on CUDA (CPU RAM is small on Colab)
    m = int(keep.sum(1)[0])
    rows = max(1, min(64, int(6e8 // (m * m * 4))))
    return row_ls(Wf, Hf, keep, eta=.01, batch_rows=rows).half()


@torch.no_grad()
def calibrate(model, calib, args, dev, seed):
    """Layer-by-layer pass over the *dense* model (team convention). For each layer
    collect H for the q/k/v input, out_proj input and fc2 input, then build every
    artifact this seed needs and drop the moments (keeps memory flat at 6.7B)."""
    layers = model.model.decoder.layers
    store = {'inps': [], 'kw': None}
    layers[0] = Catcher(layers[0], store)
    for j in range(calib.shape[0]):
        try:
            model(calib[j:j + 1].to(dev), use_cache=False)
        except ValueError:
            pass
    layers[0] = layers[0].m
    kw = {k: (v.to(dev) if torch.is_tensor(v) else v) for k, v in store['kw'].items()}
    inps = store['inps']
    sdev = solve_dev(dev)
    arts = []
    for i, layer in enumerate(layers):
        t0 = time.time()
        d = model.config.hidden_size; Fd = model.config.ffn_dim
        need_attn = args.full
        H = {'fc2': torch.zeros(Fd, Fd, device=dev)}
        if need_attn:
            H['qkv'] = torch.zeros(d, d, device=dev); H['o'] = torch.zeros(d, d, device=dev)
        fire = torch.zeros(Fd, device=dev); ntok = [0]

        def mk(name):
            def f(mod, inp):
                x = inp[0].reshape(-1, inp[0].shape[-1]).float()
                H[name].addmm_(x.T, x)
                if name == 'fc2':
                    fire.add_((x > 0).float().sum(0)); ntok[0] += x.shape[0]
            return f
        hs = [layer.fc2.register_forward_pre_hook(mk('fc2'))]
        if need_attn:
            hs += [layer.self_attn.q_proj.register_forward_pre_hook(mk('qkv')),
                   layer.self_attn.out_proj.register_forward_pre_hook(mk('o'))]
        outs = []
        for x in inps:
            y = layer(x.to(dev), **kw)
            outs.append((y[0] if isinstance(y, tuple) else y).cpu())
        for h in hs:
            h.remove()
        inps = outs

        art = {'fire_rate': (fire / ntok[0]).cpu()}
        W2 = layer.fc2.weight.detach()
        lsa = Fd <= 4096 and not args.fast_ria
        if args.static:
            for a in args.alphas:
                art[f'static{a}'] = static_one_of_alpha(W2, H['fc2'], a, sdev, lsa)
            art['nm24'] = nm_24(W2, H['fc2'], sdev)
        if need_attn:
            lsa_a = d <= 4096 and not args.fast_ria
            for nm, mod, Hn in [('q', layer.self_attn.q_proj, 'qkv'), ('k', layer.self_attn.k_proj, 'qkv'),
                                ('v', layer.self_attn.v_proj, 'qkv'), ('o', layer.self_attn.out_proj, 'o')]:
                art[f'pair_{nm}'] = static_one_of_alpha(mod.weight.detach(), H[Hn], 2, sdev, lsa_a)
            del H['qkv'], H['o']
        # co-activation energy G_ab = s_a s_b H_ab (in place, on CPU), then greedy grouping
        s = W2.float().norm(dim=0)
        Hc = H.pop('fc2'); diagH = Hc.diagonal().clone()
        Hc.mul_(s[:, None]).mul_(s[None, :]); Hc.fill_diagonal_(0)
        order = torch.argsort(Hc.sum(1) + s.square() * diagH, descending=True).cpu()
        G = Hc.cpu(); del Hc
        if dev.type == 'cuda':
            torch.cuda.empty_cache()
        for a in args.alphas:
            art[f'coact{a}'] = greedy_groups(G, a, order)
        del G
        arts.append(art)
        log(f'  seed {seed} layer {i} done in {time.time() - t0:.1f}s  fire={art["fire_rate"].mean():.4f}')
    return arts


# ----------------------------------------------------------------------------- configs
def config_list(args, seed, first_seed):
    c = []
    if seed == first_seed:
        c.append('dense')
    c += [f'dyn-coact-a{a}' for a in args.alphas]
    if args.static:
        c += [f'static-a{a}' for a in args.alphas] + ['nm24']
    if args.baselines:
        c += [f'dyn-random-a{a}' for a in args.alphas]
        if seed == first_seed:
            c += [f'dyn-contig-a{a}' for a in args.alphas]   # grouping does not depend on calibration
    if args.full:
        c += ['full62-dyn', 'full62-static', 'full54-dyn', 'full54-static']
    return c


def cells(model, name):
    """Array cells (weight slots occupied in the array) for all decoder linear layers,
    relative to dense; plus stored-weight fraction (memory)."""
    d = model.config.hidden_size; Fd = model.config.ffn_dim
    attn, ffn1, ffn2 = 4 * d * d, d * Fd, d * Fd
    tot = attn + ffn1 + ffn2
    fc2_c, fc2_w, att_c, att_w = ffn2, ffn2, attn, attn
    a = None
    if name.startswith(('dyn-', 'static-')):
        a = int(name.split('-a')[-1])
    elif name.startswith('full62'):
        a = 4; att_c = att_w = attn - 3 * d * d / 2
    elif name.startswith('full54'):
        a = 8; att_c = att_w = attn / 2
    if a:
        fc2_c = ffn2 / a
        fc2_w = ffn2 if ('dyn' in name) else ffn2 / a
    if name == 'nm24':
        fc2_c = fc2_w = ffn2 / 2
    return {'cells_frac': (att_c + ffn1 + fc2_c) / tot, 'stored_weights_frac': (att_w + ffn1 + fc2_w) / tot}


class Applied:
    def __init__(self, model, arts, name, seed, stats):
        self.model, self.hooks, self.saved = model, [], []
        layers = model.model.decoder.layers
        kind = name
        if name.startswith('full'):
            budget, mode = name[4:].split('-')
            a = 4 if budget == '62' else 8
            kind = f'dyn-coact-a{a}' if mode == 'dyn' else f'static-a{a}'
            projs = ['q', 'k', 'o'] if budget == '62' else ['q', 'k', 'v', 'o']
            for i, L in enumerate(layers):
                for p in projs:
                    mod = getattr(L.self_attn, {'o': 'out_proj'}.get(p, f'{p}_proj'))
                    self._swap(mod, arts[i][f'pair_{p}'])
        if kind == 'dense':
            return
        for i, L in enumerate(layers):
            if kind.startswith('static-'):
                self._swap(L.fc2, arts[i][f'static{kind.split("-a")[1]}'])
            elif kind == 'nm24':
                self._swap(L.fc2, arts[i]['nm24'])
            else:
                _, grp, a = kind.split('-'); a = int(a[1:])
                K = L.fc2.in_features
                if grp == 'coact':
                    perm = arts[i][f'coact{a}']
                elif grp == 'contig':
                    perm = torch.arange(K)
                else:
                    perm = torch.randperm(K, generator=torch.Generator().manual_seed(1000 * seed + i))
                colnorm = L.fc2.weight.detach().float().norm(dim=0).cpu()
                h = make_dyn_hook(perm, a, colnorm, stats.s[i] if stats else None, L.fc2.weight.device)
                self.hooks.append(L.fc2.register_forward_pre_hook(h))

    def _swap(self, mod, W):
        self.saved.append((mod, mod.weight.data.clone()))
        mod.weight.data.copy_(W.to(mod.weight.device, mod.weight.dtype))

    def undo(self):
        for h in self.hooks:
            h.remove()
        for mod, W in reversed(self.saved):
            mod.weight.data.copy_(W)


# ----------------------------------------------------------------------------- main
def main():
    p = argparse.ArgumentParser()
    p.add_argument('--model', default='facebook/opt-125m')
    p.add_argument('--seeds', type=int, nargs='+', default=[0])
    p.add_argument('--ncalib', type=int, default=128)
    p.add_argument('--seqlen', type=int, default=2048)
    p.add_argument('--calib', choices=['c4', 'wikitext'], default='c4')
    p.add_argument('--alphas', type=int, nargs='+', default=[2, 4, 8])
    p.add_argument('--static', action='store_true', help='static CC + LS and 2:4 + LS baselines')
    p.add_argument('--baselines', action='store_true', help='random and contiguous (S2TA-style) grouping')
    p.add_argument('--full', action='store_true', help='full-model settings (attention pairs + LS)')
    p.add_argument('--fast-ria', action='store_true', help='RIA without LSA refinement')
    p.add_argument('--repair', choices=['ls', 'obs'], default='ls',
                   help='ls = exact anchored row LS (ccpack.row_ls); obs = fixed-mask OBS (ccpack.fixed_mask_obs)')
    p.add_argument('--lmeval', default='', help='comma list of config names to run zero-shot tasks on (first seed)')
    p.add_argument('--lmeval-tasks', default='piqa,hellaswag,arc_easy')
    p.add_argument('--lmeval-limit', type=int, default=None)
    p.add_argument('--lmeval-bs', type=int, default=16)
    p.add_argument('--max-windows', type=int, default=0)
    p.add_argument('--only', default='', help='comma list: restrict to these config names')
    p.add_argument('--rule', choices=['score', 'mag', 'first'], default='score',
                   help='conflict rule: score=|x|*||w|| (default), mag=|x|, first=fixed priority')
    p.add_argument('--out', default='')
    p.add_argument('--cache', default=str(ROOT / '.cache' / 'dyncc'))
    args = p.parse_args()
    REPAIR['mode'] = args.repair
    RULE['name'] = args.rule
    if args.full:
        args.static = True
        assert 4 in args.alphas and 8 in args.alphas, 'full-model settings use alpha 4 and 8'

    dev = torch.device('cuda' if torch.cuda.is_available() else 'mps' if torch.backends.mps.is_available() else 'cpu')
    dtype = torch.float16 if dev.type == 'cuda' else torch.float32
    tag = args.model.split('/')[-1]
    out = Path(args.out or ROOT / 'dynamic_cc' / 'results' / f'{tag}.jsonl'); out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out.exists():
        for line in out.read_text().splitlines():
            r = json.loads(line); done.add((r['config'], r.get('seed'), r.get('kind')))
    log(f'model={args.model} dev={dev} dtype={dtype} out={out}  ({len(done)} rows already done)')

    tok = AutoTokenizer.from_pretrained(args.model, use_fast=False)
    try:
        model = AutoModelForCausalLM.from_pretrained(args.model, dtype=dtype, device_map=str(dev) if dev.type == 'cuda' else None)
    except TypeError:
        model = AutoModelForCausalLM.from_pretrained(args.model, torch_dtype=dtype)
    model = model.to(dev).eval()
    model.config.use_cache = False
    val = wikitext_ids(tok, 'validation')
    train = wikitext_ids(tok, 'train') if args.calib == 'wikitext' else None
    L = len(model.model.decoder.layers)
    lm_cfgs = [s for s in args.lmeval.split(',') if s]
    only = set(s for s in args.only.split(',') if s)

    def write(row):
        row.update(model=args.model, calib=f'{args.calib} {args.ncalib}x{args.seqlen}', repair=args.repair, rule=args.rule,
                   ria='heuristic (no LSA)' if args.fast_ria else 'LSA')
        with open(out, 'a') as f:
            f.write(json.dumps(row) + '\n')
        print('RESULT ' + json.dumps({k: v for k, v in row.items() if k != 'per_layer_dropped_inputs'}), flush=True)

    for seed in args.seeds:
        cfgs = [c for c in config_list(args, seed, args.seeds[0]) if not only or c in only]
        todo_ppl = [c for c in cfgs if (c, seed, 'ppl') not in done]
        todo_lm = [c for c in cfgs if seed == args.seeds[0] and c in lm_cfgs and (c, seed, 'lmeval') not in done]
        if not todo_ppl and not todo_lm:
            continue
        t0 = time.time()
        if args.calib == 'c4':
            calib = c4_calibration(tok, seed, args.ncalib, args.seqlen, args.cache)
        else:
            calib = wikitext_calibration(train, seed, args.ncalib, args.seqlen)
        log(f'seed {seed}: calibration {tuple(calib.shape)} sha={sha(calib)}')
        need_arts = any(c != 'dense' and not c.startswith(('dyn-contig', 'dyn-random')) for c in todo_ppl + todo_lm)
        arts = calibrate(model, calib, args, dev, seed) if need_arts else [{} for _ in range(L)]
        if need_arts:
            write({'config': 'calibration', 'seed': seed, 'kind': 'meta', 'calib_sha': sha(calib),
                   'minutes': round((time.time() - t0) / 60, 2),
                   'fire_rate_per_layer': [round(a['fire_rate'].mean().item(), 5) for a in arts]})
        for c in todo_ppl:
            t1 = time.time()
            st = DynStats(L) if c.startswith(('dyn', 'full')) and 'static' not in c else None
            ap = Applied(model, arts, c, seed, st)
            try:
                r = {'config': c, 'seed': seed, 'kind': 'ppl',
                     'wikitext2_val_ppl': ppl(model, val, args.seqlen, dev, args.max_windows)}
                if c == 'dense' and not args.max_windows:
                    r['wikitext2_test_ppl'] = ppl(model, wikitext_ids(tok, 'test'), args.seqlen, dev)
            finally:
                ap.undo()
            r.update(cells(model, c))
            if st:
                r.update(st.summary())
            r['minutes'] = round((time.time() - t1) / 60, 2)
            write(r)
        for c in todo_lm:
            t1 = time.time()
            ap = Applied(model, arts, c, seed, None)
            try:
                r = {'config': c, 'seed': seed, 'kind': 'lmeval',
                     **run_lmeval(model, tok, args.lmeval_tasks.split(','), args.lmeval_limit, args.lmeval_bs, dev)}
            finally:
                ap.undo()
            r['minutes'] = round((time.time() - t1) / 60, 2)
            write(r)
        del arts
    log('done ->', out)


if __name__ == '__main__':
    main()
