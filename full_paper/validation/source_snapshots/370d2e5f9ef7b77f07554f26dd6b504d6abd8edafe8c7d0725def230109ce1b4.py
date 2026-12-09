"""Common-harness development comparison, not a new paper result."""
import argparse
from datetime import datetime, timezone
import gc
import hashlib
import json
import math
from pathlib import Path
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation.run_opt import CACHE, digest_tensor, evaluate, prepare_tokens
from ccpack import make_groups, optimize_groups, pack
from ccpack.torch_methods import channel_ls, fixed_mask_obs, ria_groups, row_ls
import numpy as np
import pandas as pd
import torch
from transformers import AutoTokenizer, OPTForCausalLM


class CapturedInput(Exception):
    pass


@torch.no_grad()
def initial_inputs(model, calibration):
    layers = model.model.decoder.layers
    captured, masks = [], []
    original = layers[0]
    class Catcher(torch.nn.Module):
        def forward(self, hidden, **kwargs):
            captured.append(hidden[0].detach().clone())
            if not masks: masks.append(kwargs['attention_mask'])
            raise CapturedInput()
    layers[0] = Catcher()
    try:
        for tokens in calibration:
            try: model(tokens.unsqueeze(0).to('cuda'), use_cache=False)
            except CapturedInput: pass
    finally:
        layers[0] = original
    if len(captured) != len(calibration): raise RuntimeError('Calibration capture incomplete')
    return torch.stack(captured), masks[0]


