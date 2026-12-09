import json
from pathlib import Path
import pytest
from validation.prepare_main_evaluation import prepare
from validation.main_endpoint_runtime import verified_launch
from validation.prepare_phase3 import digest

REPO = Path(__file__).resolve().parents[1]


def fixture_family(root):
    (root / 'validation/results/main_initializers').mkdir(parents=True)
    folder = root / '.cache/proposalc/opt-125m'
    folder.mkdir(parents=True)
    weights = folder / 'pytorch_model.bin'
    weights.write_bytes(b'fake dense artifact; this test never loads a model')
    sources = [REPO / ('validation/' + name + '.py') for name in
        ['prepare_main_evaluation', 'main_endpoint_runtime', 'evaluate_main_endpoint_ppl',
         'evaluate_main_endpoint_tasks', 'evaluate_confirmed_endpoint_tasks']]
    plans = [{'name': 'dense', 'model_folder': 'opt-125m', 'method': 'dense', 'seed': None,
              'recovery': {'updates': 0}}]
    plans += [{'name': f'cc_seed{s}', 'model_folder': 'opt-125m', 'method': 'cc_batch_obs', 'seed': s,
               'recovery': {'updates': 0}, 'initializer': {'kind': 'cc_batch_obs', 'budget_ratio': .82}}
              for s in [5, 6, 7]]
    main = {'status': 'frozen', 'numerical_recipe_locked': True, 'seeds': [5, 6, 7],
            'models': ['opt-125m'], 'endpoint_plans': plans,
            'source_sha256': {str(p): digest(p) for p in sources},
            'asset_sha256': {str(weights.relative_to(root)): digest(weights)},
            'task_primary_metrics': {'piqa': 'acc,none', 'hellaswag': 'acc_norm,none', 'arc_easy': 'acc_norm,none'},
            'task_num_fewshot': 0, 'task_manifest_sha256': 'not-opened-by-this-preparation-stage'}
    mainpath = root / 'validation/main_confirmation_launch.json'
    mainpath.write_text(json.dumps(main))
    for plan in plans[1:]:
        endpoint = folder / (plan['name'] + '.pt')
        endpoint.write_bytes(('fake endpoint ' + plan['name']).encode())
        record = {'status': 'completed', 'design': plan, 'parent_main_launch_sha256': digest(mainpath),
                  'recipe_complete': True, 'recovery_updates': 0,
                  'endpoint_path': str(endpoint.relative_to(root)), 'endpoint_sha256': digest(endpoint),
                  'construction': {'endpoint_format': 'packed_linears'}}
        (root / f"validation/results/main_initializers/{plan['name']}.json").write_text(json.dumps(record))
    return mainpath


def test_generated_complete_family_is_accepted_by_real_evaluation_guard(tmp_path):
    fixture_family(tmp_path)
    launch = prepare(tmp_path)
    assert len(launch['plans']) == 4
    assert launch['plans'][0]['endpoint_path'] is None
    _, verified = verified_launch(tmp_path, tmp_path / 'validation/main_endpoint_evaluation_launch.json',
                                  REPO / 'validation/evaluate_main_endpoint_ppl.py')
    assert verified == launch


@pytest.mark.parametrize('failure', ['missing_seed', 'unfinished_recipe', 'changed_endpoint'])
def test_partial_or_mutated_family_never_creates_launch(tmp_path, failure):
    fixture_family(tmp_path)
    receipt = tmp_path / 'validation/results/main_initializers/cc_seed7.json'
    record = json.loads(receipt.read_text())
    if failure == 'missing_seed':
        receipt.unlink()
    elif failure == 'unfinished_recipe':
        record['recipe_complete'] = False
        receipt.write_text(json.dumps(record))
    else:
        (tmp_path / record['endpoint_path']).write_bytes(b'changed')
    with pytest.raises((AssertionError, FileNotFoundError)):
        prepare(tmp_path)
    assert not (tmp_path / 'validation/main_endpoint_evaluation_launch.json').exists()


def test_seed_metadata_cannot_hide_an_omitted_declared_replica(tmp_path):
    mainpath = fixture_family(tmp_path)
    main = json.loads(mainpath.read_text())
    main['endpoint_plans'] = [p for p in main['endpoint_plans'] if p['seed'] != 7]
    mainpath.write_text(json.dumps(main))
    for receipt in (tmp_path / 'validation/results/main_initializers').glob('*.json'):
        record = json.loads(receipt.read_text())
        record['parent_main_launch_sha256'] = digest(mainpath)
        receipt.write_text(json.dumps(record))
    with pytest.raises(AssertionError, match='all three replicas'):
        prepare(tmp_path)
    assert not (tmp_path / 'validation/main_endpoint_evaluation_launch.json').exists()
