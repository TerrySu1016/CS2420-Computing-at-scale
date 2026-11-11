"""Resource and fixed-mask smoke test; no quality evaluation or saved candidate."""
import json, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import torch
from transformers import OPTForCausalLM
from validation.run_diverse_recovery import build, deployment_view
from validation.run_cheap_recovery import frozen_state_digest
from validation.run_opt import CACHE
from validation.prepare_phase3 import digest

torch.set_num_threads(4); torch.manual_seed(242065)
launch = {'cc_parent': json.loads((ROOT/'validation/cheap_recovery_launch.json').read_text())['parent']}
model = OPTForCausalLM.from_pretrained(CACHE/'opt-125m', local_files_only=True,
    torch_dtype=torch.float16, attn_implementation='eager').cuda()
model.config.use_cache = False
masks, _, _ = build(model, 'cc', launch); model.float()
for p in model.parameters(): p.requires_grad_(False)
params = dict(model.named_parameters()); hooks = []
for name, mask in masks.items():
    params[name].requires_grad_(True)
    hooks.append(params[name].register_hook(lambda g, mask=mask: g*mask))
trainable = [params[n] for n in masks]
frozen = frozen_state_digest(model, set(masks))
tokens = torch.load(CACHE/'directions/recovery_tokens.pt', weights_only=True)
optimizer = torch.optim.AdamW(trainable, lr=1e-5, weight_decay=0, foreach=False)
scaler = torch.amp.GradScaler('cuda', init_scale=128., growth_interval=1000000)
model.train(); model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant': False})
torch.cuda.reset_peak_memory_stats(); start = time.perf_counter()
for step in range(16):
    optimizer.zero_grad(set_to_none=True)
    for j in range(2):
        batch = tokens[step*8+j*4:step*8+(j+1)*4].cuda()
        with torch.autocast('cuda', dtype=torch.float16):
            logits = model(batch, use_cache=False).logits[:, :-1]
            loss = torch.nn.functional.cross_entropy(logits.reshape(-1, logits.shape[-1]).float(), batch[:, 1:].reshape(-1))
        assert torch.isfinite(loss)
        scaler.scale(loss/2).backward()
        del logits, loss, batch
    scaler.unscale_(optimizer); torch.nn.utils.clip_grad_norm_(trainable, 1.)
    scale = scaler.get_scale(); scaler.step(optimizer); scaler.update()
    assert scaler.get_scale() >= scale
    with torch.no_grad():
        for n, m in masks.items(): params[n].mul_(m)
torch.cuda.synchronize(); seconds = time.perf_counter()-start
assert frozen_state_digest(model, set(masks)) == frozen
assert all(torch.all(params[n][~m] == 0) for n, m in masks.items())
before = {n: digest_tensor for n, digest_tensor in []}
from validation.run_opt import digest_tensor
before = {n: digest_tensor(params[n]) for n in masks}
optimizer.zero_grad(set_to_none=True)
with deployment_view(model, set(masks)):
    with torch.no_grad(): model(tokens[:1].cuda(), use_cache=False)
assert before == {n: digest_tensor(params[n]) for n in masks}
assert frozen_state_digest(model, set(masks)) == frozen
record = {'passed': True, 'steps': 16, 'microbatch': 4, 'accumulation': 2, 'sequence_length': 512,
          'seconds': seconds, 'peak_allocated_MiB': torch.cuda.max_memory_allocated()/2**20,
          'fixed_mask_and_frozen_parameters_verified': True, 'deployment_view_preserves_fp32': True,
          'no_quality_evaluation': True, 'source_sha256': digest(Path(__file__))}
out = ROOT/'validation/results/diverse_recovery_preflight.json'
if out.exists(): raise RuntimeError('Preserve preflight result')
out.write_text(json.dumps(record, indent=2)+'\n'); print(record, flush=True)
