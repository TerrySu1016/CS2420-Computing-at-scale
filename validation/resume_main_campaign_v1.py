"""Continue the unchanged frozen campaign after the reviewed native failure."""
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import traceback

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation.prepare_phase3 import digest
from validation.run_main_campaign import campaign_steps


def continuation_steps(main, previous):
    expected = campaign_steps(main)
    rows = previous['steps']
    assert len(rows) == len(expected)
    assert [(r['id'], r['script'], r['args']) for r in rows] == expected
    failed = [i for i, r in enumerate(rows) if r['status'] == 'failed']
    assert failed == [18]
    assert all(r['status'] == 'completed' for r in rows[:18])
    assert all(r['status'] == 'pending' for r in rows[19:])
    assert rows[18]['id'] == 'opt350m_heads_ffn_r08750_seed5_initializer'
    assert rows[18]['returncode'] == 3221226505
    return deepcopy(rows[:18]), [
        {'id': tag, 'script': script, 'args': args, 'status': 'pending'}
        for tag, script, args in expected[18:]
    ]


def main():
    launchpath = ROOT / 'validation/main_continuation_v1_launch.json'
    launch = json.loads(launchpath.read_text())
    assert launch['status'] == 'frozen' and launch['one_time_only'] is True
    for name, sha in launch['pinned_files'].items():
        assert digest(ROOT / name) == sha, name
    mainpath = ROOT / 'validation/main_confirmation_launch.json'
    original = json.loads(mainpath.read_text())
    for name, sha in {**original['source_sha256'], **original['asset_sha256']}.items():
        assert digest(ROOT / name) == sha, name
    previous = json.loads((ROOT / launch['previous_campaign']).read_text())
    assert previous['status'] == 'failed'
    inherited, pending = continuation_steps(original, previous)
    for step in inherited:
        assert digest(ROOT / step['log_path']) == step['log_sha256']
        step['inherited_completed_step'] = True
    assert not (ROOT / launch['retry_receipt_path']).exists()
    assert not (ROOT / launch['failed_endpoint_path']).exists()
    assert not (ROOT / 'validation/main_endpoint_evaluation_launch.json').exists()
    for tag, script, args in launch['report_steps']:
        pending.append({'id': tag, 'script': script, 'args': args, 'status': 'pending'})
    destination = ROOT / 'validation/results/main_campaign_continuation_v1_execution.json'
    directory = ROOT / 'validation/logs/main_campaign_continuation_v1'
    if destination.exists() or directory.exists():
        raise RuntimeError('Preserve prior continuation attempt')
    directory.mkdir()
    record = {
        'status': 'running', 'started_utc': datetime.now(timezone.utc).isoformat(),
        'launch_sha256': digest(launchpath), 'main_launch_sha256': digest(mainpath),
        'previous_campaign_sha256': digest(ROOT / launch['previous_campaign']),
        'serial_gpu_execution': True, 'result_based_recipe_branching': False,
        'numerical_sources_changed': False, 'inherited_steps': len(inherited),
        'steps': inherited + pending,
    }

    def save():
        destination.write_text(json.dumps(record, indent=2) + '\n', encoding='utf8')

    save()
    try:
        for step in record['steps'][len(inherited):]:
            path = directory / (step['id'] + '.log')
            step.update(status='running', started_utc=datetime.now(timezone.utc).isoformat(),
                        log_path=str(path.relative_to(ROOT)))
            save()
            print('MAIN CONTINUATION START', step['id'], flush=True)
            with path.open('x', encoding='utf8') as stream:
                completed = subprocess.run([
                    sys.executable, '-X', 'utf8', '-X', 'faulthandler', '-u',
                    step['script'], *step['args'],
                ], cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, check=False)
            step.update(status='completed' if completed.returncode == 0 else 'failed',
                        returncode=completed.returncode,
                        finished_utc=datetime.now(timezone.utc).isoformat(),
                        log_sha256=digest(path))
            save()
            if completed.returncode:
                raise RuntimeError('Review retained continuation failure: ' + step['id'])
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
