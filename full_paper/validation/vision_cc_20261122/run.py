"""Frozen 26-endpoint, work-matched ordinary CC vision campaign."""
import argparse
from datetime import datetime, timezone
import gc
import hashlib
import json
from pathlib import Path
import random
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import timm
import torch
from torch.utils.data import DataLoader
from torchvision import transforms
from torchvision.transforms import InterpolationMode

from ccpack.ordinary_cc import anchored_inverse, deleted_support_ls, partial_pair_mask, selector_reference
from ccpack.torch_methods import channel_ls
from validation.vision_data import Images
from validation.run_vision import evaluate

MODELS = ['convnext_base.fb_in1k', 'deit_base_patch16_224.fb_in1k']
SEEDS = [61, 73]
BUDGETS = [.05, .10]
METHODS = ['cc_wanda', 'cc_wanda_ls', 'channel_wanda_ls']
OUT = ROOT / 'validation/results/vision_cc_20261122'


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(2**20), b''):
            h.update(chunk)
    return h.hexdigest()


def utc():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, indent=2), encoding='utf-8')
    temporary.replace(path)


def fc2_modules(model):
    return {n: m for n, m in model.named_modules() if n.endswith('mlp.fc2')}


@torch.no_grad()
def profile(model):
    records = {}
    handles = []
    def hook(name):
        def record(module, args, output):
            if isinstance(module, torch.nn.Linear):
                positions = output.numel() // module.out_features
                macs = positions * module.weight.numel()
            else:
                positions = output.shape[0] * output.shape[2] * output.shape[3]
                macs = output.numel() * module.weight[0].numel()
            records[name] = dict(macs=int(macs), positions=int(positions),
                                 shape=list(module.weight.shape))
        return record
    def attention(name):
        def record(module, args, output):
            b, n, d = args[0].shape
            records[name + '.qk_and_av'] = dict(macs=int(2*b*n*n*d), positions=n,
                                               shape=[b, n, d])
        return record
    for name, module in model.named_modules():
        if isinstance(module, (torch.nn.Linear, torch.nn.Conv2d)):
            handles.append(module.register_forward_hook(hook(name)))
        elif isinstance(module, timm.models.vision_transformer.Attention):
            handles.append(module.register_forward_hook(attention(name)))
    model(torch.zeros(1, 3, 224, 224, device='cuda'))
    for handle in handles:
        handle.remove()
    total = sum(r['macs'] for r in records.values())
    fc2 = sum(records[n]['macs'] for n in fc2_modules(model))
    plans = {}
    for fraction in BUDGETS:
        remove_fraction = fraction * total / fc2
        plan = {}
        for name, module in fc2_modules(model).items():
            width = module.weight.shape[1]
            removed = 2 * round(remove_fraction * width / 2)
            assert 0 < removed <= width // 2 and removed % 2 == 0
            fc1_name = name[:-3] + 'fc1'
            assert records[name]['macs'] == records[fc1_name]['macs']
            plan[name] = removed
        saved = sum(records[n]['macs'] * m / fc2_modules(model)[n].weight.shape[1]
                    for n, m in plan.items())
        assert abs(saved / total - fraction) < .0005
        plans[str(fraction)] = dict(removed_columns=plan, saved_macs=saved,
                                    actual_saving=saved/total, requested_saving=fraction)
    return dict(total_macs=total, fc2_macs=fc2, fc2_share=fc2/total,
                operators=records, plans=plans,
                excluded_work='Elementwise, softmax, normalization, bias, memory, selectors and routing')


