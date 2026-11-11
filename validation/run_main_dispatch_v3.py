"""One-time automatic continuation under the reviewed deterministic policy."""
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import time
import traceback
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation.prepare_phase3 import digest


def main():
    launchpath = ROOT / 'validation/main_dispatch_v3_launch.json'
    launch = json.loads(launchpath.read_text())
    assert launch['status'] == 'frozen' and launch['one_time_only'] is True
    destination = ROOT / 'validation/results/main_dispatch_v3_execution.json'
    if destination.exists() or (ROOT / 'validation/main_confirmation_launch.json').exists():
        raise RuntimeError('Preserve prior main dispatch and confirmation')
    record = {'status': 'waiting_for_complete_development', 'started_utc': datetime.now(timezone.utc).isoformat(),
              'launch_sha256': digest(launchpath), 'quality_result_based_branching': False, 'steps': []}
    def save():
        destination.write_text(json.dumps(record, indent=2) + '\n')
    save()
    try:
        while True:
            ready = []
            for name, expected in launch['prerequisites'].items():
                path = ROOT / name
                if not path.exists():
                    ready.append(False)
                    continue
                try:
                    status = json.loads(path.read_text())['status']
                except json.JSONDecodeError:
                    ready.append(False)
                    continue
                if status in ['failed', 'incomplete']:
                    raise RuntimeError('Review retained prerequisite failure: ' + name)
                ready.append(status == expected)
            if all(ready):
                break
            time.sleep(20)
        for name, sha in launch['source_sha256'].items():
            assert digest(ROOT / name) == sha, name
        for name in launch['prerequisites']:
            record.setdefault('prerequisite_sha256', {})[name] = digest(ROOT / name)
        directory = ROOT / 'validation/logs/main_dispatch_v3'
        directory.mkdir()
        record['status'] = 'running'
        save()
        for tag, script, args in launch['steps']:
            logpath = directory / (tag + '.log')
            step = {'id': tag, 'script': script, 'args': args, 'status': 'running',
                    'started_utc': datetime.now(timezone.utc).isoformat(), 'log_path': str(logpath.relative_to(ROOT))}
            record['steps'].append(step)
            save()
            print('MAIN DISPATCH START', tag, flush=True)
            with logpath.open('x', encoding='utf8') as stream:
                completed = subprocess.run([sys.executable, '-X', 'utf8', '-u', script, *args],
                    cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, check=False)
            step.update(status='completed' if completed.returncode == 0 else 'failed', returncode=completed.returncode,
                        finished_utc=datetime.now(timezone.utc).isoformat(), log_sha256=digest(logpath))
            save()
            if completed.returncode:
                raise RuntimeError('Review retained dispatch failure: ' + tag)
            print('MAIN DISPATCH COMPLETE', tag, flush=True)
        record['status'] = 'completed'
    except BaseException as exc:
        record.update(status='failed', error=repr(exc), traceback=traceback.format_exc())
        raise
    finally:
        record['finished_utc'] = datetime.now(timezone.utc).isoformat()
        save()


if __name__ == '__main__':
    main()
