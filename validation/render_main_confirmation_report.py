"""Render every frozen independent comparison from the completed audit."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation.prepare_phase3 import digest


def main():
    source = ROOT / 'validation/results/main_confirmation_analysis.json'
    result = json.loads(source.read_text())
    assert result['status'] == 'audited' and result['all_declared_evidence_completed'] is True
    launchpath = ROOT / 'validation/main_confirmation_launch.json'
    assert digest(launchpath) == result['main_launch_sha256']
    launch = json.loads(launchpath.read_text())
    plans = {p['name']: p for p in launch['endpoint_plans']}
    sources = {str(source.relative_to(ROOT)): digest(source), str(launchpath.relative_to(ROOT)): digest(launchpath)}
    def read(path):
        sources[str(path.relative_to(ROOT))] = digest(path)
        return json.loads(path.read_text())
    def label(name):
        p = plans[name]
        return f"{p['model_folder']} / {p['method']} / {p['initializer']['budget_ratio']:g} / seed {p['seed']}"
    def points(values, factor=1):
        return ' / '.join(f'{factor * v:.6f}' for v in values)
    lines = ['# Frozen independent confirmation: complete report', '',
        'All declared endpoint constructions, cost checks, reserved/standard PPL evaluations and full downstream tasks completed. The recipe family was sealed before predictions; no endpoint was selected again using confirmation losses. Completion is not a claim of superiority.', '',
        'The primary opportunity workload is prefill 128 with 256 FP16 input words per clock. All twelve workloads and every declared direct comparator remain below. Physical cost means post-repair standard-cell instance area times modeled cycles, joining 8-by-4 connected circuits to a 128-by-128 logical schedule. It is not a measured whole-chip footprint, latency or energy result.', '',
        '## PPL: every endpoint and dataset', '',
        '| Endpoint | Reserved C4 | Ratio to dense | WT-2 test | Ratio to dense | Official C4 validation | Ratio to dense |',
        '|---|---:|---:|---:|---:|---:|---:|']
    for name in plans:
        q = result['quality'][name]
        values = [q[key] for key in launch['ppl_evaluation_order']]
        cells = ' | '.join(f"{v['ppl']:.6f} | {v['dense_ppl_ratio']:.6f}" for v in values)
        lines.append(f'| {label(name)} | {cells} |')
    lines += ['', 'Reserved C4 contains 256 project-held-out document windows sampled from the cached training shard, distinct from official C4 validation. FP32 cross-entropy on FP16 logits is primary. Standard concatenated windows are not independent documents.', '',
        '## All declared paired contrasts', '',
        'NLL rows report PPL ratios. Accuracy rows report percentage-point differences. Intervals use 50,000 paired unit-bootstrap draws and the frozen Bonferroni family sizes, conditional on the three fixed compression pipelines. They do not infer a population distribution of compression seeds.', '',
        '| Contrast | Estimate | Family-wise 95% interval | Seeds 5 / 6 / 7 | Threshold | Every point passes | Conditional-average interval passes |',
        '|---|---:|---|---|---:|---|---|']
    for row in result['inference']['contrasts']:
        assert row['status'] == 'completed'
        d, inf = row['declaration'], row['inference']
        nll = d['scale'] == 'nll'
        value = inf['ppl_geometric_mean_ratio'] if nll else inf['estimate_candidate_minus_reference'] * 100
        bounds = inf['ppl_ratio_family_95_interval'] if nll else [100 * v for v in inf['bonferroni_family_95_percentile_interval']]
        pp = inf['per_pipeline_ppl_ratio'] if nll else [100 * v for v in inf['per_pipeline_delta']]
        threshold = d['threshold'] * (1 if nll else 100)
        lines.append(f"| {d['id']} | {value:.6f} | [{bounds[0]:.6f}, {bounds[1]:.6f}] | {points(pp)} | {threshold:.6f} | {row['point_pass_every_pipeline']} | {row['interval_pass_conditional_average']} |")
    lines += ['', '## Full downstream metrics', '',
        'All tasks use zero demonstrations. PIQA raw accuracy, HellaSwag normalized accuracy and ARC-Easy normalized accuracy are primary; both metrics are retained.', '',
        '| Endpoint | PIQA raw / normalized (%) | HellaSwag raw / normalized (%) | ARC-Easy raw / normalized (%) |',
        '|---|---|---|---|']
    for name in plans:
        q = result['tasks_descriptive'][name]
        values = [points([q[t]['acc'], q[t]['acc_norm']], 100) for t in ['piqa', 'hellaswag', 'arc_easy']]
        lines.append(f"| {label(name)} | " + ' | '.join(values) + ' |')
    lines += ['', '## Actual-cost and idealized-service comparisons', '',
        'Each cell below retains the three seed-specific ratios in order 5 / 6 / 7. A ratio below one favors CC. The oracle grants free row-dependent input selection and the measured direct cell area; this area is a reference assumption, not a proven global lower bound. Quality feasibility must be checked separately.', '',
        '| Pair | Workload | Cell-area-times-cycle ratio | Modeled cycle ratio at imposed footprint | Synthetic zero-selection-premium ratio |',
        '|---|---|---|---|---|']
    for pair in launch['primary_cost_pairs']:
        rows = sorted([r for r in result['cost_comparisons'] if r['pair_id'] == pair['id']], key=lambda r: r['seed'])
        assert [r['seed'] for r in rows] == [5, 6, 7]
        values = [{w['id']: w for w in row['workloads']} for row in rows]
        for workload in launch['hardware_cost_contract']['workloads']:
            key = workload['id']
            a = points([r[key]['macro_area_times_logical_cycles_ratio'] for r in values])
            c = points([r[key]['modeled_cycle_ratio_at_imposed_common_footprint'] for r in values])
            o = points([r[key]['perfect_service_oracle_cost_ratio'] for r in values])
            lines.append(f"| {pair['id']} | {key} | {a} | {c} | {o} |")
    lines += ['', '## Predeclared claim gates', '',
        '| Comparison | Reserved C4 limit confirmed | All reported PPL points within limits | All task noninferiority checks pass | CC C4 superiority confirmed | Joint positive workload cases |',
        '|---|---|---|---|---|---|']
    for row in result['declared_claim_decisions']['comparisons']:
        assert row['status'] == 'completed'
        favorable = ', '.join(w['id'] for w in row['workloads'] if w['joint_positive_cross_scale_case']) or 'None'
        lines.append(f"| {row['declaration']['id']} | {row['c4_dense_limit_confirmed']} | {row['all_reported_ppl_point_limits_pass']} | {row['all_declared_task_noninferiority_checks_pass']} | {row['cc_ppl_superiority_confirmed']} | {favorable} |")
    lines += ['', 'A failed task noninferiority check narrows PPL-based claims. A cost failure is specific to the tested endpoint and execution contract; it is not evidence that every possible CC architecture fails.', '',
        '## Observed construction resources', '',
        'Wall times are resource observations on the local laptop, not controlled cross-machine speed benchmarks. Moments/grouping and candidate scoring are shared by the declared endpoint family; do not assign their whole cost independently to every method or present joint candidate scoring as isolated algorithm timing.', '',
        '| Model | Seed | Moments + RIA grouping (s) | Joint candidate scoring (s) | Peak allocated MiB: moments / scores |',
        '|---|---:|---:|---:|---|']
    for model in launch['models']:
        for seed in launch['seeds']:
            base = ROOT / '.cache/proposalc/main_confirmation' / model / f'seed{seed}'
            moments = read(base / 'moments_manifest.json')
            scores = read(base / 'candidate_scores.json')
            assert moments['status'] == scores['status'] == 'completed'
            lines.append(f"| {model} | {seed} | {moments['seconds']:.3f} | {scores['seconds']:.3f} | {moments['peak_allocated_MiB']:.1f} / {scores['peak_allocated_MiB']:.1f} |")
    lines += ['', '| Endpoint | Constructor including save/checkpoint work (s) | Peak allocated MiB |', '|---|---:|---:|']
    for name, p in plans.items():
        if p['method'] == 'dense':
            continue
        receipt = read(ROOT / 'validation/results/main_initializers' / (name + '.json'))
        assert receipt['status'] == 'completed'
        lines.append(f"| {label(name)} | {receipt['seconds']:.3f} | {receipt['peak_allocated_MiB']:.1f} |")
    lines += ['', '## Provenance and scope', '',
        '[Frozen selection](main_development_selection.json), [main launch](main_confirmation_launch.json), [complete numerical audit](results/main_confirmation_analysis.json), [decision protocol](FINAL_CONFIRMATION_DECISION_PROTOCOL.md), and [precise area definition](PHYSICAL_AREA_DEFINITION.md). Raw failures and development attempts remain preserved. No whole-chip acceleration, broad Transformer/CNN ranking, or algorithmic firstness is inferred.', '']
    destination = ROOT / 'validation/MAIN_CONFIRMATION_REPORT.md'
    destination.write_text('\n'.join(lines), encoding='utf8')
    provenance = {'created_utc': datetime.now(timezone.utc).isoformat(), 'source_records_sha256': sources,
        'renderer_sha256': digest(Path(__file__)), 'report_sha256': digest(destination),
        'all_declared_endpoints_and_contrasts_rendered': True, 'new_model_evaluations': 0}
    (ROOT / 'validation/results/main_report_provenance.json').write_text(json.dumps(provenance, indent=2) + '\n')
    print('MAIN CONFIRMATION REPORT RENDERED', len(plans), len(result['inference']['contrasts']), flush=True)


if __name__ == '__main__':
    main()
