"""Consolidate the completed campaign, retaining failed gates and scope limits."""
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / 'validation/results'


def read(name):
    return json.loads((RESULTS / name).read_text(encoding='utf8'))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    specifications = [
        ('Fair OPT-125M coarse grid', 'phase4_curves.jsonl', 'phase4_curve_summary.json', 54, 12),
        ('Initial OPT-350M', 'opt350_phase4.jsonl', 'opt350_phase4_summary.json', 7, 0),
        ('Alpha 2/4/8', 'alpha_ablation.jsonl', 'alpha_ablation_summary.json', 6, 2),
        ('OPT-125M fine grid', 'phase4_refined.jsonl', 'phase4_refined_summary.json', 42, 0),
        ('Fresh OPT-125M check', 'phase4_confirmation.jsonl', 'phase4_confirmation_summary.json', 5, 0),
        ('Mixed-candidate prototype', 'hybrid.jsonl', 'hybrid_summary.json', 9, 3),
        ('OPT-350M robustness', 'opt350_refined.jsonl', 'opt350_refined_summary.json', 18, 2),
        ('Component checks', 'component_ablations.jsonl', 'component_ablations_summary.json', 9, 2),
    ]
    summaries, records, failures, matrix = {}, [], [], []
    for label, ledger_name, summary_name, count, reused in specifications:
        summary = read(summary_name)
        assert summary['complete']
        rows = [json.loads(s) for s in (RESULTS / ledger_name).read_text(encoding='utf8').splitlines()]
        complete = [r for r in rows if r['status'] == 'completed']
        assert len(complete) == count
        assert sum(r.get('record_type') == 'explicit_historical_reuse' for r in complete) == reused
        expected_hash = summary['refined_ledger_sha256'] if 'refined_ledger_sha256' in summary else summary['ledger_sha256']
        assert digest(RESULTS / ledger_name) == expected_hash
        summaries[summary_name] = summary
        records += complete
        failures += [{'ledger': ledger_name, 'attempt': r} for r in rows if r['status'] == 'failed']
        matrix.append({'stage': label, 'complete_ledger_rows': count, 'explicit_reference_rows': reused,
                       'new_ppl_evaluations': count - reused})
    subprocess.run([sys.executable, '-X', 'utf8', 'validation/summarize_linear_storage.py'],
                   cwd=ROOT, check=True)
    for name in ['lmeval_summary.json', 'fp_broadcast_summary.json', 'fp_mac_summary.json',
                 'hardware_frontend_summary.json', 'payoff_summary.json', 'input_delivery_summary.json',
                 'input_footprint_summary.json', 'linear_storage_summary.json']:
        summaries[name] = read(name)
        assert summaries[name]['complete']
    tasks = summaries['lmeval_summary.json']
    assert tasks['model_configurations'] == 5 and tasks['task_evaluations'] == 15
    for name, sha in tasks['raw_sha256'].items():
        assert digest(RESULTS / 'lmeval' / name) == sha
    payoff = summaries['payoff_summary.json']
    for name, sha in payoff['source_summary_sha256'].items():
        assert digest(RESULTS / name) == sha
    inputs = summaries['input_delivery_summary.json']
    assert inputs['cpu_only'] and inputs['new_model_evaluations'] == 0
    assert inputs['alpha_ledger_sha256'] == digest(RESULTS / 'alpha_ablation.jsonl')
    assert len(inputs['configurations']) == 6
    assert all(layer['cpu_mask_exactly_matches_evaluated_mask']
               for config in inputs['configurations'] for layer in config['layers'])
    footprint = summaries['input_footprint_summary.json']
    assert footprint['cpu_only'] and footprint['new_quality_evaluations'] == 0
    for name, sha in footprint['source_sha256'].items():
        assert digest(ROOT / name) == sha
    assert all(p['hypothetical_layout_executed'] is False for p in footprint['points'])
    storage = summaries['linear_storage_summary.json']
    assert storage['cpu_only'] and storage['new_model_evaluations'] == 0
    assert not storage['implemented_encoder'] and not storage['measured_traffic']
    for name, sha in storage['source_sha256'].items():
        assert digest(ROOT / name) == sha
    fresh = summaries['phase4_confirmation_summary.json']
    alpha = summaries['alpha_ablation_summary.json']
    hybrid = summaries['hybrid_summary.json']
    components = summaries['component_ablations_summary.json']
    tiny = summaries['phase4_refined_summary.json']
    larger = summaries['opt350_refined_summary.json']
    task_pairs = [x for x in tasks['paired_comparisons']
                  if x['first'][0] == 'cc_sensitive' and x['second'][0] == 'graph_sensitive']
    assert len(task_pairs) == 12
    intervals_cross_zero = sum(x['paired_example_95_ci'][0] <= 0 <= x['paired_example_95_ci'][1] for x in task_pairs)
    all_alpha_worse = all(p['wt_ppl'] > next(x['wt_ppl'] for x in alpha['points'] if x['alpha'] == 2 and x['rho'] == p['rho'])
                         and p['c4_ppl'] > next(x['c4_ppl'] for x in alpha['points'] if x['alpha'] == 2 and x['rho'] == p['rho'])
                         for p in alpha['points'] if p['alpha'] > 2)
    observed_peaks = [r['peak_allocated_MiB'] for r in records if 'peak_allocated_MiB' in r]
    report = [
        '# Proposal C: completed Phase 4 evidence', '',
        '## Overview', '',
        '**The predefined experimental matrix is complete. Its results support a narrower research question, not a promise of publication or whole-system acceleration.** '
        'The central question is whether the work saved by column combining, after fair compensation and allocation, can pay for its input network.', '',
        '- After giving the OPT-125M channel-pruning baseline the same per-layer sensitivity allocation, the earlier clear CC advantage at the 87.5% budget disappeared.',
        '- Complete records cover a second model, fine budget grids, fresh-data confirmation, full downstream tasks, an alpha sweep, and component ablations. Both passes and failures are retained below.',
        f"""- Of the 12 paired downstream intervals comparing CC with channel pruning, **{intervals_cross_zero} include zero**. This does not establish equivalence.""",
        f"""- Under fixed allocation, alpha 4/8 performs worse than alpha 2 at both budgets on both PPL datasets: **{all_alpha_worse}**. Larger groups also increase measured macro area.""",
        '- The 16-receiver floating-point broadcast macro adds approximately 4.34%/5.86%/10.16% area at alpha 2/4/8. All pass under the common 10 ns target; the earlier single-PE failures at 5 ns are retained.',
        '- The local 6 GB GPU completed this validation, with no rental needed for these experiments. Full input delivery, additional larger-model families, INT8, and LoRA remain future work.', '',
        '## 1. Completed matrix and reused evidence', '',
        '| Stage | Completed rows | Exact references | New PPL evaluations |', '|---|---:|---:|---:|',
    ]
    for r in matrix:
        report.append(f"| {r['stage']} | {r['complete_ledger_rows']} | {r['explicit_reference_rows']} | {r['new_ppl_evaluations']} |")
    report += ['', f"Total: **{sum(x['complete_ledger_rows'] for x in matrix)}** complete PPL ledger rows, "
               f"including **{sum(x['explicit_reference_rows'] for x in matrix)}** explicit references and "
               f"**{sum(x['new_ppl_evaluations'] for x in matrix)}** new PPL evaluations. References are not fresh replicates. "
               'Five additional downstream pipelines give fifteen full task evaluations. Reported primary hardware comprises '
               'twelve frontend, four single-PE and four integrated-broadcast configurations; additional test '
               'vectors are validation, not extra hardware samples.', '',
               f"There are {len(failures)} retained PPL execution failures and "
               f"{len(tasks['retained_execution_failures'])} retained downstream execution failures. "
               'Execution failures are distinct from completed models that fail a quality requirement.', '',
               'Non-numerical report corrections and separate physical targets are recorded in '
               '[the execution notes](./PHASE4_EXECUTION_NOTES.md).', '',
               '## 2. Fair matched-work quality', '',
               'Both methods use their own sensitivity measurements, anchored LS and the same integer '
               'allocation rule. Their eligible operator spaces differ. Values below are mean WT PPL '
               'over three development calibration pipelines, at 87.5% block work.', '',
               '| Model | Channel + LS | CC + LS | Matched block tiles |', '|---|---:|---:|---:|']
    for label, summary, ratio_key in [('OPT-125M', tiny, 'nominal_ratio'), ('OPT-350M', larger, 'rho')]:
        pp = {m: next(p for p in summary['series'] if p['method'] == m and p[ratio_key] == .875)
              for m in ['graph_sensitive', 'cc_sensitive']}
        report.append(f"| {label} | {pp['graph_sensitive']['validation']['mean_ppl']:.4f} | "
                      f"{pp['cc_sensitive']['validation']['mean_ppl']:.4f} | {pp['cc_sensitive']['tiles']} |")
    report += ['', 'The initial 75% tests fail the +10% quality requirement in both models for both primary '
               'methods. A smaller loss at that budget is not a passing deployment point. See '
               '[OPT-350M robustness](./OPT350_REFINED_REPORT.md) and [all refined OPT-125M points](./REFINED_CURVES_REPORT.md).', '',
               '## 3. Same quality and conditional hardware allowance', '',
               'Every development seed must pass both PPL datasets. Select only measured points; '
               'dense fallback is allowed. The first allowance assumes equal clock and equal PE count. '
               'The equal-area column extrapolates the integrated alpha-2 macro ratio globally and '
               'assumes continuously divisible throughput. Neither is measured latency.', '',
               '| Model | PPL limit | Channel tiles | CC tiles | Unchanged linear tiles | '
               'Fixed-PE extra-work allowance | Equal-area screening allowance |',
               '|---|---:|---:|---:|---:|---:|---:|']
    for p in payoff['points']:
        scenario = next(s for s in payoff['conditional_scenarios'] if s['model'] == p['model']
                        and s['ppl_tolerance'] == p['ppl_tolerance'] and s['clock_ratio'] == 1.
                        and s['comparison'] == 'macro_ratio_screening_only')
        report.append(f"| {p['model']} | +{p['ppl_tolerance']:.0%} | {p['reference_tiles']} | {p['cc_tiles']} | "
                      f"{p['unchanged_linear_tiles']} | {p['equal_clock_fixed_pe_extra_work_allowance']:.1f} | "
                      f"{scenario['extra_work_allowance']:.2f} |")
    report += ['', 'Zero or negative allowance cannot pay positive additional work under that scenario. '
               'A positive allowance requires an actual input schedule before claiming payoff.', '',
               'An entirely dense fallback uses the direct-input design in the separate-implementation '
               'screen. It is not charged for an unneeded CC network. Individual graph layers on '
               'a chip that needs CC elsewhere do not recover provisioned selector area.', '',
               f"Fresh OPT-125M point gates: **{fresh['method_point_gates']}**. Both new calibration seeds "
               'must pass for each method. Individual interval crossings remain visible. The confirmed '
               f"fixed-PE extra-work allowance is **{fresh['equal_clock_extra_work_allowance']}** tile units. "
               'A null value means a required gate failed; it must not be interpreted as zero cost. '
               'The OPT-350M extension is adaptive development, without fresh confirmation.', '',
               '![Conditional quality/cost screen](./figures/phase4/payoff_screen.png)', '',
               '[Full formulas and scenarios](./PAYOFF_REPORT.md) | [Fresh confirmation](./PHASE4_CONFIRMATION_REPORT.md)', '',
               '## 4. What the input network costs', '',
               'The integrated hardware measurement includes arithmetic, input registers and selection '
               'in one macro. It assumes alpha FP16 words arrive each cycle. It omits SRAM, gathering, '
               'banking, inter-column scheduling, CTS, detailed routing/DRC, power and silicon. '
               'The static mask audit checks input selections rather than coefficient-zero elimination '
               'or a reuse-optimized controller.', '',
               '| Alpha | Budget | Selected original input dimensions | Mean words per group / 128-row service |',
               '|---:|---:|---:|---:|']
    for p in inputs['configurations']:
        report.append(f"| {p['alpha']} | {p['rho']:.1%} | {p['input_dimension_fraction_used']:.2%} | "
                      f"{p['mean_input_words_per_packed_group_service']:.4f} |")
    report += ['', 'These are address-demand counts, not DRAM reads or array cycles. A chip provisioned '
               'with selectors pays their area even in layers that use channel pruning. Minimum compact '
               'selector metadata can decrease with larger alpha while logic area increases.', '',
               '[Integrated hardware](./FP_BROADCAST_REPORT.md) | [Input-demand audit](./INPUT_DELIVERY_REPORT.md) | '
               '[Original single-PE timing failures](./FP_MAC_REPORT.md)', '',
               'A further [static producer-footprint audit](./INPUT_FOOTPRINT_REPORT.md) shows that the '
               'executed CC graph retains FC1 outputs that no FC2 row selects. Ordinary dead-feature '
               'compaction could remove some producer tiles, but that graph was not implemented or '
               'quality-evaluated. Those hypothetical savings are not substituted into these frontiers. '
               'A null payoff result is conditional on the executed pipeline, not every possible CC compiler.', '',
               'The [linear-weight encoding screen](./LINEAR_STORAGE_REPORT.md) separately counts '
               'FP16 values, singleton/pair flags, input maps and selectors at the same quality '
               'frontiers. It is a specified-format size calculation, not a serialized checkpoint '
               'or measured traffic. Compute-limited area screening and parameter-stream size '
               'must not be conflated into an unmeasured overall speedup.', '',
               '## 5. Downstream, alpha and components', '',
               'All full-task per-example outcomes, prompts and paired intervals are retained. '
               'The task study uses OPT-125M and one development calibration seed; it does not supply '
               'an OPT-350M task result or five-seed uncertainty.', '',
               '![Paired task differences](./figures/phase4/downstream_paired.png)', '',
               '| Alpha | Budget | WT PPL | C4 PPL |', '|---:|---:|---:|---:|']
    for p in alpha['points']:
        report.append(f"| {p['alpha']} | {p['rho']:.1%} | {p['wt_ppl']:.4f} | {p['c4_ppl']:.4f} |")
    report += ['', 'The alpha sweep fixes operator allocation; it does not optimize a new allocation '
               'for each maximum group size. The following component study fixes alpha 2, OPT-125M '
               'seed 0 and 4,536 block tiles.', '',
               '| Component | Calibration sequences | WT PPL | C4 PPL |', '|---|---:|---:|---:|']
    for p in components['points']:
        report.append(f"| {p['method']} | {p['ncal']} | {p['wt_ppl']:.4f} | {p['c4_ppl']:.4f} |")
    report += ['', 'The no-LS mask exactly matches its compensated reference. Grouping comparisons '
               'share the 128-sequence allocation; smaller calibration sets rebuild the whole pipeline. '
               'This is not an equal-search-runtime or multi-seed grouping competition.', '',
               '[Downstream report](./LMEVAL_REPORT.md) | [Alpha and encoding](./ALPHA_ABLATION_REPORT.md) | '
               '[Component details](./COMPONENT_ABLATIONS_REPORT.md)', '',
               '## 6. Mixed prototype and novelty', '',
               'HSP was read before this implementation. Generic mixed sparsity and the allocation '
               'solver are prior art. Expanded CC and mixed choices must be compared under the same '
               'candidate set; the primary staged CC recipe has a different candidate restriction.', '',
               '| Budget | Mode | WT PPL | C4 PPL | Graph blocks | CC blocks |', '|---:|---|---:|---:|---:|---:|']
    for p in hybrid['points']:
        report.append(f"| {p['rho']:.1%} | {p['mode']} | {p['wt_ppl']:.4f} | {p['c4_ppl']:.4f} | "
                      f"{p['block_counts']['graph']} | {p['block_counts']['cc']} |")
    report += ['', 'The mixed prototype optimizes tile work. It is not a validated routing-aware '
               'allocator. Any quality improvement here is conditional on one development seed and '
               'does not establish method novelty or a hardware advantage.', '',
               '[Hybrid controls](./HYBRID_REPORT.md) | [HSP overlap decision](./literature/phase4_hsp_decision.md) | '
               '[Primary-source boundaries](./literature/phase4_novelty_boundaries.md)', '',
               '## 7. What is finished and what remains', '',
               '| Requested item | Evidence / boundary |', '|---|---|',
               '| Hardware area/timing | Real frontend, single-PE and integrated broadcast tool flows completed; full chip/input schedule absent |',
               '| Fair channel baseline | Own-method sensitivity, shared allocation rule and LS; graph-consistent FFN narrowing |',
               '| Same-quality cost | Discrete all-seed/both-dataset frontiers, fresh primary check and conditional hardware bounds |',
               '| Second model | OPT-350M initial and three-seed extension; 75% initial gate fails |',
               '| Downstream tasks | Fifteen complete zero-shot task evaluations on five OPT-125M pipelines |',
               '| Curves and statistics | Thirteen OPT-125M budgets, three development seeds, conditional paired intervals; fresh seeds only for frozen primary choices |',
               '| Alpha and ablations | Declared matrices complete, one development seed for alpha/grouping/calibration/hybrid |',
               '| SliceGPT | Prior official-code common-data results include transformations/head; recommended full paper protocol not reproduced |',
               '| Hybrid contribution | Prototype and matching pure controls complete; real routing costs and novelty remain unresolved |',
               '| INT8, LoRA, FPGA/cycle simulation | Not performed in this campaign |', '',
               'The appropriate current deliverable is a workshop-oriented research draft and a '
               'discussion of the measured boundary. A stronger paper needs evidence that the '
               'proposed input schedule fits any positive cost allowance, plus broader model-family '
               'validation. Do not rent compute merely to seek a positive result.', '',
               f"The largest GPU allocation recorded among these PPL evaluations is {max(observed_peaks):.1f} MiB. "
               'This is allocated tensor memory in the recorded evaluations, not total device usage '
               'or a bound on every preprocessing step. The complete campaign ran on the local 6 GB GPU. '
               'Future larger-model rental should specify a model, memory/runtime estimate and cost cap first.', '',
               '[Research position and next gates](../ProposalC_Phase4_Evidence_and_Paper_Plan.md) | '
               '[Working manuscript](../ProposalC_Paper_Draft.md) | [Reproduction entry points](./README.md)', '',
               'No professor message, paid GPU rental or Canvas submission was performed.']
    (ROOT / 'validation/PHASE4_REPORT.md').write_text('\n'.join(report) + '\n', encoding='utf8')
    result = {'complete': True, 'created_utc': datetime.now(timezone.utc).isoformat(), 'matrix': matrix,
              'new_ppl_evaluations': sum(x['new_ppl_evaluations'] for x in matrix),
              'retained_ppl_execution_failures': failures,
              'downstream_configurations': 5, 'downstream_task_evaluations': 15,
              'hardware_configurations': 20, 'fresh_gates': fresh['method_point_gates'],
              'no_measured_model_latency': True,
              'summary_sha256': {name: digest(RESULTS / name) for name in summaries},
              'report_sha256': digest(ROOT / 'validation/PHASE4_REPORT.md'),
              'source_sha256': digest(Path(__file__))}
    (RESULTS / 'phase4_campaign_summary.json').write_text(json.dumps(result, indent=2), encoding='utf8')
    print('Complete campaign consolidated with failed gates and remaining implementation limits.')


if __name__ == '__main__':
    main()
