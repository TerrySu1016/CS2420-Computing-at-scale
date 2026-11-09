# Proposal B preliminary experiment (char-level toy models, CPU):
# Target LLM gets a task LoRA adapter (like Apple AFM feature adapters). Does a shared drafter
# lose acceptance rate, and does a tiny distilled drafter-LoRA recover it?
import jax, jax.numpy as jnp, numpy as np, optax, glob, json, time, sys, pickle, os
rng = np.random.default_rng(0)
V = 98  # printable ASCII 32..126 (95) + \n + pad
def enc(s):
    a = np.frombuffer(s.encode("ascii", "replace"), dtype=np.uint8).astype(np.int32)
    a = np.where(a == 10, 95, a - 32)
    return np.where((a < 0) | (a > 95), 0, a).astype(np.int32)
G = "gutenberg/"
prose = "".join(open(G + f, encoding="latin-1").read() for f in
                ["austen-emma.txt", "austen-sense.txt", "chesterton-brown.txt", "melville-moby_dick.txt", "edgeworth-parents.txt"])
shak = "".join(open(G + f, encoding="latin-1").read() for f in ["shakespeare-hamlet.txt", "shakespeare-macbeth.txt", "shakespeare-caesar.txt"])
code = ""
for f in sorted(glob.glob("/usr/lib/python3.12/*.py"))[:120]:
    code += open(f, encoding="utf-8", errors="replace").read()
data = {"prose": enc(prose), "shakespeare": enc(shak), "code": enc(code[:3_000_000])}
split = {k: (v[: int(0.9 * len(v))], v[int(0.9 * len(v)):]) for k, v in data.items()}
print({k: len(v) for k, v in data.items()}, flush=True)
T = 64

def batch(arr, bs):
    ix = rng.integers(0, len(arr) - T - 1, bs)
    return np.stack([arr[i:i + T] for i in ix]), np.stack([arr[i + 1:i + T + 1] for i in ix])

def init_model(key, L, d, H):
    ks = iter(jax.random.split(key, 8 * L + 4))
    n = lambda shape, s: jax.random.normal(next(ks), shape) * s
    p = {"emb": n((V, d), 0.02), "pos": n((T, d), 0.02), "lnf": jnp.ones(d), "out": n((d, V), 0.02), "blocks": []}
    for _ in range(L):
        p["blocks"].append({"ln1": jnp.ones(d), "ln2": jnp.ones(d), "qkv": n((d, 3 * d), d ** -0.5),
                            "o": n((d, d), d ** -0.5 / np.sqrt(2 * L)), "fc1": n((d, 4 * d), d ** -0.5),
                            "fc2": n((4 * d, d), (4 * d) ** -0.5 / np.sqrt(2 * L))})
    return p

LORA_KEYS = ("qkv", "o", "fc1", "fc2")
def init_lora(key, p, r):
    ks = iter(jax.random.split(key, 8 * len(p["blocks"])))
    lo = []
    for b in p["blocks"]:
        lo.append({k: (jax.random.normal(next(ks), (b[k].shape[0], r)) * 0.01, jnp.zeros((r, b[k].shape[1]))) for k in LORA_KEYS})
    return lo

def rms(x, g): return x * jax.lax.rsqrt(jnp.mean(x * x, -1, keepdims=True) + 1e-5) * g
def W(b, lo, k): return b[k] if lo is None else b[k] + lo[k][0] @ lo[k][1]

