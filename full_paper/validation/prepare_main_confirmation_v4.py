"""Freeze only after symmetric lower-budget and service audits are complete.

This explicit extension preserves the original freezer and all of its guards.
It adds prespecified quality-margin controls before confirmation, retaining all primary comparators and unchanged numerical constructors.
"""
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
from validation.select_main_confirmation_v2 import make_selection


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
    frontier = read('validation/results/refined_development_frontier.json')
    assert frontier['status'] == 'audited' and frontier['confirmation_opened'] is False
    assert selection['development_frontier_sha256'] == digest(root / 'validation/results/refined_development_frontier.json')
    assert all(frontier['lower_structural_boundary_bracketed'].values()), 'Complete the lower development boundary first'
    assert all(frontier['lower_batch_boundary_bracketed'].values()), 'Complete the lower packed boundary first'
    for category in ['source_sha256', 'source_records_sha256']:
        for name, sha in frontier[category].items():
            assert digest(root / name) == sha, name
    assert len(frontier['additional_opt125_head_midpoints']) == 4
    assert all(len(f['rows']) == 3 for f in frontier['additional_opt125_head_midpoints'].values())
    service = read('validation/results/refined_service_sensitivities.json')
    assert service['status'] == 'completed' and service['confirmation_opened'] is False
    assert service['new_quality_evaluations'] == 0 and service['oracle_is_empirical'] is False
    assert len(service['service_records']) == 24 and len(service['oracle_records']) == 96
    assert selection['development_service_sha256'] == digest(root / 'validation/results/refined_service_sensitivities.json')
    for category in ['source_sha256', 'source_records_sha256']:
        for name, sha in service[category].items():
            assert digest(root / name) == sha, name
    for name in ['validation/FINAL_CONFIRMATION_DECISION_PROTOCOL.md',
                 'validation/PERFECT_SERVICE_ORACLE_PROTOCOL.md',
                 'validation/BATCH_LOWER_BOUNDARY_EXTENSION.md',
                 'validation/OPT125_HEAD_MIDPOINT_PROTOCOL.md',
                 'validation/PHYSICAL_AREA_DEFINITION.md']:
        assets[name] = digest(root / name)
    assert selection['task_noninferiority_margin'] == -0.02
    assert selection['cost_ratio_strict_upper_threshold'] == 1.0
    assert selection['primary_selection_workload'] == frontier['primary_selection_workload']
    assert selection['claim_scope'] == 'cross_scale_feasibility_boundary_not_whole_chip_acceleration'
    assert selection['selection_generator_sha256'] == digest(root / 'validation/select_main_confirmation_v2.py')
    assert {r['cost_pair_id'] for r in selection['claim_decisions']} == {r['id'] for r in selection['primary_cost_pairs']}
    contrast_ids = {r['id'] for r in selection['primary_contrasts']}
    for row in selection['claim_decisions']:
        assert all(key in contrast_ids for key in row['ppl_eligibility_contrast_ids'] + row['task_noninferiority_contrast_ids'] + [row['ppl_superiority_contrast_id']])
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
    assert contract['area_definition'] == 'post_repair_standard_cell_instance_area_excludes_whitespace_and_memories'
    assert contract['physical_die_side_um'] == 796
    catalog = read(contract['catalog_path'])
    assert digest(root / contract['catalog_path']) == contract['catalog_sha256']
    verify_catalog(root, catalog)
    expected_selection = make_selection(frontier, catalog)
    expected_selection['hardware_cost_contract']['catalog_sha256'] = contract['catalog_sha256']
    for key, value in expected_selection.items():
        assert selection[key] == value, 'Selection differs from the declared development policy: ' + key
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
        'prepare_main_confirmation_v4', 'select_main_confirmation_v2', 'prepare_main_moments', 'build_main_initializers',
        'prepare_main_evaluation', 'evaluate_main_endpoint_ppl', 'evaluate_confirmed_endpoint_tasks',
        'evaluate_main_endpoint_tasks', 'evaluate_main_endpoint_cost', 'analyze_main_confirmation',
        'run_main_campaign']]
    archive = '.cache/proposalc/lm-eval-v0.4.4.zip'
    assets[archive] = digest(root / archive)
    extension = 'validation/MAIN_QUALITY_MARGIN_CONTROL_EXTENSION.md'
    assets[extension] = digest(root / extension)
    assert selection['selection_protocol_extension'] == extension
    assert selection['prespecified_quality_margin_controls'] == {'opt-125m': .85, 'opt-350m': .90}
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
