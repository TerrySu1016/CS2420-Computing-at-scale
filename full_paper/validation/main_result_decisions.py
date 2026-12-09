"""Apply predeclared claim gates without treating completion as superiority."""


def declared_decisions(main, inference, quality, costs):
    contrasts = {r['declaration']['id']: r for r in inference['contrasts']}
    results = []
    for declaration in main['claim_decisions']:
        result = {'declaration': declaration, 'status': 'unavailable',
                  'whole_chip_acceleration_claim': False, 'pipeline_population_inference': False}
        try:
            def passes(ids):
                rows = [contrasts[key] for key in ids]
                assert all(r['status'] == 'completed' for r in rows)
                return all(r['point_pass_every_pipeline'] and r['interval_pass_conditional_average'] for r in rows)
            c4_eligible = passes(declaration['ppl_eligibility_contrast_ids'])
            task_compatible = passes(declaration['task_noninferiority_contrast_ids'])
            names = set(declaration['candidate_names'] + declaration['reference_names'])
            reported_ppl = all(quality[name][dataset]['point_pass'] for name in names for dataset in main['ppl_evaluation_order'])
            superiority = contrasts[declaration['ppl_superiority_contrast_id']]
            assert superiority['status'] == 'completed'
            inf = superiority['inference']
            strictly_better = max(inf['per_pipeline_ppl_ratio']) < 1 and inf['ppl_ratio_family_95_interval'][1] < 1
            rows = sorted([r for r in costs if r['pair_id'] == declaration['cost_pair_id']], key=lambda r: r['seed'])
            assert [r['seed'] for r in rows] == [5, 6, 7] and all(r['status'] == 'completed' for r in rows)
            values = [{r['id']: r for r in row['workloads']} for row in rows]
            workloads = []
            for workload in main['hardware_cost_contract']['workloads']:
                key = workload['id']
                actual = [r[key]['macro_area_times_logical_cycles_ratio'] for r in values]
                oracle = [r[key]['perfect_service_oracle_cost_ratio'] for r in values]
                assert all(v > 0 for v in actual + oracle)
                selected = key in declaration['primary_for_workloads']
                workloads.append({'id': key, 'selected_development_direct_comparator': selected,
                    'actual_ratios': actual, 'synthetic_oracle_ratios': oracle,
                    'actual_favorable_every_pipeline': max(actual) < 1,
                    'actual_unfavorable_every_pipeline': min(actual) >= 1,
                    'oracle_unfavorable_every_pipeline': min(oracle) >= 1,
                    'joint_positive_cross_scale_case': selected and c4_eligible and reported_ppl and task_compatible and max(actual) < 1,
                    'scoped_negative_cost_at_matched_ppl': selected and c4_eligible and reported_ppl and min(actual) >= 1,
                    'free_selection_exclusion_at_matched_ppl': selected and c4_eligible and reported_ppl and min(oracle) >= 1})
            result.update(status='completed', c4_dense_limit_confirmed=c4_eligible,
                all_reported_ppl_point_limits_pass=reported_ppl,
                all_declared_task_noninferiority_checks_pass=task_compatible,
                cc_ppl_superiority_confirmed=strictly_better, workloads=workloads,
                interpretation='PPL-only cost boundaries are explicitly narrower than downstream-compatible cases. Oracle exclusions assume the measured direct cell-area floor and fixed execution contract; that area is not a proven global lower bound and no universal CC impossibility is inferred.')
        except (KeyError, ValueError, AssertionError) as exc:
            result['error'] = repr(exc)
        results.append(result)
    return {'comparisons': results, 'all_declared_decisions_available': all(r['status'] == 'completed' for r in results),
            'thresholds_reselected_after_confirmation': False, 'completeness_is_superiority': False}
