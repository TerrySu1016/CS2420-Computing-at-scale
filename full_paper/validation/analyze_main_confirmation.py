"""Join the frozen independent family, without choosing replacement recipes."""
import json
from datetime import datetime, timezone
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation.main_endpoint_runtime import verified_launch
from validation.main_confirmation_analysis import document_series, analyze_declared_contrasts
from validation.main_result_decisions import declared_decisions
from validation.confirmed_task_items import task_items
from validation.prepare_phase3 import digest


def main():
    launchpath = ROOT / 'validation/main_endpoint_evaluation_launch.json'
    mainlaunch, launch = verified_launch(ROOT, launchpath, Path(__file__))
    output = ROOT / 'validation/results/main_confirmation_analysis.json'
    if output.exists():
        raise RuntimeError('Preserve the original confirmation analysis, including failures')
    source_records, available, failures = {}, {}, {}
    plans = {p['name']: p for p in launch['plans']}
    task_counts = {'piqa': 1838, 'hellaswag': 10042, 'arc_easy': 2376}
    task_cache, ppl_records, cost_records = {}, {}, {}
    for name, plan in plans.items():
        available[name] = {}
        for domain in ['ppl', 'tasks', 'cost']:
            path = ROOT / f'validation/results/main_endpoint_{domain}/{name}.json'
            try:
                source_records[str(path.relative_to(ROOT))] = digest(path)
                record = json.loads(path.read_text(encoding='utf8'))
                assert record['status'] == 'completed'
                if domain == 'tasks':
                    assert record['plan'] == plan and record['launch_sha256'] == digest(launchpath)
                    for task, metric in mainlaunch['task_primary_metrics'].items():
                        assert metric in ['acc,none', 'acc_norm,none']
                        # Keep both metrics descriptively. Only the frozen
                        # primary metric may enter a primary task contrast.
                        task_cache[name, task] = {}
                        for short in ['acc', 'acc_norm']:
                            ids, values = task_items(record, task, metric=short, expected_count=task_counts[task],
                                task_manifest_sha256=mainlaunch['task_manifest_sha256'])
                            task_cache[name, task][short] = (ids, values)
                else:
                    assert record['design'] == plan['design']
                    assert record['evaluation_launch_sha256'] == digest(launchpath)
                    assert record['parent_main_launch_sha256'] == launch['parent_main_launch_sha256']
                    if domain == 'ppl':
                        document_series(record)
                        assert set(record['scores']) == set(mainlaunch['ppl_evaluation_order'])
                        ppl_records[name] = record
                    else:
                        assert record['quality_data_read'] is False
                        assert record['catalog_sha256'] == mainlaunch['hardware_cost_contract']['catalog_sha256']
                        cost_records[name] = record
                available[name][domain] = True
            except (FileNotFoundError, KeyError, ValueError, AssertionError) as exc:
                available[name][domain] = False
                failures[f'{name}/{domain}'] = repr(exc)

    def series(name, contrast):
        if contrast['scale'] == 'nll':
            assert contrast['benchmark'] == 'c4_confirmation'
            return document_series(ppl_records[name])
        task = contrast['benchmark']
        assert task in task_counts
        metric = mainlaunch['task_primary_metrics'][task].split(',')[0]
        assert contrast['metric'] == metric
        return task_cache[name, task][metric]

    inference = analyze_declared_contrasts(mainlaunch['primary_contrasts'],
        {name: p['design'] for name, p in plans.items()}, series)
    dense = {p['model_folder']: p['name'] for p in launch['plans'] if p['design']['method'] == 'dense'}
    quality, tasks, costs = {}, {}, []
    for name, plan in plans.items():
        if name in ppl_records and dense[plan['model_folder']] in ppl_records:
            reference = ppl_records[dense[plan['model_folder']]]['scores']
            quality[name] = {dataset: {
                'ppl': value['ppl'], 'dense_ppl_ratio': value['ppl'] / reference[dataset]['ppl'],
                'point_pass': value['ppl'] <= mainlaunch['quality_dense_ratio_limit'] * reference[dataset]['ppl'],
                'unit': value['unit']}
                for dataset, value in ppl_records[name]['scores'].items()}
        if available[name]['tasks']:
            tasks[name] = {task: {metric: float(values.mean()) for metric, (_, values) in task_cache[name, task].items()}
                           for task in task_counts}
    workload_ids = [w['id'] for w in mainlaunch['hardware_cost_contract']['workloads']]
    for pair in mainlaunch['primary_cost_pairs']:
        assert len(pair['candidate_names']) == len(pair['reference_names']) == 3
        for index, (candidate, reference) in enumerate(zip(pair['candidate_names'], pair['reference_names'])):
            assert plans[candidate]['design']['seed'] == [5, 6, 7][index]
            assert plans[reference]['design']['seed'] in [None, [5, 6, 7][index]]
            assert plans[candidate]['model_folder'] == plans[reference]['model_folder'] == pair['model_folder']
            row = {'pair_id': pair['id'], 'seed': [5, 6, 7][index], 'candidate': candidate, 'reference': reference,
                   'status': 'unavailable'}
            try:
                cc = {r['id']: r for r in cost_records[candidate]['rows']}
                direct = {r['id']: r for r in cost_records[reference]['rows']}
                oracle = {r['id']: r for r in cost_records[candidate]['perfect_service_oracle_rows']}
                assert cost_records[candidate]['perfect_service_oracle_is_empirical'] is False
                assert set(cc) == set(direct) == set(oracle) == set(workload_ids)
                assert all(r['platform'] == 'packed' for r in cc.values())
                assert all(r['platform'] == 'direct' for r in direct.values())
                row.update(status='completed', workloads=[{
                    'id': key, 'primary': cc[key]['primary'],
                    'candidate_design': cc[key]['design_id'], 'reference_design': direct[key]['design_id'],
                    'macro_area_times_logical_cycles_ratio': cc[key]['macro_area_times_logical_cycles'] / direct[key]['macro_area_times_logical_cycles'],
                    'candidate_cycles': cc[key]['cycles'], 'reference_cycles': direct[key]['cycles'],
                    'modeled_cycle_ratio_at_imposed_common_footprint': cc[key]['cycles'] / direct[key]['cycles'],
                    'area_definition': mainlaunch['hardware_cost_contract']['area_definition'],
                    'perfect_service_oracle_cycles': oracle[key]['cycles'],
                    'perfect_service_oracle_cost_ratio': oracle[key]['macro_area_times_logical_cycles'] / direct[key]['macro_area_times_logical_cycles'],
                    'perfect_service_oracle_is_empirical': False,
                    'candidate_area_um2': cc[key]['final_macro_area_um2'], 'reference_area_um2': direct[key]['final_macro_area_um2']}
                    for key in workload_ids],
                    both_endpoints_pass_all_reported_ppl_point_limits=all(
                        quality[name][dataset]['point_pass'] for name in [candidate, reference]
                        for dataset in mainlaunch['ppl_evaluation_order']))
            except (KeyError, ValueError, AssertionError) as exc:
                row['error'] = repr(exc)
            costs.append(row)
    complete = all(all(domains.values()) for domains in available.values()) and inference['all_declared_contrasts_completed']
    complete = complete and all(r['status'] == 'completed' for r in costs)
    decisions = declared_decisions(mainlaunch, inference, quality, costs)
    complete = complete and decisions['all_declared_decisions_available']
    result = {'status': 'audited' if complete else 'incomplete',
              'created_utc': datetime.now(timezone.utc).isoformat(),
              'main_launch_sha256': launch['parent_main_launch_sha256'],
              'evaluation_launch_sha256': digest(launchpath), 'source_records_sha256': source_records,
              'source_sha256': mainlaunch['source_sha256'], 'availability': available, 'failures': failures,
              'inference': inference, 'quality': quality, 'tasks_descriptive': tasks, 'cost_comparisons': costs,
              'declared_claim_decisions': decisions,
              'all_declared_evidence_completed': complete, 'recipes_reselected_after_confirmation': False,
              'whole_chip_acceleration_measured': False,
              'interpretation': 'Review the prespecified claims and gates against every result; completeness alone is not superiority.'}
    output.write_text(json.dumps(result, indent=2) + '\n')
    print('MAIN CONFIRMATION ANALYSIS', result['status'], flush=True)
    if not complete:
        raise RuntimeError('Incomplete analysis preserved; do not silently omit failed evidence')


if __name__ == '__main__':
    main()