@torch.no_grad()
def compress(model, calibration, grouping, compensation, rho, seed, artifacts):
    inputs, attention_mask = initial_inputs(model, calibration)
    outputs = torch.empty_like(inputs)
    records = []
    for block_index, block in enumerate(model.model.decoder.layers):
        matrices = {n: m for n, m in block.named_modules() if isinstance(m, torch.nn.Linear)}
        covariance = {n: torch.zeros((m.in_features, m.in_features), device='cuda') for n, m in matrices.items()}
        counts = {n: 0 for n in matrices}
        def hook(name):
            def collect(module, args, output):
                x = args[0].reshape(-1, args[0].shape[-1]).float()
                covariance[name].addmm_(x.T, x)
                counts[name] += len(x)
            return collect
        handles = [m.register_forward_hook(hook(n)) for n, m in matrices.items()]
        try:
            for j in range(len(inputs)):
                outputs[j] = block(inputs[j:j + 1], attention_mask=attention_mask)[0][0]
        finally:
            for h in handles: h.remove()
        for name, module in matrices.items():
            started = time.perf_counter()
            w = module.weight.detach().clone()
            h = covariance.pop(name) / counts[name]
            m, n = w.shape
            count = math.ceil(rho * n)
            alpha = math.ceil(n / count)
            scale = h.diag().clamp_min(0).sqrt()
            score = w.float().abs() * scale[None, :]
            channel_indices = None
            metadata = {}
            if grouping == 'channel':
                importance = w.float().norm(dim=0) * scale
                channel_indices = torch.argsort(importance, descending=True, stable=True)[:count]
                keep = torch.zeros_like(w, dtype=torch.bool)
                keep[:, channel_indices] = True
                groups = [[int(c)] for c in channel_indices.cpu()]
            else:
                if grouping.startswith('ria_'):
                    if grouping == 'ria_score':
                        a = w.float().abs()
                        score = (a / a.sum(dim=0).clamp_min(1e-20) + a / a.sum(dim=1, keepdim=True).clamp_min(1e-20)) * scale[None, :].sqrt()
                    groups, keep = ria_groups(score, alpha, name=name, fast=False, lsa=True)
                else:
                    groups = make_groups(n, count, alpha)
                    if grouping == 'swap':
                        groups, metadata = optimize_groups(score.cpu().numpy()**2, groups,
                                                            proposals=4*n, seed=seed+block_index)
                    _, mask = pack(w.float().cpu().numpy(), groups, score.cpu().numpy(),
                                   allowed=np.ones((m, n), dtype=bool))
                    keep = torch.from_numpy(mask).to(w.device)
                assert len(groups) == count
                assert torch.all(keep.sum(dim=1) == count)
            if compensation == 'none':
                updated = w * keep
            elif compensation == 'exact_ls' and grouping == 'channel':
                updated = channel_ls(w, h, channel_indices)
            elif compensation == 'exact_ls':
                updated = row_ls(w, h, keep)
            elif compensation == 'obs':
                updated = fixed_mask_obs(w, h, keep)
            else:
                raise ValueError('Unsupported compensation configuration')
            if not torch.isfinite(updated).all(): raise FloatingPointError('Nonfinite compressed weights')
            assert torch.all(updated[~keep] == 0)
            delta = updated.float() - w.float()
            local_mse = torch.sum((delta @ h) * delta).item()
            output_energy = torch.sum((w.float() @ h) * w.float()).item()
            module.weight.copy_(updated)
            # Save one representative real packed matrix per configuration.
            if block_index == 0 and name == 'self_attn.q_proj' and grouping != 'channel':
                p, _ = pack(updated.float().cpu().numpy(), groups, allowed=keep.cpu().numpy())
                x = np.random.default_rng(5).normal(size=(n, 3)).astype('float32')
                np.testing.assert_allclose(p.matmul(x), updated.float().cpu().numpy() @ x, atol=2e-5, rtol=2e-4)
                packed_path = artifacts / f'{grouping}_{compensation}_rho{rho}_seed{seed}_qproj.npz'
                p.save(packed_path)
                metadata['packed_example'] = str(packed_path.relative_to(ROOT))
                metadata['packed_sha256'] = hashlib.sha256(packed_path.read_bytes()).hexdigest()
            torch.cuda.synchronize()
            records.append({'block': block_index, 'matrix': name, 'shape': [m, n],
                            'groups': count, 'max_group_size': max(map(len, groups)),
                            'retained_count': int(keep.sum()), 'calibration_local_nmse': local_mse/max(output_energy,1e-20),
                            'method_seconds': time.perf_counter()-started, **metadata})
            print('Compressed', block_index, name, 'NMSE', records[-1]['calibration_local_nmse'], flush=True)
            del h, w, updated, delta, keep, score
        for j in range(len(inputs)):
            outputs[j] = block(inputs[j:j + 1], attention_mask=attention_mask)[0][0]
        inputs, outputs = outputs, inputs
    return records


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--grouping', choices=['dense', 'fixed', 'swap', 'channel', 'ria_wanda', 'ria_score'], required=True)
    parser.add_argument('--compensation', choices=['none', 'obs', 'exact_ls'], default='obs')
    parser.add_argument('--rho', type=float, default=.5)
    parser.add_argument('--seed', type=int, default=0)
    parser.add_argument('--output', default='validation/results/opt125m_g2_dev.jsonl')
    args = parser.parse_args()
    torch.set_num_threads(4)
    torch.manual_seed(args.seed); np.random.seed(args.seed)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    output = ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    artifacts = ROOT / 'validation' / 'packed_examples'
    artifacts.mkdir(exist_ok=True)
    tokenizer = AutoTokenizer.from_pretrained(CACHE/'opt-125m', use_fast=False, local_files_only=True)
    _, calibration, info = prepare_tokens(tokenizer, args.seed, 128, 2048)
    texts = pd.read_parquet(CACHE/'wikitext2'/'validation.parquet')['text'].tolist()
    tokens = tokenizer('\n\n'.join(texts), return_tensors='pt').input_ids
    record = {'started_utc': datetime.now(timezone.utc).isoformat(), 'config': vars(args),
              'phase': 'development screening', 'eval_split': 'WikiText-2 validation',
              'calibration_sha256': info['token_sha256'], 'evaluation_sha256': digest_tensor(tokens),
              'device': torch.cuda.get_device_name(0),
              'code_sha256': {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
                              [Path(__file__),ROOT/'ccpack/core.py', ROOT/'ccpack/torch_methods.py']}}
    try:
        model = OPTForCausalLM.from_pretrained(CACHE/'opt-125m', torch_dtype=torch.float16,
                                             local_files_only=True, attn_implementation='eager').eval().to('cuda')
        model.config.use_cache = False
        torch.cuda.reset_peak_memory_stats(); torch.cuda.synchronize()
        start = time.perf_counter()
        record['layers'] = [] if args.grouping == 'dense' else compress(
            model, calibration, args.grouping, args.compensation, args.rho, args.seed, artifacts)
        torch.cuda.synchronize()
        record['compression_seconds'] = time.perf_counter() - start
        record.update(evaluate(model, tokens, 2048))
        record['peak_allocated_MiB'] = torch.cuda.max_memory_allocated()/2**20
        record['peak_reserved_MiB'] = torch.cuda.max_memory_reserved()/2**20
        record['status'] = 'completed'
        print('RESULT', {k:v for k,v in record.items() if k not in {'layers','window_nll','code_sha256'}}, flush=True)
    except Exception as e:
        record.update(status='failed', error=repr(e), traceback=traceback.format_exc())
        traceback.print_exc()
    finally:
        record['finished_utc'] = datetime.now(timezone.utc).isoformat()
        with output.open('a', encoding='utf-8') as f: f.write(json.dumps(record)+'\n')
    if record['status'] != 'completed': raise RuntimeError('G2 run failed; retained in ledger')


if __name__ == '__main__': main()