def forward(p, x, H, lora=None):
    h = p["emb"][x] + p["pos"][: x.shape[1]]
    B, t, d = h.shape
    mask = jnp.tril(jnp.ones((t, t), bool))
    for i, b in enumerate(p["blocks"]):
        lo = None if lora is None else lora[i]
        a = rms(h, b["ln1"]) @ W(b, lo, "qkv")
        q, k, v = jnp.split(a, 3, -1)
        sh = lambda z: z.reshape(B, t, H, d // H).transpose(0, 2, 1, 3)
        q, k, v = sh(q), sh(k), sh(v)
        att = jnp.where(mask, q @ k.transpose(0, 1, 3, 2) / np.sqrt(d // H), -1e9)
        o = (jax.nn.softmax(att, -1) @ v).transpose(0, 2, 1, 3).reshape(B, t, d)
        h = h + o @ W(b, lo, "o")
        h = h + jax.nn.gelu(rms(h, b["ln2"]) @ W(b, lo, "fc1")) @ W(b, lo, "fc2")
    return rms(h, p["lnf"]) @ p["out"]

def ce(logits, y): return -jnp.mean(jnp.take_along_axis(jax.nn.log_softmax(logits), y[..., None], -1))

def train(params, loss_fn, steps, lr, name):
    opt = optax.chain(optax.clip_by_global_norm(1.0), optax.adamw(optax.cosine_decay_schedule(lr, steps), weight_decay=0.0))
    st = opt.init(params)
    @jax.jit
    def step(params, st, x, y):
        l, g = jax.value_and_grad(loss_fn)(params, x, y)
        u, st = opt.update(g, st, params)
        return optax.apply_updates(params, u), st, l
    t0 = time.time()
    for s in range(steps):
        x, y = next_batch()
        params, st, l = step(params, st, x, y)
        if s % 200 == 0 or s == steps - 1:
            print(f"[{name}] step {s} loss {float(l):.3f} ({time.time()-t0:.0f}s)", flush=True)
    return params

TL, TD, TH = 4, 128, 4     # target ~0.8M params
DL, DD, DH = 1, 64, 2      # drafter ~60K params
BS = 32
stage = sys.argv[1]
os.makedirs("ckpt", exist_ok=True)
def save(o, n): pickle.dump(jax.device_get(o), open(f"ckpt/{n}.pkl", "wb"))
def load(n): return jax.tree_util.tree_map(jnp.asarray, pickle.load(open(f"ckpt/{n}.pkl", "rb")))

if stage == "base":
    next_batch = lambda: batch(split["prose"][0], BS)
    tgt = init_model(jax.random.PRNGKey(0), TL, TD, TH)
    tgt = train(tgt, lambda p, x, y: ce(forward(p, x, TH), y), 1500, 3e-3, "target-base")
    save(tgt, "tgt")
    drf = init_model(jax.random.PRNGKey(1), DL, DD, DH)
    # drafter distilled from base target on prose (standard drafter recipe)
    tf = jax.jit(lambda x: jax.nn.softmax(forward(tgt, x, TH)))
    def kd(p, x, y):
        pt = jax.lax.stop_gradient(tf(x))
        return -jnp.mean(jnp.sum(pt * jax.nn.log_softmax(forward(p, x, DH)), -1))
    drf = train(drf, kd, 1000, 3e-3, "drafter-base")
    save(drf, "drf")

if stage.startswith("task:"):
    _, task, part = stage.split(":")
    tgt, drf = load("tgt"), load("drf")
    next_batch = lambda: batch(split[task][0], BS)
    if part == "t":   # 1) task LoRA on the target (what the phone vendor ships per feature)
        lt = init_lora(jax.random.PRNGKey(2), tgt, 8)
        lt = train(lt, lambda lo, x, y: ce(forward(tgt, x, TH, lo), y), 500, 3e-3, f"target-lora-{task}")
        save(lt, f"lt_{task}")
    else:
        lt = load(f"lt_{task}")
        tf = jax.jit(lambda x: jax.nn.softmax(forward(tgt, x, TH, lt)))
        if part == "d":   # 2) tiny drafter LoRA distilled from (target + task LoRA)
            ld = init_lora(jax.random.PRNGKey(3), drf, 4)
            def kd_lora(lo, x, y):
                pt = jax.lax.stop_gradient(tf(x))
                return -jnp.mean(jnp.sum(pt * jax.nn.log_softmax(forward(drf, x, DH, lo)), -1))
            ld = train(ld, kd_lora, 500, 3e-3, f"drafter-lora-{task}")
            save(ld, f"ld_{task}")
        if part == "f":   # 3) upper bound: full drafter fine-tune distilled from (target + task LoRA)
            def kd_full(p, x, y):
                pt = jax.lax.stop_gradient(tf(x))
                return -jnp.mean(jnp.sum(pt * jax.nn.log_softmax(forward(p, x, DH)), -1))
            df = train(drf, kd_full, 500, 3e-3, f"drafter-full-{task}")
            save(df, f"df_{task}")

if stage == "eval":
    tgt, drf = load("tgt"), load("drf")
    def alpha(tl, dp, dl, arr, n=64):
        # expected per-token acceptance for speculative sampling: alpha = E[sum_v min(p_t, p_d)]
        r = np.random.default_rng(7); ix = r.integers(0, len(arr) - T - 1, n)
        x = jnp.array(np.stack([arr[i:i + T] for i in ix]))
        pt = jax.nn.softmax(forward(tgt, x, TH, tl)); pd = jax.nn.softmax(forward(dp, x, DH, dl))
        a_samp = float(jnp.mean(jnp.sum(jnp.minimum(pt, pd), -1)[:, 8:]))
        a_greedy = float(jnp.mean((jnp.argmax(pt, -1) == jnp.argmax(pd, -1))[:, 8:]))
        return a_samp, a_greedy
    n_par = lambda t: int(sum(np.prod(a.shape) for a in jax.tree_util.tree_leaves(t)))
    res = {"params": {"target": n_par(tgt), "drafter": n_par(drf)}}
    res["prose/base-target/base-drafter"] = alpha(None, drf, None, split["prose"][1])
    for task in ("shakespeare", "code"):
        lt, ld, df = load(f"lt_{task}"), load(f"ld_{task}"), load(f"df_{task}")
        res["params"][f"target_lora_{task}"] = n_par(lt); res["params"][f"drafter_lora_{task}"] = n_par(ld)
        te = split[task][1]
        res[f"{task}/base-target/base-drafter"] = alpha(None, drf, None, te)
        res[f"{task}/lora-target/base-drafter"] = alpha(lt, drf, None, te)
        res[f"{task}/lora-target/lora-drafter(ours)"] = alpha(lt, drf, ld, te)
        res[f"{task}/lora-target/full-ft-drafter(upper)"] = alpha(lt, df, None, te)
    for k, v in res.items(): print(k, v)
    json.dump(res, open("specb_results.json", "w"), indent=1)

if stage == "selfspec":
    # Self-speculative drafter (Kangaroo/LayerSkip-style): first EXIT layers of the target + a small trained bridge,
    # reusing the target's final norm and LM head. When the phone swaps a task LoRA into the target, the drafter
    # can inherit that LoRA on its shared layers for free (no per-adapter drafter training or storage).
    EXIT = 2
    tgt = load("tgt")
    def early(p, x, lora, bridge):
        h = p["emb"][x] + p["pos"][: x.shape[1]]; B, t, d = h.shape
        mask = jnp.tril(jnp.ones((t, t), bool))
        for i, b in enumerate(p["blocks"][:EXIT]):
            lo = None if lora is None else lora[i]
            a = rms(h, b["ln1"]) @ W(b, lo, "qkv"); q, k, v = jnp.split(a, 3, -1)
            sh = lambda z: z.reshape(B, t, TH, d // TH).transpose(0, 2, 1, 3)
            q, k, v = sh(q), sh(k), sh(v)
            att = jnp.where(mask, q @ k.transpose(0, 1, 3, 2) / np.sqrt(d // TH), -1e9)
            o = (jax.nn.softmax(att, -1) @ v).transpose(0, 2, 1, 3).reshape(B, t, d)
            h = h + o @ W(b, lo, "o")
            h = h + jax.nn.gelu(rms(h, b["ln2"]) @ W(b, lo, "fc1")) @ W(b, lo, "fc2")
        h = h + jax.nn.gelu(rms(h, bridge["g"]) @ bridge["w1"]) @ bridge["w2"]
        return rms(h, p["lnf"]) @ p["out"]
    if not os.path.exists("ckpt/bridge.pkl"):
        next_batch = lambda: batch(split["prose"][0], BS)
        k1, k2 = jax.random.split(jax.random.PRNGKey(5))
        br = {"g": jnp.ones(TD), "w1": jax.random.normal(k1, (TD, 2 * TD)) * TD ** -0.5, "w2": jnp.zeros((2 * TD, TD))}
        tf = jax.jit(lambda x: jax.nn.softmax(forward(tgt, x, TH)))
        def kd(br, x, y):
            pt = jax.lax.stop_gradient(tf(x))
            return -jnp.mean(jnp.sum(pt * jax.nn.log_softmax(early(tgt, x, None, br)), -1))
        br = train(br, kd, 600, 3e-3, "self-drafter-bridge")
        save(br, "bridge")
    br = load("bridge")
    def alpha2(tl, dl, arr, n=64):
        r = np.random.default_rng(7); ix = r.integers(0, len(arr) - T - 1, n)
        x = jnp.array(np.stack([arr[i:i + T] for i in ix]))
        pt = jax.nn.softmax(forward(tgt, x, TH, tl)); pd = jax.nn.softmax(early(tgt, x, dl, br))
        return (float(jnp.mean(jnp.sum(jnp.minimum(pt, pd), -1)[:, 8:])),
                float(jnp.mean((jnp.argmax(pt, -1) == jnp.argmax(pd, -1))[:, 8:])))
    res = {"prose/base-target/self-drafter": alpha2(None, None, split["prose"][1])}
    for task in ("shakespeare", "code"):
        lt = load(f"lt_{task}"); te = split[task][1]
        res[f"{task}/lora-target/self-drafter-no-inherit"] = alpha2(lt, None, te)
        res[f"{task}/lora-target/self-drafter-inherit(free)"] = alpha2(lt, lt[:EXIT], te)
    for k, v in res.items(): print(k, v)
    json.dump(res, open("selfspec_results.json", "w"), indent=1)
