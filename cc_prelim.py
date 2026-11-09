# Proposal C preliminary experiment: column combining (Kung et al. ASPLOS'19) applied one-shot to a
# transformer LM (no retraining), with magnitude-based vs activation-aware (Wanda-style) importance.
import jax, jax.numpy as jnp, numpy as np, pickle, json, sys
sys.path.insert(0, "/home/claude/expB")
V, T, TH = 98, 64, 4
def enc(s):
    a = np.frombuffer(s.encode("ascii", "replace"), dtype=np.uint8).astype(np.int32)
    a = np.where(a == 10, 95, a - 32); return np.where((a < 0) | (a > 95), 0, a).astype(np.int32)
G = "/home/claude/expB/gutenberg/"
prose = "".join(open(G + f, encoding="latin-1").read() for f in
                ["austen-emma.txt", "austen-sense.txt", "chesterton-brown.txt", "melville-moby_dick.txt", "edgeworth-parents.txt"])
arr = enc(prose); val = arr[int(0.9 * len(arr)):]
tgt = pickle.load(open("/home/claude/expB/ckpt/tgt.pkl", "rb"))
def rms(x, g): return x * jax.lax.rsqrt(jnp.mean(x * x, -1, keepdims=True) + 1e-5) * g
def forward(p, x, rec=None):
    h = p["emb"][x] + p["pos"][: x.shape[1]]; B, t, d = h.shape
    mask = jnp.tril(jnp.ones((t, t), bool))
    for i, b in enumerate(p["blocks"]):
        a_in = rms(h, b["ln1"]); a = a_in @ b["qkv"]
        q, k, v = jnp.split(a, 3, -1)
        sh = lambda z: z.reshape(B, t, TH, d // TH).transpose(0, 2, 1, 3)
        q, k, v = sh(q), sh(k), sh(v)
        att = jnp.where(mask, q @ k.transpose(0, 1, 3, 2) / np.sqrt(d // TH), -1e9)
        o_in = (jax.nn.softmax(att, -1) @ v).transpose(0, 2, 1, 3).reshape(B, t, d)
        h = h + o_in @ b["o"]
        f_in = rms(h, b["ln2"]); g_in = jax.nn.gelu(f_in @ b["fc1"])
        h = h + g_in @ b["fc2"]
        if rec is not None:
            for k_, z in (("qkv", a_in), ("o", o_in), ("fc1", f_in), ("fc2", g_in)):
                rec[(i, k_)] = np.sqrt(np.sum(np.array(z).reshape(-1, z.shape[-1]) ** 2, 0))  # ||X_j||_2 per input dim
    return rms(h, p["lnf"]) @ p["out"]
r = np.random.default_rng(1)
def seqs(n, seed):
    rr = np.random.default_rng(seed); ix = rr.integers(0, len(val) - T - 1, n)
    return np.stack([val[i:i + T] for i in ix]), np.stack([val[i + 1:i + T + 1] for i in ix])
xc, _ = seqs(32, 11)                  # calibration
xe, ye = seqs(256, 22)                # evaluation
norms = {}; forward(tgt, jnp.array(xc), norms)
fwd = jax.jit(forward)
def bpc(p):
    lg = fwd(p, jnp.array(xe)); lp = jax.nn.log_softmax(lg)
    return float(-jnp.mean(jnp.take_along_axis(lp, jnp.array(ye)[..., None], -1)) / np.log(2))

KEYS = ("qkv", "o", "fc1", "fc2")
def score(Wm, i, k, kind):            # W is [d_in, d_out]
    return np.abs(Wm) if kind == "mag" else np.abs(Wm) * norms[(i, k)][:, None]

def prune_unstructured(Wm, S, density):
    # Wanda-style: compare within each output neuron (column of W)
    keep = int(round(density * Wm.shape[0])); M = np.zeros_like(Wm, bool)
    top = np.argsort(-S, 0)[:keep]; np.put_along_axis(M, top, True, 0); return M

def prune_nm(Wm, S, n, m):
    din, dout = Wm.shape; Sg = S.reshape(din // m, m, dout)
    top = np.argsort(-Sg, 1)[:, :n]; M = np.zeros_like(Sg, bool); np.put_along_axis(M, top, True, 1)
    return M.reshape(din, dout)

def column_combine(M, S, alpha=8, gamma=0.25, aware=True):
    # Systolic layout: input dims are the array's "columns" (multiplexed data streams), outputs are rows.
    # Combine up to alpha input dims into one physical column; on each output row only one weight survives.
    din, dout = M.shape
    cols = sorted(range(din), key=lambda c: -M[c].sum())          # dense-column-first
    groups = []                                                    # each: [members, occ(bool dout), owner score]
    for c in cols:
        nz = M[c]; best, best_val = None, None
        for gi, (mem, occ, own) in enumerate(groups):
            if len(mem) >= alpha: continue
            conf = occ & nz; nconf = conf.sum()
            if nconf > gamma * max(nz.sum(), 1): continue
            # cost of merging = importance that would be dropped on conflicting rows
            lost = np.minimum(own[conf], S[c][conf]).sum() if aware else nconf
            val = (lost, -(occ | nz).sum())
            if best_val is None or val < best_val: best, best_val = gi, val
        if best is None:
            groups.append([[c], nz.copy(), np.where(nz, S[c], 0.0)])
        else:
            mem, occ, own = groups[best]; mem.append(c)
            newown = np.where(nz & (S[c] > own), S[c], own)
            groups[best] = [mem, occ | nz, newown]
    Mout = np.zeros_like(M)
    for mem, occ, own in groups:
        sub = np.where(M[mem], S[mem], -1.0)                       # (len(mem), dout)
        win = np.argmax(sub, 0)
        for j in np.nonzero(occ)[0]:
            Mout[mem[win[j]], j] = True
    return Mout, len(groups)

def apply(method, density=0.25, alpha=8, gamma=0.25):
    p = jax.tree_util.tree_map(lambda a: np.array(a), tgt); tot_nnz = tot = cols = cols_dense = 0
    for i, b in enumerate(p["blocks"]):
        for k in KEYS:
            Wm = b[k]; din = Wm.shape[0]
            if method == "dense": M = np.ones_like(Wm, bool); ncols = din
            elif method.startswith("unstr"):
                S = score(Wm, i, k, method.split("-")[1]); M = prune_unstructured(Wm, S, density); ncols = din
            elif method.startswith("nm"):
                S = score(Wm, i, k, "wanda"); n, m = (2, 4) if density >= 0.5 else (1, 4); M = prune_nm(Wm, S, n, m); ncols = din
            elif method == "struct":
                imp = np.linalg.norm(Wm, axis=1) * norms[(i, k)]; keep = max(1, int(round(density * din)))
                M = np.zeros_like(Wm, bool); M[np.argsort(-imp)[:keep]] = True; ncols = keep
            elif method.startswith("cc"):
                kind = method.split("-")[1]            # cc-mag (Kung'19-style, one-shot) / cc-wanda (ours)
                S = score(Wm, i, k, kind); M0 = prune_unstructured(Wm, S, density)
                M, ncols = column_combine(M0, S, alpha, gamma, aware=(kind == "wanda"))
            b[k] = Wm * M; tot_nnz += M.sum(); tot += M.size; cols += ncols * Wm.shape[1]; cols_dense += din * Wm.shape[1]
    return dict(method=method, density=float(tot_nnz / tot), array_cells_used=float(cols / cols_dense),
                utilization=float(tot_nnz / cols), bpc=bpc(p))

if __name__ == "__main__":
    out = open("cc_results.jsonl", "w")
    def log(r_):
        print(r_, flush=True); out.write(json.dumps(r_) + "\n"); out.flush()
    log(apply("dense"))
    for d in (0.5, 0.25):
        log(apply("unstr-mag", d)); log(apply("unstr-wanda", d)); log(dict(apply("nm", d), nm="2:4" if d >= 0.5 else "1:4"))
    for d in (0.5, 0.25):
        for g in (0.1, 0.25, 0.5, 1.0):
            for kind in ("mag", "wanda"):
                r_ = dict(apply(f"cc-{kind}", d, gamma=g), gamma=g, init_density=d); log(r_)
                if kind == "wanda":
                    log(dict(apply("struct", r_["array_cells_used"]), matched_to=f"cc d={d} g={g}"))
