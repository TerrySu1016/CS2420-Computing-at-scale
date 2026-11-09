"""Two descriptive pristine-model activation collections, after the main queue."""
import gc
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import torch
from transformers import OPTForCausalLM
from validation.prepare_phase3 import digest
from validation.provenance import snapshot
from validation.run_opt import CACHE, digest_tensor


@torch.no_grad()
def main():
    profile_path = ROOT / 'validation/results/calibration_zero_profile.json'
    profile = json.loads(profile_path.read_text())
    hold_path = ROOT / 'validation/phase3_holdout.json'
    hold = json.loads(hold_path.read_text())
    sources = snapshot([Path(__file__), ROOT / 'validation/ACTIVATION_AUDIT_PROTOCOL.md'])
    launch_path = ROOT / 'validation/activation_audit_launch.json'
    spec = {'source_sha256': sources, 'calibration_profile_sha256': digest(profile_path),
            'heldout_manifest_sha256': digest(hold_path), 'models': ['opt125', 'opt350']}
    if launch_path.exists():
        previous = json.loads(launch_path.read_text())
        assert all(previous[k] == v for k, v in spec.items())
    else:
        launch_path.write_text(json.dumps({'created_utc': datetime.now(timezone.utc).isoformat(), **spec}, indent=2))
    print('Activation audit frozen; waiting for all bracket evaluations.', flush=True)
    while True:
        path = ROOT / 'validation/results/followup350_bracket.jsonl'
        rows = [json.loads(s) for s in path.read_text().splitlines()] if path.exists() else []
        latest = {json.dumps(r['config'], sort_keys=True): r for r in rows}
        if any(r['status'] == 'failed' for r in latest.values()):
            raise RuntimeError('Inspect bracket failure before allocating GPU')
        if sum(r['status'] == 'completed' for r in rows) == 9:
            break
        time.sleep(20)
    torch.set_num_threads(4)
    torch.manual_seed(2420502)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    tokens = torch.load(ROOT / hold['token_path'], weights_only=True)
    assert tokens.shape == (64, 2048) and digest_tensor(tokens) == hold['token_sha256']
    ledger = ROOT / 'validation/results/activation_audit.jsonl'
    completed = [json.loads(s) for s in ledger.read_text().splitlines()] if ledger.exists() else []
    for short, folder in [('opt125', 'opt-125m'), ('opt350', 'opt-350m')]:
        if any(r['model'] == short and r['status'] == 'completed' for r in completed):
            continue
        record = {'model': short, 'status': 'started', 'started_utc': datetime.now(timezone.utc).isoformat(),
                  'launch_sha256': digest(launch_path), 'heldout_sha256': hold['token_sha256'],
                  'observed_token_positions': tokens.numel(), 'pristine_dense': True}
        try:
            model = OPTForCausalLM.from_pretrained(CACHE / folder, torch_dtype=torch.float16,
                                                  local_files_only=True, attn_implementation='eager').eval().to('cuda')
            model.config.use_cache = False
            active, observed, hooks = {}, {}, []
            for i, block in enumerate(model.model.decoder.layers):
                active[i] = torch.zeros(block.fc2.in_features, dtype=torch.bool, device='cuda')
                observed[i] = 0
                def collect(module, args, index=i):
                    x = args[0].detach().reshape(-1, module.in_features)
                    if not torch.isfinite(x).all():
                        raise ValueError('Nonfinite activation')
                    active[index].logical_or_((x != 0).any(0))
                    observed[index] += x.shape[0]
                hooks.append(block.fc2.register_forward_pre_hook(collect))
            for j, ids in enumerate(tokens):
                output = model(ids[None, :].to('cuda'), use_cache=False)
                del output
                if (j + 1) % 16 == 0:
                    print(short, 'activation windows', j + 1, flush=True)
            layers = []
            for i in active:
                assert observed[i] == tokens.numel()
                zeros = set(torch.where(~active[i])[0].tolist())
                seed_sets = [set(next(r for r in profile['points'] if r['model'] == short and r['seed'] == s)
                                 ['layers'][i]['zero_indices']) for s in [0, 1, 2]]
                layers.append({'block': i, 'width': len(active[i]), 'heldout_zero_indices': sorted(zeros),
                               'heldout_zero_count': len(zeros),
                               'calibration_zero_counts': list(map(len, seed_sets)),
                               'calibration_and_heldout_zero_counts': [len(v & zeros) for v in seed_sets],
                               'calibration_zero_but_heldout_active_counts': [len(v - zeros) for v in seed_sets]})
            for hook in hooks:
                hook.remove()
            record.update(status='completed', layers=layers)
            del model, active
            gc.collect()
            torch.cuda.empty_cache()
        except Exception as error:
            record.update(status='failed', error=repr(error))
            raise
        finally:
            record['finished_utc'] = datetime.now(timezone.utc).isoformat()
            with ledger.open('a', encoding='utf8') as stream:
                stream.write(json.dumps(record) + '\n')
        print('Activation audit complete', short, flush=True)
    rows = [json.loads(s) for s in ledger.read_text().splitlines()]
    rows = [r for r in rows if r['status'] == 'completed']
    assert len(rows) == 2 and {r['model'] for r in rows} == {'opt125', 'opt350'}
    lines = ['# Exploratory activation audit on development documents', '',
             'Pristine dense models, 64 existing C4 development windows, 131,072 observed token positions '
             'per layer. These two forward-pass collections are not compression evaluations or fresh '
             'confirmation. Zero means exactly zero at every observed FP16 activation. Results cannot '
             'establish inactivity on all future inputs or isolate model-size/architecture effects.', '',
             '| Model | Block (0-based) | Held-out-zero features | Calibration-zero features active on held-out, seeds 0 / 1 / 2 |',
             '|---|---:|---:|---|']
    for row in rows:
        for layer in row['layers']:
            lines.append(f"| {row['model']} | {layer['block']} | {layer['heldout_zero_count']} | " +
                         ' / '.join(map(str, layer['calibration_zero_but_heldout_active_counts'])) + ' |')
    lines += ['', 'This is an observational explanation to investigate, not a causal ablation of hybrid '
              'allocation. A feature that is inactive on calibration can activate on held-out data; the '
              'table retains such exceptions. The compiler pass has a different guarantee: once the '
              'packed FC2 weight column is identically zero, its producer can be removed for any input.', '',
              '[Protocol](./ACTIVATION_AUDIT_PROTOCOL.md) · [Raw audit](./results/activation_audit.jsonl) · '
              '[Calibration profile](./CALIBRATION_ZERO_PROFILE.md)']
    (ROOT / 'validation/ACTIVATION_AUDIT_REPORT.md').write_text('\n'.join(lines) + '\n', encoding='utf8')


if __name__ == '__main__':
    main()