def prepare_inputs():
    manifest_path = ROOT / 'validation/vision_split_manifest.json'
    manifest = json.loads(manifest_path.read_text())
    data_root = ROOT / '.cache/proposalc/imagenetv2/images'
    for part in ['calibration', 'evaluation']:
        for row in manifest[part]:
            if sha(data_root / row['path']) != row['sha256']:
                raise ValueError('Image hash mismatch: ' + row['path'])
    assert not ({r['sha256'] for r in manifest['calibration']} &
                {r['sha256'] for r in manifest['evaluation']})
    by_class = {}
    for row in manifest['calibration']:
        by_class.setdefault(int(Path(row['path']).parent.name), []).append(row)
    assert len(by_class) == 1000 and all(len(v) == 2 for v in by_class.values())
    draws = {}
    for seed in SEEDS:
        rng = random.Random(seed)
        draws[str(seed)] = [rng.choice(sorted(by_class[c], key=lambda x:x['path']))
                            for c in sorted(by_class)]
    transform = transforms.Compose([
        transforms.Resize(256, interpolation=InterpolationMode.BICUBIC),
        transforms.CenterCrop(224), transforms.ToTensor(),
        transforms.Normalize((.485, .456, .406), (.229, .224, .225))])
    loader_args = dict(batch_size=8, shuffle=False, num_workers=2,
                       pin_memory=True, persistent_workers=True)
    val_loader = DataLoader(Images([str(data_root/r['path']) for r in manifest['evaluation']],
                                  transform), **loader_args)
    cal_loaders = {int(seed): DataLoader(Images([str(data_root/r['path']) for r in rows],
                                             transform), **loader_args)
                   for seed, rows in draws.items()}
    split = dict(parent_manifest_sha256=sha(manifest_path), seeds=draws,
                 evaluation=manifest['evaluation'],
                 calibration_intersection_images=len({r['sha256'] for r in draws[str(SEEDS[0])]} &
                                                     {r['sha256'] for r in draws[str(SEEDS[1])]}))
    return split, cal_loaders, val_loader


@torch.no_grad()
def calibrate(model, loader, seed):
    start = time.perf_counter()
    chosen = fc2_modules(model)
    moments = {n: torch.zeros((m.weight.shape[1],)*2, device='cuda') for n, m in chosen.items()}
    counts = {n: 0 for n in chosen}
    samples = {}
    generators = {}
    for n in chosen:
        g = torch.Generator(device='cpu')
        g.manual_seed(seed + int(hashlib.sha256(n.encode()).hexdigest()[:8], 16))
        generators[n] = g
    def hook(name):
        def collect(module, args, output):
            x = args[0]
            if isinstance(module, torch.nn.Conv2d):
                assert module.groups == 1 and module.kernel_size == (1, 1)
                x = x.permute(0, 2, 3, 1)
            x = x.reshape(x.shape[0], -1, x.shape[-1])
            assert x.shape[1] >= 32
            positions = torch.rand(x.shape[:2], generator=generators[name]).argsort(1)[:, :32]
            selected = x[torch.arange(len(x), device=x.device)[:, None], positions.to(x.device)]
            selected = selected.reshape(-1, x.shape[-1]).float()
            moments[name].addmm_(selected.T, selected)
            counts[name] += len(selected)
            if name not in samples:
                samples[name] = selected[:4].cpu()
        return collect
    handles = [m.register_forward_hook(hook(n)) for n, m in chosen.items()]
    try:
        for images, _, _ in loader:
            model(images.to('cuda', non_blocking=True))
    finally:
        for handle in handles:
            handle.remove()
    torch.cuda.synchronize()
    assert set(counts.values()) == {32000}
    return dict(moments={n:(h/counts[n]).cpu() for n,h in moments.items()},
                counts=counts, samples=samples, seconds=time.perf_counter()-start)


@torch.no_grad()
def audit_narrow_mlp(mlp, channels, compressed_fc2):
    """Physically remove producer rows and consumer inputs on a real MLP block."""
    assert isinstance(mlp.fc1, torch.nn.Linear) and isinstance(mlp.fc2, torch.nn.Linear)
    assert isinstance(mlp.norm, torch.nn.Identity)
    generator = torch.Generator(device='cuda').manual_seed(542)
    x = torch.randn(2, 3, mlp.fc1.in_features, generator=generator, device='cuda')
    reference = mlp(x)
    hidden = torch.nn.functional.linear(x, mlp.fc1.weight[channels],
                                       mlp.fc1.bias[channels] if mlp.fc1.bias is not None else None)
    narrow = torch.nn.functional.linear(mlp.act(hidden), compressed_fc2[:, channels], mlp.fc2.bias)
    relative = (reference - narrow).norm() / reference.norm().clamp_min(1e-12)
    if relative > 2e-5:
        raise AssertionError('Narrow MLP mismatch: ' + str(relative.item()))
    return relative.item()


