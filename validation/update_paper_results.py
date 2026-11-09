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
    brief = f'''# Proposal C：讨论前的中文说明

## 现在究竟在研究什么

模型里有很多权重。删通道像把某条输入线路整体拆掉；叠列则让不同输出分别保留这条线路里最有用的部分，再挤到更少的物理位置中。后者更灵活，但必须加选择器，并把原始输入送到正确位置。

因此，主问题已经变成：**在模型质量达到同一要求时，叠列省下的计算，够不够支付输入网络的成本？** 仅仅证明能把列叠起来，或者权重更少，还不够回答这个问题。

## 和第一版有什么不同

第一版偏重“把 CNN 的 column combining 搬到 Transformer，而且希望不用重训”。现在已有真实模型和硬件工具结果，研究重点转向公平比较和适用条件。分组采用已有方法；LS 补偿、逐层分配和混合剪枝也都有前人工作，不能直接包装成我们的发明。

此前叠列用逐层分配，而删通道基线没有。补齐这个差别后，OPT-125M 上原来的明显优势消失。这是一次重要的纠正，不是显存不足造成的。

## 实验到底有没有有用进展

- **有一个经过新数据确认的边界。** OPT-125M 在 +10% PPL 门槛下，两种主方法都需要 4,404 个计算块；两个新校准种子都通过新 C4 数据的门槛，但叠列没有额外省下计算来支付输入网络。
- **第二个模型已经补齐。** 在相同 87.5% 计算预算下，OPT-350M 的三个开发种子平均 WT PPL 为：删通道 {g350['validation']['mean_ppl']:.2f}，叠列 {c350['validation']['mean_ppl']:.2f}。同样要求三个种子、两套数据都通过 +10% 时，最少块数分别为 {f350['selected']['graph_sensitive']['tiles']:,} 和 {f350['selected']['cc_sensitive']['tiles']:,}。这些仍是开发结果，没有独立新数据确认。
- **混合方案有初步信号。** 在 85% 预算、一个开发种子上，WT PPL 是删通道 31.50、纯叠列 30.93、混合 30.50。三个已测预算中，混合都比匹配的纯方法质量好，但还缺多种子和真实输入成本验证；75% 仍不合格。
- **硬件开销已有实际综合结果。** 16 个浮点接收单元的宏单元里，最多 2/4/8 路输入使面积增加约 4.34%/5.86%/10.16%。这是特定宏单元的开源工具结果，还不是完整芯片加速。新的 10 ns 设计通过了检查，旧的单 PE 5 ns 失败也保留了。
- **下游任务没有检出明确胜者。** 三个完整任务、两种准确率指标中，叠列和删通道的配对区间都包含零。这不能解释为已经证明两种方法等效。

PPL 可以理解为模型预测下一个词时的不确定程度，越低越好。PPL 增加 10% 不等于准确率下降 10%；这里的 +5%/+10% 是事先选定的比较门槛，不是普遍适用的产品验收标准。

三个种子改变了 350M 的早期判断：87.5% 叠列在第三个种子中没有通过 WT 门槛；90% 叠列则在三个种子、两套数据上都通过了。90% 删通道有一个种子的 WT 未通过。

350M 的“最少块数”只在已测的 90%、87.5%、85% 三档和未压缩模型中选择。若某种方法退回未压缩模型，意思是这些已测压缩点没有全部通过；不能据此断言 90% 到 100% 之间更轻的压缩也不行。

## 教授的两个问题怎么回答

**为什么可以不用梯度重训？** 我们会看一小批不带标签的文本，用 LS 调整保留下来的权重，让它们尽量补回删掉的贡献。这轮 87.5% 预算的相同掩码对照中，PPL 从 {recovery['ria_no_ls']['wt_ppl']:.2f} 改善到 {recovery['ria']['wt_ppl']:.2f}。这能解释一部分恢复，但不意味着完全不看数据、权重不改变，或任何预算都能成功。零样本任务评测则是另一个概念：提示里不放任务示例。

**Transformer 是不是比 CNN 更容易？** 目前不能这样说。一个 ConvNeXt 先导实验中，同一掩码加 LS 后，准确率也从 70.16% 恢复到 72.19%，所以无梯度恢复并非 Transformer 独有。旧 CNN 论文使用了重训，并不等于已经证明 CNN 必须重训。现有视觉对照压缩的参数比例不同，重复次数也不足，不能把整体差别归因于架构。这里缺的是公平证据，不是买一张更大的 GPU 就能解决。

## 现在需要租 GPU 吗

**这轮不需要。** 本机 6 GB GPU 已完成上述验证。分层处理和复用校准缓存让两个 OPT 模型都能运行。租更大显存不会自动改善剪枝后的质量。之后如果要验证更大的现代模型，应先确定模型、预计显存和时长，再决定是否租赁及费用上限。

## 讨论中最值得请教授帮助确认的事

原始 MX 设计已经能处理多路输入。现在应确认继承哪一种精度、输入带宽，以及按位串行还是并行的数据供应方式。我们的 FP16/FP32 宏单元假定输入已经到位；完整的取数、广播和阵列调度还没实现。它们最终必须装进测得的成本余量，才能说“划算”。

当前适合形成 workshop 方向的研究稿和讨论材料，还不能承诺已经有可直接投稿的完整论文。最需要补的是完整输入方案、混合方案的重复验证，以及更多模型家族；HSP 等相关工作的重叠也必须保留在新意讨论中。

四页 slides 的讲稿安排约 4 分钟，留约 2 分钟讨论。完整证据见[本轮总报告](./validation/PHASE4_REPORT.md)，技术写作见[英文研究稿](./ProposalC_Paper_Draft.md)。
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
