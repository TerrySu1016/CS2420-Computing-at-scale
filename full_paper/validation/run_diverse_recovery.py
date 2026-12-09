"""Matched unique-data recovery trajectories with immutable intermediate results."""
import argparse, gc, hashlib, json, math, sys, time, traceback
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd
import torch
from transformers import AutoTokenizer, OPTForCausalLM
from validation.run_opt import CACHE, digest_tensor, evaluate
from validation.prepare_phase3 import digest
from validation.run_cheap_recovery import frozen_state_digest

LAUNCH = ROOT/'validation/diverse_recovery_launch.json'
LEDGER = ROOT/'validation/results/diverse_recovery.jsonl'


@contextmanager
def deployment_view(model, trainable_names):
    """Evaluate FP16 weights without quantizing the continuing FP32 trajectory."""
    params = dict(model.named_parameters())
    backup = {n: params[n].detach().cpu().clone() for n in trainable_names}
    cpu_rng = torch.get_rng_state()
    cuda_rng = torch.cuda.get_rng_state_all() if torch.cuda.is_available() else None
    was_training = model.training
    try:
        model.eval().half()
        yield
    finally:
        model.float()
        with torch.no_grad():
            for name, tensor in backup.items():
                params[name].copy_(tensor)
        model.train(was_training)
        torch.set_rng_state(cpu_rng)
        if cuda_rng is not None:
            torch.cuda.set_rng_state_all(cuda_rng)


@torch.no_grad()
def build(model, mode, launch):
    details = []
    if mode == 'cc':
        from validation.run_trajectory_recovery import restore_cc
        state = restore_cc(model, launch['cc_parent'])
        masks = {}
        for i, block in enumerate(model.model.decoder.layers):
            for name, layer in block.named_modules():
                if isinstance(layer, torch.nn.Linear):
                    key = f'{i}.{name}'
                    masks[f'model.decoder.layers.{key}.weight'] = (
                        state[key]['keep'].cuda() if key in state else
                        torch.ones_like(layer.weight, dtype=torch.bool))
        hw = dict(launch['cc_parent']['hardware'])
        hw.update(area_ratio=1.02105924, area_adjusted_full_tiles=6246*1.02105924)
        del state
    else:
        from validation.run_phase3 import load_cache
        from validation.run_phase4_curves import slice_ffn
        parent = launch['graph_parents'][mode]
        widths = parent['hardware']['allocation']
        _, moments = load_cache(0)
        for i, block in enumerate(model.model.decoder.layers):
            if widths[i] < 3072:
                details.append({'block': i, 'graph': slice_ffn(block, moments[f'{i}.fc2'].cuda(), widths[i])})
        masks = {f'model.decoder.layers.{i}.{name}.weight': torch.ones_like(layer.weight, dtype=torch.bool)
                 for i, block in enumerate(model.model.decoder.layers)
                 for name, layer in block.named_modules() if isinstance(layer, torch.nn.Linear)}
        hw = parent['hardware']; del moments
    gc.collect(); torch.cuda.empty_cache()
    return masks, details, hw


