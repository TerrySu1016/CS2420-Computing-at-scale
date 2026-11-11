"""Freeze a reviewed development selection before independent construction."""
import argparse
import ast
from datetime import datetime, timezone
import importlib.util
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation.prepare_phase3 import digest
from validation.hardware_catalog_runtime import verify_catalog


def local_sources(root, entries):
    """Pin the static local import closure, including package initializers."""
    pending, found = [root / name for name in entries], set()
    def module_paths(name):
        base = root.joinpath(*name.split('.'))
        return [p for p in [base.with_suffix('.py'), base / '__init__.py'] if p.is_file()]
    while pending:
        path = pending.pop()
        if path in found:
            continue
        assert path.is_file(), path
        found.add(path)
        relative = path.relative_to(root).with_suffix('')
        module = '.'.join(relative.parts)
        if path.name == '__init__.py':
            module = module.removesuffix('.__init__')
            package = module
        else:
            package = module.rpartition('.')[0]
        names = []
        for node in ast.walk(ast.parse(path.read_text(encoding='utf-8-sig'))):
            if isinstance(node, ast.Import):
                names += [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                base = importlib.util.resolve_name('.' * node.level + (node.module or ''), package) if node.level else node.module
                if base:
                    names += [base] + [base + '.' + alias.name for alias in node.names if alias.name != '*']
        for name in names:
            if name.split('.')[0] not in ['validation', 'hardware', 'ccpack']:
                continue
            pending.extend(module_paths(name))
            parts = name.split('.')
            for length in range(1, len(parts)):
                package_init = root.joinpath(*parts[:length], '__init__.py')
                if package_init.is_file():
                    pending.append(package_init)
    return {str(p.relative_to(root)): digest(p) for p in sorted(found)}


def prepare(selectionpath, root=ROOT):
    destination = root / 'validation/main_confirmation_launch.json'
    if destination.exists():
        raise RuntimeError('The main recipe is already frozen; preserve it')
    selection = json.loads(selectionpath.read_text())
    assert selection['status'] == 'selected_on_development'
    assert selection['models'] == ['opt-125m', 'opt-350m'] and selection['seeds'] == [5, 6, 7]
    assert selection['quality_dense_ratio_limit'] == 1.10
    assert selection['ppl_evaluation_order'] == ['c4_confirmation', 'wikitext2_test', 'c4_official_validation']
    assert selection['task_primary_metrics'] == {'piqa': 'acc,none', 'hellaswag': 'acc_norm,none', 'arc_easy': 'acc_norm,none'}
    assert selection['task_num_fewshot'] == 0 and selection['selection_rationale']
    assets = {str(selectionpath.relative_to(root)): digest(selectionpath)}
    def read(name):
        path = root / name
        assets[name] = digest(path)
        return json.loads(path.read_text())
    frontier = read('validation/results/development_boundary_frontier.json')
    assert frontier['status'] == 'audited' and frontier['confirmation_opened'] is False
    assert selection['development_frontier_sha256'] == digest(root / 'validation/results/development_boundary_frontier.json')
    assert all(frontier['lower_structural_boundary_bracketed'].values()), 'Complete the lower development boundary first'
    for category in ['source_sha256', 'source_records_sha256']:
        for name, sha in frontier[category].items():
            assert digest(root / name) == sha, name
    context = read('validation/results/context_strong_controls_summary.json')
    assert context['status'] == 'audited' and context['confirmation_opened'] is False
    mapping = read('validation/results/main_mapping_development_audit.json')
    assert mapping['status'] == 'passed' and mapping['confirmation_opened'] is False
    for model in selection['models']:
        replay = read(f'validation/results/main_replay_{model}.json')
        assert replay['status'] == 'passed' and replay['independent_calibration_opened'] is False
        assert replay['seed'] == 0 and replay['new_quality_evaluations'] == 0
        for name, sha in replay['inputs_sha256'].items():
            assert digest(root / name) == sha, name
        folder = root / '.cache/proposalc' / model
        for path in folder.iterdir():
            if path.is_file():
                assets[str(path.relative_to(root))] = digest(path)
        assert not (root / '.cache/proposalc/main_confirmation' / model).exists(), 'Independent calibration already opened'
    replay_launch = read('validation/main_replay_launch.json')
    for name, sha in replay_launch['source_sha256'].items():
        assert digest(root / name) == sha, name
    plans = selection['endpoint_plans']
    assert len({p['name'] for p in plans}) == len(plans)
    families = {}
    for model in selection['models']:
        dense = [p for p in plans if p['model_folder'] == model and p['method'] == 'dense']
        assert len(dense) == 1 and dense[0]['seed'] is None
    for plan in plans:
        assert plan['model_folder'] in selection['models'] and plan['recovery']['updates'] == 0
        if plan['method'] == 'dense':
            continue
        assert plan['seed'] in selection['seeds']
        assert plan['initializer']['kind'] == plan['method']
        assert plan['method'] in ['cc_score_ls', 'cc_batch_obs', 'ffn_quadratic', 'ffn_grid', 'heads_ffn']
        key = (plan['model_folder'], json.dumps(plan['initializer'], sort_keys=True))
        families.setdefault(key, []).append(plan['seed'])
    assert families and all(sorted(seeds) == [5, 6, 7] for seeds in families.values())
    by_name = {p['name']: p for p in plans}
    assert selection['primary_contrasts'] and selection['primary_cost_pairs']
    assert len({c['id'] for c in selection['primary_contrasts']}) == len(selection['primary_contrasts'])
    for contrast in selection['primary_contrasts'] + selection['primary_cost_pairs']:
        for field in ['candidate_names', 'reference_names']:
            names = contrast[field]
            assert len(names) == 3 and all(n in by_name for n in names)
            chosen = [by_name[n] for n in names]
            if all(p['method'] == 'dense' for p in chosen):
                assert len(set(names)) == 1
            else:
                assert [p['seed'] for p in chosen] == [5, 6, 7]
        assert len({by_name[n]['model_folder'] for field in ['candidate_names', 'reference_names'] for n in contrast[field]}) == 1
    contract = selection['hardware_cost_contract']
    catalog = read(contract['catalog_path'])
    assert digest(root / contract['catalog_path']) == contract['catalog_sha256']
    verify_catalog(root, catalog)
    for name, sha in {**catalog['source_sha256'], **catalog['source_records_sha256']}.items():
        assert digest(root / name) == sha, name
        assets[name] = sha
    for label, filename in [('calibration', 'main_calibration_data.json'),
                            ('standard_evaluation', 'standard_benchmark_data.json'),
                            ('reserved_evaluation', 'diverse_recovery_data.json'),
                            ('task', 'lmeval_task_manifest.json')]:
        name = 'validation/' + filename
        metadata = read(name)
        selection[label + '_manifest_sha256'] = digest(root / name)
        if label == 'task':
            assert metadata['lm_eval_version'] == '0.4.4'
            continue
        groups = metadata['groups']
        if label == 'reserved_evaluation':
            groups = {'confirmation': groups['confirmation']}
        for group in groups.values():
            path = root / group['token_path']
            assert digest(path) == group['file_sha256']
            assets[group['token_path']] = group['file_sha256']
    entries = ['validation/' + name + '.py' for name in [
        'prepare_main_confirmation', 'prepare_main_moments', 'build_main_initializers',
        'prepare_main_evaluation', 'evaluate_main_endpoint_ppl', 'evaluate_confirmed_endpoint_tasks',
        'evaluate_main_endpoint_tasks', 'evaluate_main_endpoint_cost', 'analyze_main_confirmation',
        'run_main_campaign']]
    archive = '.cache/proposalc/lm-eval-v0.4.4.zip'
    assets[archive] = digest(root / archive)
    sources = local_sources(root, entries)
    selection.update(status='frozen', numerical_recipe_locked=True,
        created_utc=datetime.now(timezone.utc).isoformat(), source_sha256=sources, asset_sha256=assets,
        independent_calibration_opened_before_freeze=False,
        selection_source_sha256=digest(selectionpath))
    destination.write_text(json.dumps(selection, indent=2) + '\n')
    print('MAIN RECIPE FROZEN', len(plans), digest(destination), flush=True)
    return selection


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--selection', required=True)
    args = parser.parse_args()
    prepare(ROOT / args.selection)
