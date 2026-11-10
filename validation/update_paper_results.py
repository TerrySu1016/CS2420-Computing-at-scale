"""Fill the working manuscript from complete, verified experiment summaries."""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / 'validation/results'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    names = ['phase4_campaign_summary.json', 'phase4_refined_summary.json',
             'opt350_refined_summary.json', 'phase4_confirmation_summary.json',
             'alpha_ablation_summary.json', 'component_ablations_summary.json',
             'hybrid_summary.json', 'lmeval_summary.json', 'payoff_summary.json', 'linear_storage_summary.json']
    summaries = {n: json.loads((RESULTS / n).read_text(encoding='utf8')) for n in names}
    assert all(s['complete'] for s in summaries.values())
    campaign, small, large, fresh, alpha, components, hybrid, tasks, payoff, storage = [summaries[n] for n in names]
    for name, sha in campaign['summary_sha256'].items():
        assert digest(RESULTS / name) == sha
    assert tasks['task_evaluations'] == 15
    selected = lambda s, tol: next(p for p in s['matched_quality_frontiers']
                                  if p['criterion'] == 'both' and p['ppl_tolerance'] == tol)
    f125, f350 = selected(small, .1), selected(large, .1)
    recovery = {p['method']: p for p in components['points'] if p['ncal'] == 128}
    gate_text = ', '.join(f"{m.replace('_sensitive', '')}: {'pass' if ok else 'fail'}"
                          for m, ok in fresh['method_point_gates'].items())
    abstract = (
        'Column combining packs row-dependent sparse supports onto fewer systolic columns, '
        'but its quality benefit must pay for input selection and delivery. We evaluate '
        'calibration-only combining with least-squares recovery against graph-consistent '
        'channel pruning, giving each method its own layer sensitivity and a common integer '
        'work budget. On two OPT checkpoints, we separate three-seed development frontiers '
        'from a frozen OPT-125M check using two new calibration seeds and 128 new documents. '
        f'At a +10% PPL limit on both development datasets, the cheapest measured channel/CC '
        f'choices require {f125["selected"]["graph_sensitive"]["tiles"]:,}/'
        f'{f125["selected"]["cc_sensitive"]["tiles"]:,} block tiles on OPT-125M and '
        f'{f350["selected"]["graph_sensitive"]["tiles"]:,}/'
        f'{f350["selected"]["cc_sensitive"]["tiles"]:,} on OPT-350M. '
        'Fifteen full zero-shot task evaluations do not establish a CC-versus-channel accuracy '
        'winner. Under fixed operator allocations, larger maximum groups worsen quality. '
        'Open-tool synthesis and global-route timing of a 16-receiver FP16/FP32 broadcast '
        'macro show 4.34%, 5.86% and 10.16% added cell area for alpha 2, 4 and 8. '
        'The macro passes a separately declared 10 ns target; the original single-PE 5 ns '
        'failures remain reported. These measurements yield conditional break-even bounds, '
        'not achieved chip acceleration: memory supply and a complete array schedule remain '
        'unimplemented. The results identify a deployment boundary and a baseline-allocation '
        'confound rather than a universal advantage of Transformer column combining.'
    )
    lines = ['### 4.1 Fair allocation changes the matched-work comparison', '',
             'Table 1 compares three-development-seed mean PPL at 87.5% block work. '
             'Each method uses LS and its own sensitivity measurements. Dense WT/C4 PPL is '
             '28.8028/23.2696 for OPT-125M and 22.7882/19.6518 for OPT-350M. '
             'Lower PPL is better; eligible operator sets still differ as stated in Section 2.', '',
             '| Model | Method | Block tiles | Mean WT PPL | Mean C4 PPL |',
             '|---|---|---:|---:|---:|']
    for label, summary, ratio_key in [('OPT-125M', small, 'nominal_ratio'), ('OPT-350M', large, 'rho')]:
        for method, title in [('graph_sensitive', 'Channel + LS'), ('cc_sensitive', 'CC + LS')]:
            p = next(x for x in summary['series'] if x['method'] == method and x[ratio_key] == .875)
            lines.append(f"| {label} | {title} | {p['tiles']:,} | "
                         f"{p['validation']['mean_ppl']:.4f} | {p['c4_heldout']['mean_ppl']:.4f} |")
    lines += ['', 'On OPT-125M, the earlier advantage over uniformly narrowed FFNs disappears '
              'after giving channel pruning its own layer allocation. This corrects an '
              'allocation confound; it does not show that row-dependent supports lack '
              'representational value. At 75%, the initial checks of both models show smaller '
              'PPL losses for CC, but neither primary method meets the +10% gate. '
              'Relative improvement at that budget is not a passing deployment result.', '',
              'OPT-350M also revises its initial single-seed result: although CC has lower '
              'mean PPL than channel pruning at 87.5%, its third calibration seed fails '
              'the WT +10% gate. The 90% CC setting passes both datasets in all three '
              'seeds. The 90% channel setting fails WT in the third seed. The full '
              'per-seed scale report retains this variability rather than relying on '
              'a favorable mean or the initial seed.', '',
              '![OPT-125M complete development curves](./validation/figures/phase4/refined_curves.png)', '',
              'Figure 1. All thirteen primary budgets, with three calibration pipelines. '
              'The horizontal work axis includes the unchanged head but excludes stalls. '
              'Lines guide the eye; no unmeasured quality crossing is used for selection. '
              'C4 intervals condition on the fixed pipelines and sampled documents.', '',
              '### 4.2 Same-quality frontiers and fresh confirmation', '',
              'Every development seed must pass both datasets. Table 2 selects measured points '
              'only; a dense fallback is used if no measured compressed point passes. '
              'These are discrete frontiers of the executed implementations.', '',
              'The three-seed OPT-350M extension starts at 90% retention. A dense fallback '
              'therefore means no tested compressed point passes the gate; it does not '
              'rule out an unmeasured milder budget above 90%.', '',
              '| Model | PPL limit | Channel tiles | CC tiles | Extra CC work allowed at equal clock/PE count |',
              '|---|---:|---:|---:|---:|']
    for label, summary in [('OPT-125M', small), ('OPT-350M', large)]:
        for tol in [.05, .1]:
            p = selected(summary, tol)
            lines.append(f"| {label} | +{tol:.0%} | {p['selected']['graph_sensitive']['tiles']:,} | "
                         f"{p['selected']['cc_sensitive']['tiles']:,} | {p['equal_clock_extra_work_allowance']:,} |")
    lines += ['', 'The fine OPT-125M grid does not create a positive allowance at either primary '
              'quality limit. A positive allowance elsewhere is a necessary implementation '
              'budget under the stated clock/PE assumption, not measured speedup. '
              'Unchanged head/projection work and global hardware penalties enter Section 5.', '',
              'The two OPT-125M +10% choices were frozen before the new C4 sample. Table 3 '
              'reports each fresh seed separately; a point gate and an interval wholly below '
              'the gate are distinct criteria.', '',
              '| Method | Fresh seed | C4 PPL | PPL / new dense [paired 95% CI] | Point ≤ 1.10 | Upper CI ≤ 1.10 |',
              '|---|---:|---:|---|---|---|']
    for p in fresh['points']:
        ratio = p['to_dense']; lo, hi = ratio['paired_document_95_ci']
        lines.append(f"| {p['method'].replace('_sensitive', '')} | {p['seed']} | {p['ppl']:.4f} | "
                     f"{ratio['ppl_ratio']:.4f} [{lo:.4f}, {hi:.4f}] | {p['point_gate_pass']} | "
                     f"{p['upper_interval_pass']} |")
    lines += ['', f'Both-seed method gates: **{gate_text}**. The choices were not retuned on '
              'these documents. OPT-350M remains an adaptive development extension, without '
              'a corresponding fresh confirmation. Its different architecture prevents a '
              'size-only causal interpretation.', '',
              '![OPT-350M development curves](./validation/figures/phase4/opt350_refined.png)', '',
              'Figure 2. Three development seeds at three declared moderate budgets. '
              'The seed-0 75% failures remain in the initial report and are not silently '
              'promoted to a three-seed 75% study.', '',
              '### 4.3 Downstream task evidence', '',
              'All five pipelines completed all PIQA, HellaSwag and ARC-Easy examples. '
              'All twelve matched-budget CC-minus-channel paired intervals include zero '
              'across the two metrics, three tasks and two budgets. This is neither a '
              'superiority nor an equivalence result. At 75%, both methods have lower '
              'HellaSwag accuracy and normalized accuracy than dense, with the respective '
              'unadjusted paired intervals wholly below zero.', '',
              '![Paired task differences](./validation/figures/phase4/downstream_paired.png)', '',
              'Figure 3. Full-task paired example intervals, conditional on one development '
              'calibration pipeline per compressed configuration. All metrics, raw example '
              'outcomes and prompt hashes are retained in the '
              '[downstream report](./validation/LMEVAL_REPORT.md).', '',
              '### 4.4 Compensation, grouping and calibration', '',
              'In the earlier fixed-support intervention, adding anchored LS changes WT PPL '
              'from 34.2756 to 31.5427. Pooled local squared error on disjoint C4 documents '
              'falls 31.95%; a mean-only correction gives 3.43%. This supports recovery of '
              'predictable removed contributions in that setting. It does not prove '
              'Transformer-specific tolerance or reliable ranking of whole-model '
              'interventions by unweighted local reconstruction error.', '',
              'The current component checks use 4,536 block tiles and one development seed. '
              'The no-LS control has exactly the compensated reference\'s mask. Fixed and '
              'bounded-swap groups share the RIA reference\'s operator allocation. '
              'Changing calibration to 32 or 64 sequences rebuilds moments, grouping, '
              'sensitivity and allocation together.', '',
              '| Component | Calibration sequences | WT PPL | C4 PPL |', '|---|---:|---:|---:|']
    for p in components['points']:
        lines.append(f"| {p['method']} | {p['ncal']} | {p['wt_ppl']:.4f} | {p['c4_ppl']:.4f} |")
    lines += ['', 'These are component checks, not an equal-search-runtime competition or '
              'a population claim about grouping algorithms. Their paired C4 intervals '
              'are reported without selecting a favorable metric in the '
              '[complete component report](./validation/COMPONENT_ABLATIONS_REPORT.md).', '',
              '### 4.5 Maximum group size', '',
              'The alpha sweep fixes the alpha-2 operator allocation. Increasing maximum '
              'group size to four or eight worsens WT and C4 PPL at both tested budgets.', '',
              '| Alpha | Block budget | WT PPL | C4 PPL |', '|---:|---:|---:|---:|']
    for p in alpha['points']:
        lines.append(f"| {p['alpha']} | {p['rho']:.1%} | {p['wt_ppl']:.4f} | {p['c4_ppl']:.4f} |")
    lines += ['', 'The larger-alpha partition extension is greedy and is not reallocated '
              'to optimize each alpha. The result supports alpha 2 for this pipeline, '
              'not a universal optimum. Because alpha is a maximum, larger-alpha '
              'feasible sets contain the smaller-alpha partitions; the observed loss '
              'does not establish reduced representational capacity. Compact selector metadata may decrease at fixed '
              'group count because more groups become singletons; fixed-width selectors '
              'and synthesized logic still become larger. The '
              '[encoding report](./validation/ALPHA_ABLATION_REPORT.md) separates these quantities.', '',
              '### 4.6 Mixed allocation with matching pure controls', '',
              'The hybrid uses the same candidate set and solver as its pure graph and '
              'expanded-CC restrictions. Expanded CC can reduce attention before FC2 is '
              'exhausted, unlike the staged primary recipe. This control prevents '
              'attributing every improvement from a larger candidate set to mixing.', '',
              '| Budget | Mode | WT PPL | C4 PPL | Graph / CC blocks |', '|---:|---|---:|---:|---:|']
    for p in hybrid['points']:
        lines.append(f"| {p['rho']:.1%} | {p['mode']} | {p['wt_ppl']:.4f} | {p['c4_ppl']:.4f} | "
                     f"{p['block_counts']['graph']} / {p['block_counts']['cc']} |")
    lines += ['', 'At the fixed development seed, the mixed prototype has lower WT and C4 '
              'PPL than both pure restrictions at all three budgets. The six paired C4 '
              'document intervals for those comparisons lie below a PPL ratio of one. '
              'This is conditional evidence for these pipelines, not replication over '
              'calibration seeds. The mixed 75% point still fails the +10% quality limit.', '',
              'The proxy optimum follows from the candidate choices; lower proxy loss '
              'does not guarantee lower full-model PPL. This one-seed prototype optimizes '
              'tile work, not measured routing overhead. HSP supplies direct prior art '
              'for heterogeneous pruning and resource-constrained allocation. The '
              '[hybrid report](./validation/HYBRID_REPORT.md) includes paired comparisons '
              'with both pure restrictions and with the primary staged CC recipe.']
    conclusion = (
        'Fair layer allocation materially changes the initial OPT-125M comparison: at '
        'the measured all-seed +5% and +10% quality frontiers, the executed packing '
        'pipeline saves no work over channel pruning. At the +10% gate on the '
        'three-seed OPT-350M grid, channel/CC require '
        f'{f350["selected"]["graph_sensitive"]["tiles"]:,}/'
        f'{f350["selected"]["cc_sensitive"]["tiles"]:,} block tiles, leaving '
        f'{f350["equal_clock_extra_work_allowance"]:,} additional-work units '
        'under equal clock and PE count. This is a sampled development frontier, '
        'with dense fallback, rather than a continuous optimum or fresh confirmation. '
        'Measured selector/broadcast macros establish nonzero '
        'costs, while the input audit exposes the activation supply still required. '
        'The next deployment claim must join a passing quality frontier to a concrete '
        'memory and array schedule that fits its conditional cost allowance. '
        'Until that implementation exists, a complete-chip acceleration claim '
        'and a Transformer-over-CNN explanation remain unsupported.'
    )
    path = ROOT / 'ProposalC_Paper_Draft.md'
    text = path.read_text(encoding='utf8')
    text = text.replace('Results sections will be finalized after the declared experiment matrices and fresh-data check complete.',
                        'The declared Phase 4 matrices and fresh-data check are complete; remaining publication limitations are stated in Section 7.')
    text, n = re.subn(r'(?s)(## Abstract\n\n).*?(\n## 1\. Introduction)',
                      lambda m: m[1] + abstract + '\n' + m[2], text)
    assert n == 1
    text, n = re.subn(r'(?s)(## 4\. Quality results\n\n).*?(\n## 5\. Hardware)',
                      lambda m: m[1] + '\n'.join(lines) + '\n' + m[2], text)
    assert n == 1
    if '## 8. Conclusion' in text:
        text = re.sub(r'(?s)## 8\. Conclusion\n\n.*?(?=## References and evidence)',
                      '## 8. Conclusion\n\n' + conclusion + '\n\n', text)
    else:
        text = text.replace('## References and evidence',
                            '## 8. Conclusion\n\n' + conclusion + '\n\n## References and evidence')
    numerical_costs = [
        '### 5.4 Numerical break-even screens', '',
        'Table 4 applies the measured alpha-2 macro ratio to a hypothetical equal-area '
        'PE array at a common clock. Fixed-PE and equal-area allowances are different '
        'questions. Both still require a valid input schedule, and the equal-area '
        'column assumes continuously divisible throughput rather than discrete array sizes.', '',
        '| Model | PPL limit | Fixed-PE extra-work allowance | Equal-area screening allowance | '
        'Equal-area screening speedup at zero stalls |', '|---|---:|---:|---:|---:|']
    for p in payoff['points']:
        s = next(x for x in payoff['conditional_scenarios'] if x['model'] == p['model']
                 and x['ppl_tolerance'] == p['ppl_tolerance'] and x['clock_ratio'] == 1.
                 and x['comparison'] == 'macro_ratio_screening_only')
        numerical_costs.append(f"| {p['model']} | +{p['ppl_tolerance']:.0%} | "
                               f"{p['equal_clock_fixed_pe_extra_work_allowance']:.1f} | "
                               f"{s['extra_work_allowance']:.2f} | {s['no_extra_work_speedup']:.5f}x |")
    numerical_costs += ['', 'A positive allowance is an implementation budget, not a measured '
                        'saving. Zero or negative allowance cannot accommodate positive '
                        'additional CC work under that scenario. This comparison charges '
                        'the provisioned selector array globally, including graph-pruned layers.', '',
                        'When a method falls back to the entire dense model, no packed groups '
                        'remain and the separate implementation can use the direct-input '
                        'reference. Its area ratio is one. This differs from a graph-pruned '
                        'layer on a chip that still supports packing in other layers.', '',
                        '![Conditional quality and cost screen](./validation/figures/phase4/payoff_screen.png)', '',
                        'Figure 4. Macro area extrapolated globally, common clock and zero '
                        'extra stalls. The C4 mean/interval curves do not replace the '
                        'all-seed, both-dataset selection rule.', '',
                        'For comparison with uncompressed dense execution, the same +10% '
                        'quality selections give the following conditional linear-work '
                        'ratios. A gain over dense does not establish a gain over '
                        'quality-matched channel pruning.', '',
                        '| Model | Channel versus dense, ideal | CC versus dense, ideal | '
                        'CC versus dense, equal-area screen |', '|---|---:|---:|---:|']
    for p in payoff['dense_reference_scenarios']:
        if p['ppl_tolerance'] == .1:
            numerical_costs.append(f"| {p['model']} | {p['channel_fixed_pe_no_stall_speedup']:.5f}x | "
                                   f"{p['cc_fixed_pe_no_stall_speedup']:.5f}x | "
                                   f"{p['cc_macro_equal_area_no_stall_speedup']:.5f}x |")
    numerical_costs += ['', 'No value in these tables is a measured GPU, FPGA or whole-array '
                        'speedup. Clock-ratio sensitivity scenarios and all source hashes '
                        'are retained in the [payoff report](./validation/PAYOFF_REPORT.md).', '']
    numerical_costs += ['### 5.5 Parameter encoding is a separate resource', '',
                       'A specified alpha-2 FP16 format stores values, a full original-input '
                       'permutation, singleton/pair flags and row selectors. Compact selectors '
                       'use one bit per pair and row; the fixed alternative reserves one bit '
                       'per packed value. Both methods have equal-size per-operator headers. '
                       'The tied vocabulary matrix is counted once, and OPT-350M projections '
                       'are included. Biases, normalization, positional embeddings, real '
                       'alignment and working state are excluded. This is a size calculation, '
                       'not an implemented checkpoint encoder or measured memory traffic.', '',
                       '| Model | PPL limit | Channel MiB | Compact CC MiB range | '
                       'Fixed-selector CC MiB range |', '|---|---:|---:|---:|---:|']
    for p in storage['comparisons']:
        compact = '–'.join(f'{x / 2**20:.4f}' for x in p['cc_compact_bytes_range'])
        fixed = '–'.join(f'{x / 2**20:.4f}' for x in p['cc_fixed_bytes_range'])
        numerical_costs.append(f"| {p['model']} | +{p['ppl_tolerance']:.0%} | "
                               f"{p['graph_bytes'] / 2**20:.4f} | {compact} | {fixed} |")
    numerical_costs += ['', 'Ranges cover all three development pipelines. Under the separate '
                        'assumption of streaming every encoded parameter once at equal sustained '
                        'bandwidth without cache reuse, byte ratios describe that component of '
                        'time. They do not establish end-to-end speed. A full model must satisfy '
                        'compute, parameter and activation supply limits and dependency timing; '
                        'the separate ideal ratios cannot simply be multiplied. '
                        'The [format contract and per-seed counts](./validation/LINEAR_STORAGE_REPORT.md) '
                        'keep these assumptions explicit.', '']
    if '### 5.4 Numerical break-even screens' in text:
        text = re.sub(r'(?s)### 5\.4 Numerical break-even screens.*?(?=## 6\. Related work)',
                      lambda m: '\n'.join(numerical_costs) + '\n', text)
    else:
        text = text.replace('## 6. Related work', '\n'.join(numerical_costs) + '\n## 6. Related work')
    path.write_text(text, encoding='utf8')
    g350 = next(p for p in large['series'] if p['method'] == 'graph_sensitive' and p['rho'] == .875)
    c350 = next(p for p in large['series'] if p['method'] == 'cc_sensitive' and p['rho'] == .875)
    brief = f'''# Proposal C: Discussion brief

## Current research question

A model contains many weights. Channel pruning removes an entire input path. Column combining instead lets different outputs retain the most useful parts of that path and packs the retained weights into fewer physical positions. This is more flexible, but requires selectors and delivery of each original input to the correct position.

The main question is now: **at the same model-quality requirement, can the computation saved by column combining cover the input-network cost?** Demonstrating that columns can be packed or that fewer weights remain is insufficient to answer this question.

## Changes from the original proposal

The original proposal emphasized transferring column combining from CNNs to Transformers, ideally without retraining. With pretrained-model experiments and hardware-tool results now available, the focus has shifted to fair comparisons and conditions for benefit. Grouping uses existing methods; LS compensation, per-layer allocation, and hybrid pruning also have prior work and cannot simply be claimed as our inventions.

Previously, CC used per-layer allocation while the channel-pruning baseline did not. After correcting this imbalance, the earlier clear advantage on OPT-125M disappeared. This is an important baseline correction, not a consequence of insufficient GPU memory.

## Useful experimental progress

- **A boundary has been confirmed on fresh data.** At the +10% PPL gate on OPT-125M, both main methods require 4,404 tiles. Both new calibration seeds pass on fresh C4 data, but CC saves no additional work to pay for the input network.
- **The second model is complete.** At the same 87.5% compute budget, mean WT PPL over three OPT-350M development seeds is {g350['validation']['mean_ppl']:.2f} for channel pruning and {c350['validation']['mean_ppl']:.2f} for CC. Requiring all three seeds on both datasets to pass +10%, minimum tile counts are {f350['selected']['graph_sensitive']['tiles']:,} and {f350['selected']['cc_sensitive']['tiles']:,}, respectively. These remain development results without independent fresh-data confirmation.
- **The hybrid shows a preliminary signal.** At the 85% budget with one development seed, WT PPL is 31.50 for channel pruning, 30.93 for pure CC, and 30.50 for the hybrid. The hybrid outperforms matched pure methods at all three tested budgets, but multiple seeds and actual input costs still need validation; 75% remains unacceptable.
- **Hardware overhead has been synthesized.** A macro with 16 floating-point receivers and up to 2/4/8 input choices adds approximately 4.34%/5.86%/10.16% area. These are open-source-tool results for a specific macro, not whole-chip acceleration. The new 10 ns design passes its checks; the earlier single-PE failures at 5 ns are retained.
- **Downstream tasks show no clear winner.** Across three full tasks and two accuracy metrics, paired intervals for CC versus channel pruning all include zero. This does not establish equivalence.

PPL measures uncertainty when predicting the next token; lower is better. A 10% PPL increase is not a 10% accuracy loss. The +5%/+10% thresholds here are predefined comparison gates, not universal product acceptance standards.

Three seeds changed the early 350M conclusion: 87.5% CC fails the WT gate on the third seed, whereas 90% CC passes on all three seeds and both datasets. At 90%, channel pruning fails WT for one seed.

The minimum tile counts for 350M are selected only from the tested 90%, 87.5%, and 85% budgets and the uncompressed model. Falling back to the uncompressed model means none of those compressed candidates passed every gate; it does not rule out milder compression between 90% and 100%.

## Answers to the two questions from the professor

**Why can recovery work without gradient retraining?** We use a small amount of unlabeled text and LS to adjust retained weights so they compensate for removed contributions. In the fixed-mask comparison at the 87.5% budget, PPL improves from {recovery['ria_no_ls']['wt_ppl']:.2f} to {recovery['ria']['wt_ppl']:.2f}. This explains part of the recovery; it does not imply data-free compression, unchanged weights, or success at every budget. Zero-shot task evaluation is separate: it provides no task demonstrations in the prompt.

**Are Transformers easier than CNNs?** This has not been established. In a ConvNeXt pilot, adding LS with the same mask improves accuracy from 70.16% to 72.19%, so gradient-free recovery is not exclusive to Transformers. Retraining in an older CNN paper does not prove CNNs require it. The current vision comparisons remove different parameter fractions and have too few repetitions to attribute the overall difference to architecture. The missing requirement is fair evidence; buying a larger GPU alone cannot resolve it.

## GPU requirements

**No rental was needed for this round.** The local 6 GB GPU completed the validation above. Layerwise processing and reusable calibration caches allow both OPT models to run. More GPU memory does not automatically improve pruning quality. Before testing larger modern models, choose the model and estimate memory and runtime, then decide whether to rent and set a spending limit.

## Hardware details to confirm with the professor

The original MX design already handles multiple inputs. Confirm which precision, input bandwidth, and bit-serial or parallel delivery scheme to inherit. Our FP16/FP32 macro assumes inputs are already available; full fetching, broadcasting, and array scheduling are not implemented. Their costs must fit within the measured margin before CC can be described as worthwhile.

The current evidence supports a workshop-oriented research draft and discussion materials, not a guaranteed submission-ready full paper. The largest remaining needs are complete input delivery, repeated validation of the hybrid, and additional model families. Overlap with HSP and other prior work must remain explicit in the novelty discussion.

The four-slide presentation allocates approximately 4 minutes to speaking and 2 minutes to discussion. See the [full report](./validation/PHASE4_REPORT.md) for evidence and the [research draft](./ProposalC_Paper_Draft.md) for technical writing.
'''
    brief_path = ROOT / 'ProposalC_Phase4_Discussion_Brief_zh.md'
    brief_path.write_text(brief, encoding='utf8')
    record = {'complete': True, 'paper_sha256': digest(path),
              'chinese_brief_sha256': digest(brief_path),
              'source_summary_sha256': {n: digest(RESULTS / n) for n in names},
              'historical_source_sha256': {n: digest(ROOT / 'validation' / n) for n in [
                  'PHASE2_REPORT.md', 'PHASE2_RESULT_TABLES.md',
                  'PHASE3_REPORT.md', 'PHASE3_RESULT_TABLES.md']},
              'figure_sha256': {n: digest(ROOT / 'validation/figures/phase4' / n) for n in [
                  'refined_curves.png', 'opt350_refined.png',
                  'downstream_paired.png', 'payoff_screen.png']},
              'update_script_sha256': digest(Path(__file__)),
              'publication_ready': False}
    (RESULTS / 'paper_evidence_manifest.json').write_text(json.dumps(record, indent=2), encoding='utf8')
    print('Working manuscript populated from complete evidence; not marked submission-ready.')


if __name__ == '__main__':
    main()