@torch.no_grad()
def compress(model, calibration, profile_data, budget, method, inverses):
    started = time.perf_counter()
    plan = profile_data['plans'][str(budget)]
    rows, artifacts = [], {}
    named = dict(model.named_modules())
    parameter_removed = 0
    for name, module in fc2_modules(model).items():
        w = module.weight.detach().flatten(1).clone()
        h = calibration['moments'][name].to('cuda')
        score = w.abs() * h.diag().clamp_min(0).sqrt()[None, :]
        removed = plan['removed_columns'][name]
        if method.startswith('cc_'):
            keep, groups = partial_pair_mask(score, removed)
            if method.endswith('_ls'):
                if name not in inverses:
                    inverses[name] = anchored_inverse(h).cpu()
                q = deleted_support_ls(w, inverses[name].to('cuda'), keep)
            else:
                q = w * keep
            sample = calibration['samples'][name].to('cuda')
            packed, occupancy = selector_reference(q, keep, groups, sample)
            reference = sample @ q.T
            residual = (packed-reference).norm() / reference.norm().clamp_min(1e-12)
            assert residual < 2e-5 and occupancy == 1
            audit = dict(selector_reference_relative_error=residual.item(),
                         physical_columns=len(groups), max_fan_in=max(map(len, groups)),
                         max_slot_occupancy=occupancy)
            parameter_removed += w.shape[0] * removed
            channel_indices = None
        else:
            columns_removed = removed // 2
            score_columns = score.square().sum(0)
            channels = torch.argsort(score_columns, descending=True, stable=True)[:w.shape[1]-columns_removed].sort().values
            keep = torch.zeros_like(w, dtype=torch.bool)
            keep[:, channels] = True
            q = channel_ls(w, h, channels)
            groups, channel_indices = None, channels.cpu()
            fc1 = named[name[:-3] + 'fc1']
            parameter_removed += columns_removed * (w.shape[0] + fc1.weight.shape[1] + int(fc1.bias is not None))
            audit = dict(physical_columns=len(channels), producer_rows_removed=columns_removed)
        assert torch.isfinite(q).all() and torch.count_nonzero(q[~keep]) == 0
        module.weight.copy_(q.reshape(module.weight.shape))
        if method == 'channel_wanda_ls':
            audit['physically_narrowed_mlp_relative_error'] = audit_narrow_mlp(named[name[:-4]], channels, q)
        delta = q - w
        raw_delta = w * keep - w
        damping = .01 * h.diag().mean()
        objective = torch.sum((delta @ h)*delta) + damping * delta.square().sum()
        raw_objective = torch.sum((raw_delta @ h)*raw_delta) + damping * raw_delta.square().sum()
        if method.endswith('_ls'):
            assert objective <= raw_objective * 1.0001 + 1e-5
        rows.append(dict(name=name, shape=list(w.shape), kept_weights=int(keep.sum()),
                         retained_fc2_fraction=float(keep.sum()/keep.numel()),
                         mask_sha256=hashlib.sha256(keep.cpu().numpy().tobytes()).hexdigest(),
                         local_nmse=(torch.sum((delta@h)*delta)/torch.sum((w@h)*w)).item(),
                         anchored_objective=objective.item(), masked_objective=raw_objective.item(), **audit))
        artifacts[name] = dict(weights=q.cpu(), keep=keep.cpu(), groups=groups,
                               retained_channel_indices=channel_indices)
    torch.cuda.synchronize()
    return rows, artifacts, dict(seconds=time.perf_counter()-started,
        saved_macs=plan['saved_macs'], actual_mac_saving=plan['actual_saving'],
        parameter_count_removed_in_compact_representation=parameter_removed,
        gradient_steps=0, retraining=False)


