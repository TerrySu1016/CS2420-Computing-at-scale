"""Replay stored main statistics on CPU with NumPy; do not rebuild models.

This checks result identities and repeats the frozen paired calculation. It
does not independently validate the statistical method, rerun predictions,
or certify the omitted cached model/IP assets. Original guards stay intact.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import platform
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
from validation.confirmed_task_items import task_items
from validation.main_confirmation_analysis import document_series, analyze_declared_contrasts
from validation.main_result_decisions import declared_decisions


def digest(path):
    sha = hashlib.sha256()
    with path.open('rb') as stream:
        while chunk := stream.read(1024 * 1024):
            sha.update(chunk)
    return sha.hexdigest()


def same(actual, expected):
    if isinstance(expected, dict):
        assert actual.keys() == expected.keys()
        for key in expected:
            same(actual[key], expected[key])
    elif isinstance(expected, list):
        assert len(actual) == len(expected)
        for left, right in zip(actual, expected):
            same(left, right)
    elif isinstance(expected, float):
        assert math.isclose(actual, expected, rel_tol=0., abs_tol=1e-12), (actual, expected)
    else:
        assert actual == expected, (actual, expected)


def normalized_paths(mapping):
    """Read Windows-written manifest keys without changing original bytes."""
    normalized = {name.replace('\\', '/'): value for name, value in mapping.items()}
    assert len(normalized) == len(mapping), 'Ambiguous manifest paths'
    return normalized


def finite_sample_numbers(value):
    """Reject nonfinite stored likelihoods as well as other numeric samples."""
    if isinstance(value, float):
        assert math.isfinite(value), 'Nonfinite number in a stored task sample'
    elif isinstance(value, dict):
        for child in value.values():
            finite_sample_numbers(child)
    elif isinstance(value, list):
        for child in value:
            finite_sample_numbers(child)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', default='validation/results/main_artifact_reproduction.json')
    args = parser.parse_args()
    destination = (ROOT / args.output).resolve()
    assert destination.is_relative_to(ROOT.resolve()) and not destination.exists()
    analysispath = ROOT / 'validation/results/main_confirmation_analysis.json'
    mainpath = ROOT / 'validation/main_confirmation_launch.json'
    evalpath = ROOT / 'validation/main_endpoint_evaluation_launch.json'
    result, mainlaunch, evaluation = [json.loads(p.read_text(encoding='utf8'))
                                     for p in [analysispath, mainpath, evalpath]]
    assert result['status'] == 'audited' and result['all_declared_evidence_completed']
    assert result['main_launch_sha256'] == evaluation['parent_main_launch_sha256'] == digest(mainpath)
    assert result['evaluation_launch_sha256'] == digest(evalpath)
    source_hashes = {}
    frozen_sources = normalized_paths(mainlaunch['source_sha256'])
    frozen_raw = normalized_paths(result['source_records_sha256'])
    for name in ['validation/paired_inference.py', 'validation/confirmed_task_items.py',
                 'validation/main_confirmation_analysis.py', 'validation/main_result_decisions.py']:
        expected = frozen_sources[name]
        source_hashes[name] = digest(ROOT / name)
        assert source_hashes[name] == expected
    plans = {p['name']: p for p in evaluation['plans']}
    assert len(plans) == len(mainlaunch['endpoint_plans']) == 20
    assert {name: p['design'] for name, p in plans.items()} == {p['name']: p for p in mainlaunch['endpoint_plans']}
    counts = {'piqa': 1838, 'hellaswag': 10042, 'arc_easy': 2376}
    documents, items, costs, quality, tasks, raw_hashes = {}, {}, {}, {}, {}, {}
    for name, plan in plans.items():
        for domain in ['ppl', 'tasks', 'cost']:
            relative = f'validation/results/main_endpoint_{domain}/{name}.json'
            path = ROOT / relative
            raw_hashes[relative] = digest(path)
            assert raw_hashes[relative] == frozen_raw[relative]
            record = json.loads(path.read_text(encoding='utf8'))
            assert record['status'] == 'completed'
            if domain == 'tasks':
                assert record['plan'] == plan and record['launch_sha256'] == digest(evalpath)
                finite_sample_numbers(record['result']['samples'])
                tasks[name] = {}
                for task, count in counts.items():
                    tasks[name][task] = {}
                    for metric in ['acc', 'acc_norm']:
                        ids, values = task_items(record, task, metric=metric, expected_count=count,
                            task_manifest_sha256=mainlaunch['task_manifest_sha256'])
                        items[name, task, metric] = ids, values
                        tasks[name][task][metric] = float(values.mean())
            else:
                assert record['design'] == plan['design']
                assert record['evaluation_launch_sha256'] == digest(evalpath)
                assert record['parent_main_launch_sha256'] == digest(mainpath)
                if domain == 'ppl':
                    document_series(record)
                    assert set(record['scores']) == set(mainlaunch['ppl_evaluation_order'])
                    documents[name] = record
                else:
                    assert record['quality_data_read'] is False
                    assert record['catalog_sha256'] == mainlaunch['hardware_cost_contract']['catalog_sha256']
                    costs[name] = record
        print('RAW RECORD IDENTITIES', name, flush=True)
    dense = {p['model_folder']: p['name'] for p in evaluation['plans'] if p['design']['method'] == 'dense'}
    for name, plan in plans.items():
        reference = documents[dense[plan['model_folder']]]['scores']
        quality[name] = {dataset: {
            'ppl': value['ppl'], 'dense_ppl_ratio': value['ppl'] / reference[dataset]['ppl'],
            'point_pass': value['ppl'] <= mainlaunch['quality_dense_ratio_limit'] * reference[dataset]['ppl'],
            'unit': value['unit']} for dataset, value in documents[name]['scores'].items()}
    same(quality, result['quality'])
    same(tasks, result['tasks_descriptive'])

    def series(name, contrast):
        if contrast['scale'] == 'nll':
            assert contrast['benchmark'] == 'c4_confirmation'
            return document_series(documents[name])
        task = contrast['benchmark']
        metric = mainlaunch['task_primary_metrics'][task].split(',')[0]
        assert contrast['metric'] == metric
        return items[name, task, metric]

    print('REPLAYING ALL FORTY PAIRED CONTRASTS', flush=True)
    inference = analyze_declared_contrasts(mainlaunch['primary_contrasts'],
        {name: p['design'] for name, p in plans.items()}, series)
    same(inference, result['inference'])
    assert len(inference['contrasts']) == 40 and inference['all_declared_contrasts_completed']
    expected_pairs = {p['id']: p for p in mainlaunch['primary_cost_pairs']}
    seen, workload_checks = set(), 0
    for row in result['cost_comparisons']:
        assert row['status'] == 'completed'
        identity = row['pair_id'], row['seed']
        assert identity not in seen
        seen.add(identity)
        pair = expected_pairs[row['pair_id']]
        index = [5, 6, 7].index(row['seed'])
        assert row['candidate'] == pair['candidate_names'][index]
        assert row['reference'] == pair['reference_names'][index]
        cc = {w['id']: w for w in costs[row['candidate']]['rows']}
        direct = {w['id']: w for w in costs[row['reference']]['rows']}
        oracle = {w['id']: w for w in costs[row['candidate']]['perfect_service_oracle_rows']}
        assert set(cc) == set(direct) == set(oracle) == {w['id'] for w in row['workloads']}
        for w in row['workloads']:
            c, d, o = cc[w['id']], direct[w['id']], oracle[w['id']]
            same(w['candidate_cycles'], c['cycles'])
            same(w['reference_cycles'], d['cycles'])
            same(w['candidate_area_um2'], c['final_macro_area_um2'])
            same(w['reference_area_um2'], d['final_macro_area_um2'])
            same(w['macro_area_times_logical_cycles_ratio'], c['macro_area_times_logical_cycles'] / d['macro_area_times_logical_cycles'])
            same(w['modeled_cycle_ratio_at_imposed_common_footprint'], c['cycles'] / d['cycles'])
            same(w['perfect_service_oracle_cycles'], o['cycles'])
            same(w['perfect_service_oracle_cost_ratio'], o['macro_area_times_logical_cycles'] / d['macro_area_times_logical_cycles'])
            workload_checks += 1
    assert seen == {(key, seed) for key in expected_pairs for seed in [5, 6, 7]}
    assert workload_checks == 144 and len(raw_hashes) == 60
    decisions = declared_decisions(mainlaunch, inference, quality, result['cost_comparisons'])
    same(decisions, result['declared_claim_decisions'])
    output = {'status': 'passed', 'created_utc': datetime.now(timezone.utc).isoformat(),
        'scope': 'CPU replay of stored predictions, paired statistics and recorded cost arithmetic; no model inference, independent statistical method, or physical-flow reproduction.',
        'model_or_tokenizer_loaded': False, 'external_cache_required': False,
        'all_stored_task_sample_floats_finite': True,
        'raw_records_checked': len(raw_hashes), 'contrasts_replayed': len(inference['contrasts']),
        'paired_bootstrap_draws_per_contrast': 50000, 'cost_workload_rows_checked': workload_checks,
        'floating_absolute_tolerance': 1e-12, 'versions': {'python': platform.python_version(), 'numpy': np.__version__},
        'entrypoint_sha256': digest(Path(__file__)), 'frozen_helper_sources_sha256': source_hashes,
        'analysis_sha256': digest(analysispath), 'main_launch_sha256': digest(mainpath),
        'evaluation_launch_sha256': digest(evalpath), 'raw_records_sha256': raw_hashes}
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(output, indent=2) + '\n', encoding='utf8')
    print('MAIN STORED-EVIDENCE REPLAY PASSED', flush=True)


if __name__ == '__main__':
    main()