def append(record):
    with LEDGER.open('a', encoding='utf8') as stream:
        stream.write(json.dumps(record)+'\n')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', required=True, choices=['cc', 'graph_fine', 'graph_kl'])
    args = parser.parse_args(); config = vars(args)
    launch = json.loads(LAUNCH.read_text())
    assert config in launch['plans']
    for path, sha in {**launch['source_sha256'], **launch['asset_sha256']}.items():
        assert digest(ROOT/path) == sha, path
    old = [json.loads(s) for s in LEDGER.read_text().splitlines()] if LEDGER.exists() else []
    if any(r['config'] == config and r['status'] == 'completed' for r in old):
        return
    if any(r['config'] == config for r in old):
        raise RuntimeError('Existing attempt: preserve evidence and inspect before restarting')
    directory = CACHE/'diverse_recovery'/args.mode
    if directory.exists():
        raise RuntimeError('Preserve existing checkpoints')
    directory.mkdir(parents=True)
    torch.set_num_threads(4); torch.manual_seed(242065); np.random.seed(242065)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    data = json.loads((ROOT/'validation/diverse_recovery_data.json').read_text())['groups']['recovery']
    tokens = torch.load(ROOT/data['token_path'], weights_only=True)
    assert digest_tensor(tokens) == data['token_sha256'] and tokens.shape == (20480, 512)
    tokenizer = AutoTokenizer.from_pretrained(CACHE/'opt-125m', local_files_only=True, use_fast=False)
    wt = tokenizer('\n\n'.join(pd.read_parquet(CACHE/'wikitext2/validation.parquet')['text']), return_tensors='pt').input_ids
    hold = json.loads((ROOT/'validation/phase3_holdout.json').read_text())
    c4 = torch.load(ROOT/hold['token_path'], weights_only=True)
    record = {'config': config, 'started_utc': datetime.now(timezone.utc).isoformat(),
              'launch_sha256': digest(LAUNCH), 'source_sha256': launch['source_sha256'],
              'training_token_sha256': data['token_sha256'], 'validation_sha256': digest_tensor(wt),
              'development_c4_sha256': digest_tensor(c4), 'development_only': True,
              'no_gradient_retraining': False, 'microbatch': 4, 'accumulation': 2}
    hooks = []
    try:
        model = OPTForCausalLM.from_pretrained(CACHE/'opt-125m', local_files_only=True,
                    torch_dtype=torch.float16, attn_implementation='eager').eval().cuda()
        model.config.use_cache = False
        start = time.perf_counter()
        masks, record['build_details'], record['hardware'] = build(model, args.mode, launch)
        record['initialization_seconds'] = time.perf_counter()-start
        record['before'] = {'validation': evaluate(model, wt, 2048),
                            'c4_development': evaluate(model, c4.reshape(1, -1), 2048)}
        parent = launch['cc_parent'] if args.mode == 'cc' else launch['graph_parents'][args.mode]['before']
        for key, parent_key in [('validation', 'validation'), ('c4_development', 'development_c4' if args.mode == 'cc' else 'c4_heldout')]:
            assert abs(math.log(record['before'][key]['ppl']/parent[parent_key]['ppl'])) < 2e-6
        model.float()
        for p in model.parameters():
            p.requires_grad_(False)
        params = dict(model.named_parameters()); trainable = []
        record['mask_sha256'] = {n: digest_tensor(m) for n, m in masks.items()}
        for name, mask in masks.items():
            params[name].requires_grad_(True); trainable.append(params[name])
            hooks.append(params[name].register_hook(lambda g, mask=mask: g*mask))
        record['trainable_retained_weights'] = sum(int(m.sum()) for m in masks.values())
        frozen = frozen_state_digest(model, set(masks))
        record['frozen_parameters_sha256'] = frozen
        optimizer = torch.optim.AdamW(trainable, lr=1e-5, weight_decay=0, foreach=False)
        scaler = torch.amp.GradScaler('cuda', init_scale=128., growth_interval=1000000)
        model.train(); model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant': False})
        torch.manual_seed(242065); torch.cuda.reset_peak_memory_stats()
        training_seconds = 0.; history = []; endpoints = []; skipped = 0
        interval = time.perf_counter()
        for step in range(2560):
            optimizer.zero_grad(set_to_none=True)
            lr = 1e-5*min(1., (step+1)/16)
            for group in optimizer.param_groups:
                group['lr'] = lr
            total = 0.
            for j in range(2):
                batch = tokens[step*8+j*4:step*8+(j+1)*4].cuda()
                with torch.autocast('cuda', dtype=torch.float16):
                    logits = model(batch, use_cache=False).logits[:, :-1]
                    loss = torch.nn.functional.cross_entropy(logits.reshape(-1, logits.shape[-1]).float(), batch[:, 1:].reshape(-1))
                if not torch.isfinite(loss):
                    raise FloatingPointError('Nonfinite loss')
                total += float(loss.detach()); scaler.scale(loss/2).backward()
                del logits, loss, batch
            scaler.unscale_(optimizer)
            norm = torch.nn.utils.clip_grad_norm_(trainable, 1.)
            old_scale = scaler.get_scale(); scaler.step(optimizer); scaler.update()
            skipped += int(scaler.get_scale() < old_scale)
            with torch.no_grad():
                for name, mask in masks.items():
                    params[name].mul_(mask)
            if skipped:
                raise RuntimeError('Skipped optimizer update: unequal-update protocol')
            if (step+1) % 16 == 0:
                item = {'step': step+1, 'loss': total/2, 'lr': lr, 'gradient_norm': float(norm)}
                history.append(item)
                print('UNIQUE RECOVERY', args.mode, step+1, 'loss', total/2,
                      'seconds', training_seconds+time.perf_counter()-interval, flush=True)
            if step+1 in (256, 1024, 2560):
                torch.cuda.synchronize(); training_seconds += time.perf_counter()-interval
                assert frozen_state_digest(model, set(masks)) == frozen
                assert all(torch.all(params[n][~m] == 0) for n, m in masks.items())
                endpoint = {'updates': step+1, 'input_tokens': (step+1)*4096,
                            'prediction_targets': (step+1)*8*511, 'training_seconds': training_seconds,
                            'training_peak_allocated_MiB': torch.cuda.max_memory_allocated()/2**20,
                            'frozen_parameters_unchanged': True, 'masked_weights_remain_zero': True,
                            'skipped_updates': skipped}
                optimizer.zero_grad(set_to_none=True)
                with deployment_view(model, set(masks)):
                    path = directory/f'weights_{step+1}.pt'
                    state = {n: t.detach().cpu().clone() for n, t in model.state_dict().items()
                             if n.startswith('model.decoder.layers.')}
                    torch.save({'decoder_state': state, 'config': config, 'updates': step+1,
                                'launch_sha256': digest(LAUNCH)}, path)
                    endpoint.update(endpoint_path=str(path.relative_to(ROOT)), endpoint_sha256=digest(path))
                    endpoint['after'] = {'validation': evaluate(model, wt, 2048),
                                         'c4_development': evaluate(model, c4.reshape(1, -1), 2048)}
                    del state
                assert frozen_state_digest(model, set(masks)) == frozen
                endpoints.append(endpoint)
                append({**record, 'status': 'checkpoint', 'endpoint': endpoint,
                        'recorded_utc': datetime.now(timezone.utc).isoformat()})
                print('UNIQUE RESULT', args.mode, step+1,
                      {k: v['ppl'] for k, v in endpoint['after'].items()}, flush=True)
                interval = time.perf_counter()
        record.update(status='completed', endpoints=endpoints, training_history=history,
                      training_seconds=training_seconds, optimizer_updates=2560, skipped_updates=skipped)
    except Exception as exc:
        record.update(status='failed', error=repr(exc), traceback=traceback.format_exc())
        traceback.print_exc()
    finally:
        for hook in hooks:
            hook.remove()
        record['finished_utc'] = datetime.now(timezone.utc).isoformat(); append(record)
    if record['status'] != 'completed':
        raise RuntimeError('Failed attempt retained')


if __name__ == '__main__':
    main()