@torch.no_grad()
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--cache', type=Path, required=True)
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    torch.set_num_threads(4)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    torch.manual_seed(61)
    paths = ['validation/vision_cc_20261122/PROTOCOL.md', 'validation/vision_cc_20261122/run.py',
             'ccpack/ordinary_cc.py', 'ccpack/torch_methods.py', 'validation/vision_data.py',
             'validation/run_vision.py', 'validation/vision_assets_manifest.json',
             'validation/vision_split_manifest.json']
    identity = dict(sources={p:sha(ROOT/p) for p in paths}, models=MODELS, seeds=SEEDS,
                    saving_targets=BUDGETS, methods=METHODS, precision='float32',
                    torch=torch.__version__, timm=timm.__version__, gpu=torch.cuda.get_device_name(),
                    gradient_steps=0)
    run_id = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    if (OUT/'identity.json').exists():
        assert json.loads((OUT/'identity.json').read_text())['identity_sha256'] == run_id, 'Frozen identity changed'
    else:
        write_json(OUT/'identity.json', dict(identity_sha256=run_id, declared_utc=utc(), **identity))
        source_dir = OUT/'source'
        source_dir.mkdir(exist_ok=True)
        for p in paths:
            (source_dir/(sha(ROOT/p) + Path(p).suffix)).write_bytes((ROOT/p).read_bytes())
    print('Verifying existing image and checkpoint hashes', flush=True)
    assets = json.loads((ROOT/'validation/vision_assets_manifest.json').read_text())
    for row in assets['files']:
        if row['path'].endswith('model.safetensors'):
            assert sha(ROOT/Path(row['path'])) == row['sha256']
    split, cal_loaders, val_loader = prepare_inputs()
    write_json(OUT/'split.json', split)
    split_sha = sha(OUT/'split.json')
    write_json(OUT/'status.json', dict(status='running', started_utc=utc(), expected_endpoints=26,
                                     identity_sha256=run_id, large_cache=str(args.cache)))
    for name in MODELS:
        slug = name.split('.')[0]
        print('Loading', name, flush=True)
        model = timm.create_model(name, pretrained=False).eval()
        timm.models.load_checkpoint(model, str(ROOT/'.cache/proposalc/vision_models'/name/'model.safetensors'), strict=True)
        model.requires_grad_(False)
        dense_state = {k:v.detach().cpu().clone() for k,v in model.state_dict().items()}
        model.cuda()
        accounting = profile(model)
        write_json(OUT/(slug+'-work.json'), accounting)
        for seed in [None] + SEEDS:
            calibration, inverses = None, {}
            for budget in ([0] if seed is None else BUDGETS):
                for method in (['dense'] if seed is None else METHODS):
                    endpoint = f'{slug}-s{seed}-{int(budget*100):02d}-{method}'
                    output = OUT/(endpoint+'.json')
                    if output.exists():
                        previous = json.loads(output.read_text())
                        assert previous['identity_sha256'] == run_id and previous['split_sha256'] == split_sha
                        if previous['status'] == 'completed':
                            continue
                        raise RuntimeError('Prior failed endpoint requires explicit investigation: '+endpoint)
                    model.load_state_dict(dense_state, strict=True)
                    if seed is not None and calibration is None:
                        cal_path = args.cache/f'{slug}-s{seed}-{run_id[:12]}-covariance.pt'
                        if cal_path.exists():
                            calibration = torch.load(cal_path, map_location='cpu')
                        else:
                            print('Calibrating', name, seed, flush=True)
                            calibration = calibrate(model, cal_loaders[seed], seed)
                            torch.save(calibration, cal_path)
                    record = dict(endpoint=endpoint, model=name, seed=seed, target_mac_saving=budget,
                        method=method, started_utc=utc(), identity_sha256=run_id,
                        split_sha256=split_sha, status='running', gradient_steps=0,
                        parameters=sum(p.numel() for p in model.parameters()),
                        total_dense_macs=accounting['total_macs'])
                    print('Running', endpoint, flush=True)
                    torch.cuda.reset_peak_memory_stats()
                    try:
                        if method != 'dense':
                            rows, payload, compression = compress(model, calibration, accounting, budget, method, inverses)
                            artifact = args.cache/(endpoint+'-'+run_id[:12]+'.pt')
                            torch.save(dict(identity_sha256=run_id, endpoint=endpoint, layers=payload), artifact)
                            record.update(layers=rows, compression=compression,
                                artifact=dict(path=str(artifact), sha256=sha(artifact), bytes=artifact.stat().st_size),
                                calibration_images=1000, covariance_positions_per_layer=32000,
                                calibration_seconds=calibration['seconds'])
                            del payload
                        assert not torch.is_grad_enabled() and not any(p.requires_grad for p in model.parameters())
                        record.update(evaluate(model, val_loader))
                        record.update(status='completed', peak_allocated_MiB=torch.cuda.max_memory_allocated()/2**20)
                    except Exception as exc:
                        record.update(status='failed', error=repr(exc), traceback=traceback.format_exc())
                        raise
                    finally:
                        record['finished_utc'] = utc()
                        write_json(output, record)
                    print('RESULT', endpoint, record['accuracy'], flush=True)
                    write_json(OUT/'status.json', dict(status='running', last_endpoint=endpoint,
                        completed_endpoints=len(list(OUT.glob('*-s*-*.json'))), expected_endpoints=26,
                        updated_utc=utc(), identity_sha256=run_id))
            del calibration, inverses
            gc.collect()
        del model, dense_state
        gc.collect()
        torch.cuda.empty_cache()
    write_json(OUT/'status.json', dict(status='completed', completed_endpoints=26,
                                     expected_endpoints=26, finished_utc=utc(), identity_sha256=run_id))


if __name__ == '__main__':
    main()
