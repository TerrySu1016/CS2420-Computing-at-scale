"""Finite, fail-closed campaign. No automatic retries or ungated scale-up."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from ccpack.nm_assignment import CONTROLS
from validation.cluster_scale.grouping_gate import promotion
from validation.cluster_scale.grouping_pilot import atomic_json
from validation.cluster_scale.pilot import source_hashes

CONTROL_SCALE_MODELS = {'controls-scale': (1, 5), 'controls-larger': (2, 6),
                       'controls-opt-larger': (2,)}


def controls_ready(records, expected_sources):
    """A separate characterization gate, never changes candidate promotion."""
    if len(records) != 2 or {r['config']['model_index'] for r in records} != {0, 4}:
        raise ValueError('Both unique small-model parents required')
    for record in records:
        config = record['config']
        if record['status'] != 'completed' or config['smoke']:
            raise ValueError('Completed full parents required')
        if (config['samples'], config['length'], config['seed'], config['width']) != (128, 2048, 11, 4):
            raise ValueError('Parent protocol mismatch')
        if record['source_sha256'] != expected_sources:
            raise ValueError('Scientific source mismatch')
        for method in CONTROLS:
            entry = record['methods'][method]
            if entry['status'] != 'completed':
                raise ValueError('Unfinished control')
            for dataset in ('wikitext_validation', 'c4_development'):
                if not entry['relative_ppl_increase'][dataset] <= .10:
                    raise ValueError('Parent control exceeds quality limit')
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--work', required=True)
    parser.add_argument('--budget-seconds', type=int, default=11400)
    parser.add_argument('--mode', choices=['grouping', 'qwen-bf16', *CONTROL_SCALE_MODELS], default='grouping')
    parser.add_argument('--parent-work')
    args = parser.parse_args()
    work = Path(args.work)
    output = work / 'output'
    output.mkdir(exist_ok=True)
    ledger_path = output / 'campaign.json'
    if ledger_path.exists():
        raise RuntimeError('Existing campaign ledger; refusing duplicate execution')
    started = time.monotonic()
    deadline = started + args.budget_seconds
    ledger = {'status': 'running', 'started_utc': datetime.now(timezone.utc).isoformat(),
        'budget_seconds': args.budget_seconds, 'mode': args.mode, 'runs': [],
        'excluded_fasrc_methods': ['channel_obs_ls', 'pair_ria_ls', 'chain_ria_ls', 'contiguous_nm_ls']}
    save = lambda: atomic_json(ledger_path, ledger)
    save()
    def execute(name, command):
        remaining = int(deadline-time.monotonic())
        if remaining < 300:
            raise TimeoutError('Less than five minutes left; preserving incomplete campaign')
        item = {'name': name, 'command': command, 'status': 'running'}
        ledger['runs'].append(item)
        save()
        with (output / f'{name}.log').open('w', encoding='utf-8') as log:
            process = subprocess.Popen(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                                       start_new_session=True)
            try:
                code = process.wait(timeout=remaining)
            except subprocess.TimeoutExpired:
                import signal
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
                item['status'] = 'timed_out'
                save()
                raise TimeoutError(name)
        item.update(status='completed' if code == 0 else 'failed', exit_code=code)
        save()
        if code:
            raise RuntimeError(f'{name} failed; stopping finite campaign')
    def assets(index):
        execute(f'assets-{index}', [sys.executable, '-u', 'validation/cluster_scale/prepare.py',
                                   '--model-index', str(index), '--data-dir', str(work / 'data')])
    def pilot(index, smoke=False, methods=None, dtype=None):
        name = f'{"smoke" if smoke else "full"}-{index}'
        command = [sys.executable, '-u', 'validation/cluster_scale/grouping_pilot.py',
                   '--model-index', str(index), '--data-dir', str(work / 'data'),
                   '--output', str(output / name)]
        if smoke:
            command.append('--smoke')
        if methods:
            command += ['--methods', *methods]
        if dtype:
            command += ['--dtype', dtype]
        execute(name, command)
        return json.loads((output / name / 'result.json').read_text())
    try:
        if args.mode == 'qwen-bf16':
            ledger['interpretation'] = 'Matched BF16 Qwen series after dense FP16 failure; no candidate promotion'
            ledger['model_indices'] = [4, 5, 6]
            save()
            assets(5)
            execute('precision-probe', [sys.executable, '-u', 'cluster/gcp/precision_probe.py',
                '--data-dir', str(work/'data'), '--output', str(output/'precision-probe.json')])
            for index in (4, 5, 6):
                if deadline-time.monotonic() < 1800:
                    raise TimeoutError('Less than 30 minutes before next BF16 model')
                if index != 5:
                    assets(index)
                record = pilot(index, methods=list(CONTROLS), dtype='bfloat16')
                acceptable = all(record['methods'][method]['relative_ppl_increase'][dataset] <= .10
                    for method in CONTROLS for dataset in ('wikitext_validation', 'c4_development'))
                if not acceptable:
                    ledger['scale_up_skipped'] = f'BF16 model {index} exceeds frozen quality limit'
                    break
            ledger.update(status='completed', finished_utc=datetime.now(timezone.utc).isoformat(),
                          seconds=time.monotonic()-started)
            save()
            return
        if args.mode in CONTROL_SCALE_MODELS:
            if not args.parent_work:
                raise ValueError('Explicit immutable parent campaign required')
            parent = Path(args.parent_work) / 'output'
            records = [json.loads((parent / f'full-{i}' / 'result.json').read_text()) for i in (0, 4)]
            controls_ready(records, source_hashes())
            import hashlib
            ledger['parent_evidence_sha256'] = {f'full-{i}': hashlib.sha256(
                (parent / f'full-{i}' / 'result.json').read_bytes()).hexdigest() for i in (0, 4)}
            ledger['candidate_promotion_unchanged'] = json.loads((parent / 'promotion.json').read_text())
            ledger['interpretation'] = 'Established-control size characterization; not promotion of failed candidates'
            ledger['model_indices'] = list(CONTROL_SCALE_MODELS[args.mode])
            save()
            for index in CONTROL_SCALE_MODELS[args.mode]:
                if deadline-time.monotonic() < 1800:
                    raise TimeoutError('Less than 30 minutes left before next model')
                assets(index)
                # Both architecture paths already passed a smoke and a full
                # run in the parent. Do not duplicate costly medium LS smokes.
                pilot(index, methods=list(CONTROLS))
            ledger['status'] = 'completed'
            ledger.update(finished_utc=datetime.now(timezone.utc).isoformat(), seconds=time.monotonic()-started)
            save()
            return
        records = []
        for index in (0, 4):
            assets(index)
            pilot(index, smoke=True)
            records.append(pilot(index))
        gate = promotion(records)
        atomic_json(output / 'promotion.json', gate)
        if gate['scale_up_allowed']:
            methods = [*CONTROLS, *gate['eligible']]
            for index in (1, 5):
                # Do not consume a fresh medium model if little time remains.
                if deadline-time.monotonic() < 2400:
                    ledger['deferred_scale_up'] = 'Gate passed, but under 40 minutes remain'
                    break
                assets(index)
                pilot(index, smoke=True, methods=methods)
                pilot(index, methods=methods)
        else:
            ledger['scale_up_skipped'] = 'No candidate passed the frozen small-model gate'
        ledger['status'] = 'completed'
    except BaseException as error:
        ledger.update(status='incomplete', error=repr(error), traceback=traceback.format_exc())
        traceback.print_exc()
    ledger.update(finished_utc=datetime.now(timezone.utc).isoformat(), seconds=time.monotonic()-started)
    save()
    if ledger['status'] != 'completed':
        sys.exit(1)


if __name__ == '__main__':
    main()
