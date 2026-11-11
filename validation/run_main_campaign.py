"""Execute one sealed complete family, serially, without result-based branching."""
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import traceback
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation.prepare_phase3 import digest


def campaign_steps(main):
    """The queue depends on declared designs, never on measured quality."""
    steps = []
    for model in main['models']:
        for seed in main['seeds']:
            tag = model.replace('-', '_') + '_seed' + str(seed)
            common = ['--model', model, '--seed', str(seed)]
            steps.append((tag + '_moments', 'validation/prepare_main_moments.py', common))
            steps.append((tag + '_scores', 'validation/build_main_initializers.py', common + ['--stage', 'scores']))
            for plan in main['endpoint_plans']:
                if plan['model_folder'] == model and plan['seed'] == seed:
                    steps.append((plan['name'] + '_initializer', 'validation/build_main_initializers.py',
                                  common + ['--stage', 'initializer', '--name', plan['name']]))
    steps.append(('seal_evaluation', 'validation/prepare_main_evaluation.py', []))
    launch = ['--launch', 'validation/main_endpoint_evaluation_launch.json']
    # Validate executable deployment/cost before any reserved quality scores.
    for plan in main['endpoint_plans']:
        steps.append((plan['name'] + '_cost', 'validation/evaluate_main_endpoint_cost.py', launch + ['--name', plan['name']]))
    for plan in main['endpoint_plans']:
        steps.append((plan['name'] + '_ppl', 'validation/evaluate_main_endpoint_ppl.py', launch + ['--name', plan['name']]))
    for plan in main['endpoint_plans']:
        steps.append((plan['name'] + '_tasks', 'validation/evaluate_confirmed_endpoint_tasks.py', launch + ['--name', plan['name']]))
    steps.append(('analyze', 'validation/analyze_main_confirmation.py', []))
    assert len({name for name, _, _ in steps}) == len(steps)
    return steps


def main():
    launchpath = ROOT / 'validation/main_confirmation_launch.json'
    if not launchpath.exists():
        raise RuntimeError('A reviewed complete recipe must be frozen first')
    launch = json.loads(launchpath.read_text())
    assert launch['status'] == 'frozen' and launch['numerical_recipe_locked'] is True
    assert launch['seeds'] == [5, 6, 7]
    for name, sha in {**launch['source_sha256'], **launch['asset_sha256']}.items():
        assert digest(ROOT / name) == sha, name
    assert any((ROOT / name).resolve() == Path(__file__).resolve() and sha == digest(Path(__file__))
               for name, sha in launch['source_sha256'].items())
    steps = campaign_steps(launch)
    destination = ROOT / 'validation/results/main_campaign_execution.json'
    directory = ROOT / 'validation/logs/main_campaign'
    if destination.exists() or directory.exists():
        raise RuntimeError('Preserve prior campaign execution; review interruption before continuation')
    directory.mkdir()
    record = {'status': 'running', 'started_utc': datetime.now(timezone.utc).isoformat(),
              'launch_sha256': digest(launchpath), 'serial_gpu_execution': True,
              'result_based_recipe_branching': False,
              'steps': [{'id': tag, 'script': script, 'args': args, 'status': 'pending'} for tag, script, args in steps]}
    def save():
        destination.write_text(json.dumps(record, indent=2) + '\n')
    save()
    try:
        for step in record['steps']:
            path = directory / (step['id'] + '.log')
            step.update(status='running', started_utc=datetime.now(timezone.utc).isoformat(), log_path=str(path.relative_to(ROOT)))
            save()
            print('MAIN CAMPAIGN START', step['id'], flush=True)
            with path.open('w', encoding='utf8') as stream:
                completed = subprocess.run([sys.executable, '-X', 'utf8', '-u', step['script'], *step['args']],
                    cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, check=False)
            step.update(status='completed' if completed.returncode == 0 else 'failed', returncode=completed.returncode,
                        finished_utc=datetime.now(timezone.utc).isoformat(), log_sha256=digest(path))
            save()
            if completed.returncode != 0:
                raise RuntimeError('Review the retained stage failure: ' + step['id'])
            print('MAIN CAMPAIGN COMPLETE', step['id'], flush=True)
        record['status'] = 'completed'
    except BaseException as exc:
        record.update(status='failed', error=repr(exc), traceback=traceback.format_exc())
        raise
    finally:
        record['finished_utc'] = datetime.now(timezone.utc).isoformat()
        save()


if __name__ == '__main__':
    main()
