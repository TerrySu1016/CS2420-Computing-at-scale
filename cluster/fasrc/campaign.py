"""Finite Slurm dependency graph for the first scale pilot; no recurring service.

GPU workers run one model's methods consecutively. Downloads and reporting use
CPU allocations. Every GPU stage must finish before the next stage is eligible,
so two array slots enforce a campaign-wide maximum of two concurrent GPUs.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
METHODS = ('channel_obs_ls', 'pair_ria_ls', 'chain_ria_ls', 'contiguous_nm_ls')
MODELS = {'small': (0, 4), 'medium': (1, 5)}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value, *, exclusive=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if exclusive:
        with path.open('x', encoding='utf-8') as stream:
            json.dump(value, stream, indent=2)
            stream.write('\n')
    else:
        temporary = path.with_suffix(path.suffix + '.tmp')
        temporary.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')
        temporary.replace(path)


def fingerprints(repo):
    repo = Path(repo)
    paths = [*sorted((repo / 'ccpack').glob('*.py')),
             *sorted((repo / 'validation/cluster_scale').glob('*.py')),
             repo / 'validation/cluster_scale/model_catalog.json',
             repo / 'validation/assets_manifest.json', repo / 'requirements-validation.txt',
             repo / 'cluster/fasrc/campaign.py', repo / 'cluster/fasrc/campaign.sbatch',
             repo / 'cluster/fasrc/probe.py']
    return {p.relative_to(repo).as_posix(): digest(p) for p in paths}


def stages():
    return [
        dict(name='assets', mode=['assets'], partition='shared', cpus=4, memory='16G', hours=2),
        dict(name='small', mode=['worker', '--tier', 'small'], partition='gpu',
             cpus=4, memory='32G', hours=4, array='0-1%2', gpus='nvidia_a100-sxm4-80gb:1'),
        dict(name='small_gate', mode=['report', '--tier', 'small', '--strict'],
             partition='shared', cpus=1, memory='4G', minutes=10),
        dict(name='medium', mode=['worker', '--tier', 'medium'], partition='gpu',
             cpus=4, memory='64G', hours=8, array='0-1%2', gpus='nvidia_a100-sxm4-80gb:1'),
        dict(name='report', mode=['report', '--tier', 'all'], partition='shared',
             cpus=1, memory='4G', minutes=10, dependency_kind='afterany'),
    ]


def make_plan(repo, work, backup, name, cuda_module, python_module):
    if not re.fullmatch(r'[a-zA-Z0-9_-]{1,48}', name):
        raise ValueError('Campaign name must be 1..48 letters, digits, hyphens or underscores')
    for path in (repo, work, backup):
        if not Path(path).is_absolute():
            raise ValueError('Use absolute paths')
    return dict(schema=1, created_utc=datetime.now(timezone.utc).isoformat(), name=name,
                repo=str(repo), work=str(work), backup=str(backup),
                cuda_module=cuda_module, python_module=python_module,
                models={k: list(v) for k, v in MODELS.items()}, methods=list(METHODS),
                seed=11, width=4, max_concurrent_gpus=2,
                worker_gpu_hour_cap=24, bootstrap_gpu_hour_cap=1,
                scope='Development: FFN output projections; 75% columns retained; no gradient updates',
                source_sha256=fingerprints(repo), stages=stages())


def read_plan(path):
    plan = json.loads(Path(path).read_text(encoding='utf-8'))
    if fingerprints(plan['repo']) != plan['source_sha256']:
        raise RuntimeError('Source differs from frozen campaign manifest')
    if plan['models'] != {k: list(v) for k, v in MODELS.items()} or plan['methods'] != list(METHODS):
        raise RuntimeError('Unsupported experiment matrix')
    if plan['seed'] != 11 or plan['width'] != 4 or plan['stages'] != stages():
        raise RuntimeError('Campaign protocol changed')
    return plan


def run_root(plan):
    return Path(plan['work']) / 'campaigns' / plan['name']


def sbatch_command(plan, manifest, stage, dependency=None, *, test_only=False):
    backup = Path(plan['backup'])
    limit = f"{stage['hours']:02d}:00:00" if 'hours' in stage else f"00:{stage['minutes']:02d}:00"
    cmd = ['sbatch', '--test-only' if test_only else '--parsable', '--no-requeue',
           '--signal=B:TERM@120',
           '--kill-on-invalid-dep=yes', f"--job-name={plan['name']}-{stage['name']}",
           f"--partition={stage['partition']}", f"--cpus-per-task={stage['cpus']}",
           f"--mem={stage['memory']}", f'--time={limit}',
           f"--output={backup / 'slurm' / (stage['name'] + ('-%A_%a.log' if stage.get('array') else '-%j.log'))}"]
    if stage.get('gpus'):
        cmd.append(f"--gpus={stage['gpus']}")
    # Test one identical resource request; Slurm versions differ on testing arrays.
    if stage.get('array') and not test_only:
        cmd.append(f"--array={stage['array']}")
    if dependency:
        cmd.append(f"--dependency={stage.get('dependency_kind', 'afterok')}:{dependency}")
    return [*cmd, str(Path(plan['repo']) / 'cluster/fasrc/campaign.sbatch'),
            plan['repo'], str(manifest), plan['cuda_module'], plan['python_module'], *stage['mode']]


def bootstrap_dependency(job_id, runner=subprocess.run):
    if not re.fullmatch(r'[0-9]+', job_id):
        raise ValueError('Expected one numeric bootstrap job ID')
    result = runner(['sacct', '-nP', '-j', job_id, '--format=JobIDRaw,State,ExitCode'],
                    check=True, capture_output=True, text=True)
    rows = [r.split('|') for r in result.stdout.splitlines() if r.startswith(job_id + '|')]
    if len(rows) != 1:
        raise RuntimeError('Cannot verify setup job; inspect Slurm before submitting')
    state, exit_code = rows[0][1:3]
    if state == 'COMPLETED' and exit_code == '0:0':
        return None
    if state in ('PENDING', 'RUNNING', 'CONFIGURING', 'COMPLETING'):
        return job_id
    raise RuntimeError(f'Setup job is {state}, exit {exit_code}; downstream submission stopped')


def submit(plan, manifest, bootstrap_job, runner=subprocess.run):
    backup = Path(plan['backup'])
    (backup / 'slurm').mkdir(parents=True, exist_ok=True)
    receipt_path = backup / 'submission.json'
    # Never silently resubmit after success, partial submission or an ambiguous interruption.
    if receipt_path.exists():
        raise FileExistsError(f'Submission receipt already exists: {receipt_path}')
    dependency = bootstrap_dependency(bootstrap_job, runner)
    for stage in plan['stages']:
        runner(sbatch_command(plan, manifest, stage, dependency, test_only=True), check=True)
    receipt = dict(manifest=str(manifest), manifest_sha256=digest(manifest),
                   bootstrap_job=bootstrap_job, jobs=[], state='submitting')
    write_json(receipt_path, receipt, exclusive=True)
    for stage in plan['stages']:
        command = sbatch_command(plan, manifest, stage, dependency)
        receipt['pending_request'] = dict(stage=stage['name'], command=command)
        write_json(receipt_path, receipt)
        result = runner(command, check=True, capture_output=True, text=True)
        job = result.stdout.strip().split(';')[0]
        if not job.isdigit():
            raise RuntimeError('Unrecognized submission response; inspect queue, do not retry')
        receipt['jobs'].append(dict(stage=stage['name'], job_id=job, depends_on=dependency,
                                    dependency_kind=stage.get('dependency_kind', 'afterok')))
        receipt.pop('pending_request')
        write_json(receipt_path, receipt)
        print(json.dumps(receipt['jobs'][-1]), flush=True)
        dependency = job
    receipt['state'] = 'submitted'
    write_json(receipt_path, receipt)
    return receipt


def execute(plan, args, log_path):
    """Run on an allocated node. Keep a durable log while the process is running."""
    executable = Path(plan['work']) / 'venv/bin/python'
    if not os.environ.get('SLURM_JOB_ID'):
        raise RuntimeError('Campaign workloads must run inside a Slurm allocation')
    env = os.environ.copy()
    env['HF_HOME'] = str(Path(plan['work']) / 'huggingface')
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open('x', encoding='utf-8') as log:
        print('RUN', json.dumps(args), flush=True)
        with subprocess.Popen([str(executable), '-u', *args], cwd=plan['repo'], env=env,
                              stdout=log, stderr=subprocess.STDOUT) as process:
            try:
                code = process.wait()
                if code:
                    raise subprocess.CalledProcessError(code, args)
            except BaseException:
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=45)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
                raise


def assets(plan):
    logs = Path(plan['backup']) / 'logs'
    for index in [*MODELS['small'], *MODELS['medium']]:
        execute(plan, ['validation/cluster_scale/prepare.py', '--data-dir',
                      str(Path(plan['work']) / 'data'), '--model-index', str(index)],
                logs / f'prepare-{index}.log')


def endpoint_name(index, method, smoke=False):
    return f"model-{index}__{method}__{'smoke' if smoke else 'development'}"


def worker(plan, tier, slot):
    indices = MODELS[tier]
    if slot not in range(len(indices)):
        raise ValueError('Invalid array task index')
    index = indices[slot]
    backup = Path(plan['backup'])
    execute(plan, ['cluster/fasrc/probe.py'], backup / 'logs' / f'probe-{index}.log')
    # All format smoke checks precede this model's first full-context comparison.
    for smoke in (True, False):
        for method in METHODS:
            name = endpoint_name(index, method, smoke)
            output = run_root(plan) / 'runs' / name
            args = ['validation/cluster_scale/pilot.py', '--model-index', str(index),
                    '--method', method, '--width', str(plan['width']), '--seed', str(plan['seed']),
                    '--data-dir', str(Path(plan['work']) / 'data'), '--output', str(output)]
            if smoke:
                args.extend(['--smoke', '--samples', '2', '--length', '128', '--max-windows', '2'])
            try:
                execute(plan, args, backup / 'logs' / (name + '.log'))
                record = json.loads((output / 'result.json').read_text(encoding='utf-8'))
                if record['status'] != 'completed':
                    raise RuntimeError(f'Incomplete endpoint: {name}')
            finally:
                # Preserve completed and failed evidence; endpoint weights are not requested.
                if (output / 'result.json').exists():
                    target = backup / 'runs' / name
                    target.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(output / 'result.json', target / 'result.json')


def summarize(plan, tier):
    indices = [*MODELS['small'], *MODELS['medium']] if tier == 'all' else MODELS[tier]
    rows, errors, references = [], [], {}
    expected_sources = {k: v for k, v in plan['source_sha256'].items()
                        if k.startswith(('ccpack/', 'validation/cluster_scale/'))
                        or k == 'requirements-validation.txt'}
    catalog = json.loads((Path(plan['repo']) / 'validation/cluster_scale/model_catalog.json').read_text())
    for index in indices:
        for method in METHODS:
            path = Path(plan['backup']) / 'runs' / endpoint_name(index, method) / 'result.json'
            if not path.exists():
                errors.append(f'Missing endpoint: {path.name} in {path.parent.name}')
                continue
            record = json.loads(path.read_text(encoding='utf-8'))
            config = record.get('config', {})
            if record.get('status') != 'completed':
                errors.append(f'Failed endpoint: {path.parent.name}')
                continue
            if record.get('source_sha256') != expected_sources or record.get('model') != catalog[index]:
                errors.append(f'Frozen source/model mismatch: {path.parent.name}')
                continue
            datasets = {'wikitext_validation', 'c4_development'}
            if any(set(record.get(k, {})) != datasets for k in
                   ('dense', 'compressed', 'delta_nll', 'relative_ppl_increase')):
                errors.append(f'Evaluation coverage mismatch: {path.parent.name}')
                continue
            if (config.get('model_index'), config.get('method'), config.get('width'),
                config.get('seed'), config.get('samples'), config.get('length'),
                config.get('smoke'), config.get('max_windows')) != (index, method, 4, 11, 128, 2048, False, 0):
                errors.append(f'Protocol mismatch: {path.parent.name}')
                continue
            identity = {key: record[key] for key in ('model', 'source_sha256', 'data')}
            if index in references and identity != references[index][0]:
                errors.append(f'Pairing/provenance mismatch: {path.parent.name}')
                continue
            if index in references:
                dense = references[index][1]
                if set(dense) != set(record['dense']) or any(
                    not math.isclose(record['dense'][k]['nll_nats'], dense[k]['nll_nats'],
                                     abs_tol=1e-5, rel_tol=0) for k in dense):
                    errors.append(f'Dense reference mismatch: {path.parent.name}')
                    continue
            else:
                references[index] = (identity, record['dense'])
            for dataset, delta in record['delta_nll'].items():
                computed = record['compressed'][dataset]['nll_nats'] - record['dense'][dataset]['nll_nats']
                if not math.isfinite(delta) or not math.isclose(delta, computed, abs_tol=1e-10, rel_tol=0):
                    errors.append(f'Invalid loss difference: {path.parent.name}')
                    continue
                rows.append(dict(model_index=index, model=record['model']['model_id'],
                                 method=method, dataset=dataset, delta_nll=delta,
                                 relative_ppl_increase=record['relative_ppl_increase'][dataset],
                                 seconds=record['seconds'], peak_allocated_MiB=record['peak_allocated_MiB'],
                                 result_sha256=digest(path)))
    baselines = {(r['model_index'], r['dataset']): r['delta_nll']
                 for r in rows if r['method'] == 'channel_obs_ls'}
    for row in rows:
        baseline = baselines.get((row['model_index'], row['dataset']))
        row['nll_minus_channel_control'] = None if baseline is None else row['delta_nll'] - baseline
    return dict(stage='development only; no significance or hardware-speedup claim',
                tier=tier, complete=not errors, errors=errors, rows=rows,
                note='Two sizes per family are an initial comparison, not a scaling law; retain all outcomes.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['plan', 'submit', 'assets', 'worker', 'report'])
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--name', default='scale-pilot-20261121a')
    parser.add_argument('--work', type=Path)
    parser.add_argument('--backup', type=Path)
    parser.add_argument('--cuda-module', default='cuda/12.4.1-fasrc01')
    parser.add_argument('--python-module', default='python/3.10.13-fasrc01')
    parser.add_argument('--bootstrap-job')
    parser.add_argument('--tier', choices=['small', 'medium', 'all'])
    parser.add_argument('--strict', action='store_true')
    args = parser.parse_args()
    args.manifest = args.manifest.resolve()
    if args.mode == 'plan':
        if not args.work or not args.backup:
            parser.error('plan requires --work and --backup')
        plan = make_plan(ROOT, args.work.resolve(), args.backup.resolve(), args.name,
                         args.cuda_module, args.python_module)
        write_json(args.manifest, plan, exclusive=True)
        print(json.dumps(plan, indent=2))
        return
    plan = read_plan(args.manifest)
    if args.mode in ('worker', 'assets'):
        def interrupted(signum, frame):
            raise RuntimeError(f'Received signal {signum}; stopping and preserving evidence')
        signal.signal(signal.SIGTERM, interrupted)
    if args.mode == 'submit':
        if not args.bootstrap_job:
            parser.error('submit requires --bootstrap-job')
        submit(plan, args.manifest, args.bootstrap_job)
    elif args.mode == 'assets':
        assets(plan)
    elif args.mode == 'worker':
        if args.tier not in MODELS:
            parser.error('worker requires --tier small or medium')
        worker(plan, args.tier, int(os.environ['SLURM_ARRAY_TASK_ID']))
    else:
        if not args.tier:
            parser.error('report requires --tier')
        result = summarize(plan, args.tier)
        write_json(Path(plan['backup']) / f'report-{args.tier}.json', result)
        print(json.dumps(result, indent=2))
        if args.strict and not result['complete']:
            raise RuntimeError('Technical validation failed; next GPU stage must not start')


if __name__ == '__main__':
    main()
