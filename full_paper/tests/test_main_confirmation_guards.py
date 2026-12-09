import json
from pathlib import Path
import pytest
from validation import main_endpoint_runtime as runtime
from validation.prepare_phase3 import digest


def fixture_launch(tmp_path, *, method='dense'):
    (tmp_path / 'validation').mkdir()
    evaluator = tmp_path / 'evaluator.py'
    evaluator.write_text('# inert test evaluator\n')
    design = {'name': 'dense125', 'model_folder': 'opt-125m', 'method': method,
              'seed': None if method == 'dense' else 5, 'recovery': {'updates': 0}}
    main = {'status': 'frozen', 'numerical_recipe_locked': True, 'seeds': [5, 6, 7],
            'models': ['opt-125m'], 'source_sha256': {}, 'asset_sha256': {},
            'endpoint_plans': [design]}
    mainpath = tmp_path / 'validation/main_confirmation_launch.json'
    mainpath.write_text(json.dumps(main))
    launch = {'status': 'frozen', 'study_stage': 'independent_confirmation',
              'parent_main_launch_sha256': digest(mainpath),
              'source_sha256': {str(Path(runtime.__file__).resolve()): digest(Path(runtime.__file__)),
                                'evaluator.py': digest(evaluator)},
              'asset_sha256': {}, 'plans': [{'name': 'dense125', 'design': design.copy(),
                                            'model_folder': 'opt-125m'}]}
    path = tmp_path / 'eval.json'
    path.write_text(json.dumps(launch))
    return path, evaluator, mainpath, main, launch


def test_accept_complete_sealed_dense_identity_without_opening_tensors(tmp_path, monkeypatch):
    path, evaluator, *_ = fixture_launch(tmp_path)
    monkeypatch.setattr(runtime.torch, 'load', lambda *a, **k: pytest.fail('Guard must not read tensors'))
    main, launch = runtime.verified_launch(tmp_path, path, evaluator)
    assert main['seeds'] == [5, 6, 7] and launch['plans'][0]['name'] == 'dense125'


def test_reject_unsealed_recipe(tmp_path):
    path, evaluator, mainpath, main, _ = fixture_launch(tmp_path)
    main['numerical_recipe_locked'] = False
    mainpath.write_text(json.dumps(main))
    with pytest.raises(RuntimeError, match='not frozen'):
        runtime.verified_launch(tmp_path, path, evaluator)


def test_reject_endpoint_selection_after_recipe_freeze(tmp_path):
    path, evaluator, _, _, launch = fixture_launch(tmp_path)
    launch['plans'][0]['design']['method'] = 'posthoc_different_recipe'
    path.write_text(json.dumps(launch))
    with pytest.raises(AssertionError):
        runtime.verified_launch(tmp_path, path, evaluator)


def test_reject_incomplete_endpoint_family(tmp_path):
    path, evaluator, _, _, launch = fixture_launch(tmp_path)
    launch['plans'] = []
    path.write_text(json.dumps(launch))
    with pytest.raises(AssertionError):
        runtime.verified_launch(tmp_path, path, evaluator)


def test_reject_failed_construction_before_reading_endpoint(tmp_path, monkeypatch):
    path, evaluator, _, _, launch = fixture_launch(tmp_path, method='cc')
    receipt = tmp_path / 'receipt.json'
    receipt.write_text(json.dumps({'status': 'failed'}))
    launch['plans'][0].update(construction_receipt_path='receipt.json',
                              construction_receipt_sha256=digest(receipt))
    path.write_text(json.dumps(launch))
    monkeypatch.setattr(runtime.torch, 'load', lambda *a, **k: pytest.fail('Must reject before reading endpoint'))
    with pytest.raises(AssertionError):
        runtime.verified_launch(tmp_path, path, evaluator)


def test_reject_initializer_masquerading_as_completed_recovery(tmp_path):
    path, evaluator, mainpath, _, launch = fixture_launch(tmp_path, method='cc')
    receipt = tmp_path / 'receipt.json'
    receipt.write_text(json.dumps({'status': 'completed', 'parent_main_launch_sha256': digest(mainpath),
                                   'design': launch['plans'][0]['design'], 'recipe_complete': False,
                                   'recovery_updates': 0}))
    launch['plans'][0].update(construction_receipt_path='receipt.json', construction_receipt_sha256=digest(receipt))
    path.write_text(json.dumps(launch))
    with pytest.raises(AssertionError):
        runtime.verified_launch(tmp_path, path, evaluator)
