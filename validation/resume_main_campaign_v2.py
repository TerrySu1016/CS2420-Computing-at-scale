"""Adopt the ongoing producer; route unchanged task code to its pinned venv."""
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import time
import traceback
import psutil

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation.prepare_phase3 import digest
from validation.run_main_campaign import campaign_steps


def alive(item):
    try:
        process = psutil.Process(item['pid'])
        return process.is_running() and abs(process.create_time() - item['create_time']) < .01
    except psutil.NoSuchProcess:
        return False


def main():
    launchpath = ROOT / 'validation/main_continuation_v2_launch.json'
    launch = json.loads(launchpath.read_text())
    assert launch['status'] == 'frozen' and launch['one_time_only'] is True
    for name, sha in launch['pinned_files'].items():
        assert digest(ROOT / name) == sha, name
    mainpath = ROOT / 'validation/main_confirmation_launch.json'
    original = json.loads(mainpath.read_text())
    for name, sha in {**original['source_sha256'], **original['asset_sha256']}.items():
        assert digest(ROOT / name) == sha, name
    previous = json.loads((ROOT / launch['previous_execution']).read_text())
    expected = campaign_steps(original) + [tuple(s) for s in launch['report_steps']]
    rows = previous['steps']
    assert len(rows) == len(expected) == 95
    assert [(r['id'], r['script'], r['args']) for r in rows] == expected
    assert all(r['status'] == 'completed' for r in rows[:20])
    assert rows[20]['id'] == 'opt_350m_seed6_moments' and rows[20]['status'] == 'running'
    assert all(r['status'] == 'pending' for r in rows[21:])
    for step in rows[:20]:
        assert digest(ROOT / step['log_path']) == step['log_sha256']
    assert not (ROOT / 'validation/main_endpoint_evaluation_launch.json').exists()
    destination = ROOT / 'validation/results/main_campaign_continuation_v2_execution.json'
    directory = ROOT / 'validation/logs/main_campaign_continuation_v2'
    if destination.exists() or directory.exists():
        raise RuntimeError('Preserve prior continuation')
    directory.mkdir()
    record = {'status': 'waiting_for_existing_producer',
              'started_utc': datetime.now(timezone.utc).isoformat(),
              'launch_sha256': digest(launchpath), 'main_launch_sha256': digest(mainpath),
              'previous_execution_sha256': digest(ROOT / launch['previous_execution']),
              'serial_gpu_execution': True, 'result_based_recipe_branching': False,
              'numerical_sources_changed': False, 'steps': deepcopy(rows)}

    def save():
        destination.write_text(json.dumps(record, indent=2) + '\n', encoding='utf8')

    save()
    try:
        while any(alive(p) for p in launch['adopted_processes']):
            time.sleep(5)
        receiptpath = ROOT / launch['adopted_receipt_path']
        receipt = json.loads(receiptpath.read_text())
        assert receipt['status'] == 'completed' and receipt['model'] == 'opt-350m' and receipt['seed'] == 6
        assert receipt['launch_sha256'] == digest(mainpath)
        assert receipt['calibration_manifest_sha256'] == original['calibration_manifest_sha256']
        assert receipt['evaluation_documents_read'] is False
        assert [r['block'] for r in receipt['layers']] == list(range(24))
        for layer in receipt['layers']:
            assert digest(ROOT / layer['moment_path']) == layer['moment_sha256']
        for item in launch['suspended_controllers']:
            if alive(item):
                psutil.Process(item['pid']).kill()
        adopted = record['steps'][20]
        adopted.update(status='completed', returncode=None,
            finished_utc=receipt['finished_utc'], log_sha256=digest(ROOT / adopted['log_path']),
            completion_evidence_path=launch['adopted_receipt_path'], completion_evidence_sha256=digest(receiptpath),
            adopted_existing_child=True, exit_code_observed=False)
        record['status'] = 'running'
        record['controllers_retired_after_producer_exit'] = True
        save()
        print('MAIN CONTINUATION ADOPTED', adopted['id'], flush=True)
        for step in record['steps'][21:]:
            task = step['script'] == 'validation/evaluate_confirmed_endpoint_tasks.py'
            interpreter = ROOT / launch['task_interpreter' if task else 'main_interpreter']
            path = directory / (step['id'] + '.log')
            step.update(status='running', started_utc=datetime.now(timezone.utc).isoformat(),
                        interpreter=str(interpreter.relative_to(ROOT)), log_path=str(path.relative_to(ROOT)))
            save()
            print('MAIN CONTINUATION START', step['id'], flush=True)
            with path.open('x', encoding='utf8') as stream:
                completed = subprocess.run([str(interpreter), '-X', 'utf8', '-X', 'faulthandler',
                    '-u', step['script'], *step['args']], cwd=ROOT,
                    stdout=stream, stderr=subprocess.STDOUT, check=False)
            step.update(status='completed' if completed.returncode == 0 else 'failed',
                        returncode=completed.returncode, finished_utc=datetime.now(timezone.utc).isoformat(),
                        log_sha256=digest(path))
            save()
            if completed.returncode:
                raise RuntimeError('Review preserved continuation failure: ' + step['id'])
            print('MAIN CONTINUATION COMPLETE', step['id'], flush=True)
        record['status'] = 'completed'
    except BaseException as exc:
        record.update(status='failed', error=repr(exc), traceback=traceback.format_exc())
        raise
    finally:
        record['finished_utc'] = datetime.now(timezone.utc).isoformat()
        save()


if __name__ == '__main__':
    main()
