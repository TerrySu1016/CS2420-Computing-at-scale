# When Does Post-Training Column Combining Pay Off on Systolic Arrays?

**Working research position, 9 November 2026. The declared Phase 4 campaign is complete.** This is an updated evidence map and paper plan. Earlier proposals and slides are preserved. The linked experiment reports, rather than this planning snapshot, are authoritative for numerical results.

## 中文速览

研究问题已经从“能不能把 Transformer 的列叠起来”变成了：**在相同质量要求下，叠列节省的计算，够不够支付选择器、输入搬运和布线的成本？** 这比预设 Transformer 比 CNN 更好压缩更容易严谨回答。

当前最重要的正反两面证据：

- **公平基线改变了 OPT-125M 的结论。** 给删通道同样的逐层敏感性分配和 LS 补偿后，在 87.5% 预算下，它的平均 WT PPL 为 30.06，叠列为 30.23。完整细网格共覆盖两种主方法、13 个预算和三个开发种子；在两套数据、每个种子都通过的规则下，两者达到 +5% / +10% PPL 门槛分别都需要至少 4,608 / 4,404 个计算块。因此，当前实现没有省出支付额外输入网络的工作量。冻结在 4,404 块后的新 C4 确认已完成：两种方法在两个新种子中都通过 +10% 门槛，各自的配对区间上界也低于门槛；两种方法之间的差值仍未检出明确优势。
- **OPT-350M 的三种子验证已完成，结论比单次实验更严格。** 在 87.5% 预算下，叠列的平均 WT PPL 为 25.08，删通道为 26.21，但叠列第三个种子的 WT 未通过 +10% 门槛。90% 叠列通过了三个种子、两套数据的要求；90% 删通道有一个种子的 WT 未通过。按已测的 90%/87.5%/85% 三档和未压缩参考选择，最低计算块数为叠列 16,576、删通道 18,432。未测的 90%–100% 之间可能存在合格的删通道配置，因此这不是连续最优比较，也还没有独立新数据确认。
- **盈亏平衡已经可以给出条件数字。** 350M 在上述已测前沿、同频同 PE 数量下，留下 1,856 个额外工作单位；若把 16 接收器宏单元的面积比例外推到等面积阵列，则余量约为 1,022.16，零额外停顿时的线性计算比值为 1.05613 倍。它只是实现必须满足的预算，不是已经实现的速度。125M 的同质量比较没有这样的工作余量。
- **75% 仍太激进。** 两个模型的当前结果都未在该预算达到要求。OPT-350M 上叠列虽比删通道损失小，仍不能把“比较好”写成“质量合格”。
- **完整下游任务已跑完。** OPT-125M 的五个模型配置完成了 PIQA、HellaSwag、ARC-Easy 共 15 次完整零样本评测。87.5% 和 75% 下，叠列与删通道的 12 个配对准确率差值区间都包含零，当前不能宣称哪一种在这些任务上胜出，也不能把“没检出差异”当成已经证明等效。
- **增大分组没有带来质量收益。** 同一组逐层预算下，alpha=2/4/8 在 87.5% 总预算的 WT PPL 为 29.98/32.26/34.62，在 75% 为 35.65/44.03/57.43。硬件面积随 alpha 增大，因此当前主线保留 alpha=2。这个结论只限于已测的固定分配和分组扩展。
- **输入需求下降远小于计算位置下降。** alpha=2、87.5% 总预算下，12 个压缩 FC2 层合计保留 62.5% 权重位置，但掩码仍选择到约 93.7% 的原始输入维度。每个 128 行分块、每个打包组平均选择 1.50 路输入。这里计数的是已验证掩码的输入选择，不是 DRAM 访问次数或阵列周期。
- **硬件已有可综合 RTL 和开源工具证据，但还不是芯片加速。** 单个浮点单元在 alpha=2/4/8 时面积增加约 4.11%/8.25%/19.38%；包括直接输入基线在内，四个版本都未达到原定 5 ns。随后单独声明并完成的 16 接收器共享广播设计，在共同的 10 ns 目标下全部通过时序和电气检查；相对它自己的直接输入基线，面积分别增加 **4.34%/5.86%/10.16%**。两项研究的接口/物理范围和目标不同，不能用后者覆盖之前的失败，也不能相加面积。
- **混合分配器出现了有用但有限的信号。** 9 组对照已完成。在三个预算上，混合方案的 WT/C4 PPL 都低于匹配候选空间下的两种纯方案；例如 85% 时 WT 为混合 30.50、纯叠列 30.93、删通道 31.50。但这只有一个开发种子，75% 仍不合格，也未验证输入成本。HSP 已覆盖一般的异构剪枝和预算分配；当前结果不构成“首次混合分配”的新意。
- **组件消融已完成 9/9。** 当前 87.5% 预算的相同掩码对照中，加入 LS 后 WT PPL 从 31.67 降到 29.98，C4 从 25.27 降到 24.48。把校准序列从 128 减到 64 或 32，两种方法的 WT/C4 都变差；这仍是一个开发种子的完整流程比较。固定分组在 WT 上略好、C4 上略差，不能宣称统一的分组赢家。

本机 RTX 3060 Laptop 6 GB 已完成两个模型的全模型评测。当前没有显存方面的租 GPU 必要。较耗时的是校准、分组及多次评测；OPT-350M 的一个校准缓存实际约 26 分钟，缓存可供多预算重复使用。硬件综合使用 CPU/WSL。所有 GPU 作业串行执行，避免互相抢占显存。

## 1. Definitions that prevent misleading claims

For a linear operator, let `W` have shape `m x n`, and let calibration inputs be `X` with shape `n x N`. Partition the original input indices into groups `G_1,...,G_g`, each of size at most alpha. A packed representation keeps at most one weight in each output row and group, storing its value and an index identifying the selected original input.

For output row i, the reconstructed map is

`y_i = sum_j packed_weight[i,j] * x[selected_input[i,j]]`.

Different output rows can select different members of the same group. Channel deletion instead uses one common surviving input set for every row. At moderate budgets, the alpha-2 implementation mixes pairs and singletons; it does not force every operator to half density. Group count, nonzero count, value-slot storage and tiled execution cost are distinct quantities.

There is a narrow representation argument, not an empirical superiority theorem. For a **single fixed projection**, a shared support of g columns can be represented by some one-per-group partition whenever `n <= alpha*g`: place one retained column in each group and distribute the removed columns among the remaining slots. Thus optimization over all feasible partitions and row-wise survivors includes that shared-support solution. Our heuristic RIA partition need not find that solution. More importantly, graph-consistent FFN narrowing saves work in two coupled matrices, so this single-projection inclusion does not prove dominance at the same whole-model hardware budget.

**No-gradient post-training compression** means that masks and compensation use unlabeled calibration activations without backpropagation-based recovery. It does not mean data-free compression or unchanged weights. **Zero-shot task evaluation** separately means zero task examples in the prompt. The paper should not conflate these meanings.

## 2. Why compensation can help, and what remains unknown

For one output row, let S be its retained inputs, D its removed inputs, and `H = XX^T/N` the uncentered second moment. The implemented anchored objective minimizes

`(w' - w)^T H (w' - w) + lambda * ||w'_S - w_S||^2`, subject to `w'_D = 0`.

Its retained solution is

`w'_S = w_S + (H_SS + lambda I)^(-1) H_SD w_D`,

with column-vector notation and `lambda = 0.01 * mean(diag(H))`. Surviving inputs can reconstruct the predictable part of the deleted contribution. This is a known constrained quadratic reconstruction principle, not a new optimizer or a guarantee of full-model quality.

The earlier fixed-support intervention gives a concrete observation: WT PPL changed from 34.28 without compensation to 31.54 with LS; held-out local squared error fell by 31.95%, compared with 3.43% for a mean-only correction. These numbers support a recoverable linear contribution in that experiment. They do not prove that Transformers are inherently easier than CNNs, or that local error always predicts end-to-end loss. The operator-family screen already supplies a counterexample to ranking network interventions by unweighted local reconstruction error alone.

Keep the architecture mechanism question secondary. The current vision pilots have unequal compressed parameter coverage and one calibration split; they belong in limitations/supporting evidence. OPT-350M changes depth, width, normalization placement and embedding projections, so the two OPT checkpoints are not a controlled size-only experiment.

## 3. Evidence contract

| Research claim | Evidence required | Current evidence or scheduled test |
|---|---|---|
| CC preserves more quality at a given hardware-work budget | Same integer tile cap; each method has its own calibration-only sensitivity and LS; all seeds reported | Complete OPT-125M grids: 78 primary points plus 18 fixed-allocation controls; OPT-350M initial 7 points and complete 18-point extension, including 2 initial references |
| CC needs less work at the same quality | Each method's cheapest measured point passing both WT/C4 limits for every development seed | OPT-125M gives equal work at +5% and +10%; OPT-350M +10% gives CC 16,576 versus channel dense fallback 18,432 on the limited measured grid |
| The selected primary pipeline generalizes to unused data | Freeze separate method budgets before viewing 128 new C4 documents; new calibration seeds 3/4 | Both frozen methods pass both fresh C4 point gates and upper-CI gates at 4,404 tiles; paired CC/channel intervals include one |
| Language quality beyond PPL is retained | Full PIQA, HellaSwag, ARC-Easy; fixed zero-shot prompts; paired example intervals | Five pipelines and 15 full task evaluations completed; all 12 matched-budget CC/channel intervals include zero; no equivalence or superiority claim |
| Alpha provides a useful quality/cost tradeoff | Alpha 2/4/8 at identical work and operator allocation; matched hardware measurements | Six quality points completed; alpha 4/8 worsen both datasets at both tested budgets and cost more macro area |
| Mixed choices help beyond a larger candidate set | Same candidate space and solver restricted to pure graph, pure CC and mixed modes | Nine points complete; hybrid improves both PPL datasets at all three budgets, conditional on one seed; 75% still fails +10% |
| Benefit comes from compensation/grouping/data rather than an accidental setting | Same-support LS on/off; fixed/swap/RIA grouping; full-pipeline calibration 32/64/128 | Nine configurations completed and verified; LS improves both PPL datasets, smaller calibration sets worsen both pipelines, grouping order depends on the dataset; one development seed |
| Actual hardware overhead fits within the saved work | Integrated arithmetic/input network plus clock, area and input-delivery constraints | Break-even formulas, frontend, single-PE and integrated broadcast measurements completed; full delivery schedule still missing |

Historical seeds 0/1/2 remain development evidence because their results have been viewed. The new seeds 3/4 check frozen OPT-125M settings; they do not retroactively make every budget a five-seed study. Reused configurations are explicit references, not fresh replicates. Failed attempts remain in the logs and ledgers.

## 4. Fairness and statistics

The physically narrowed FFN baseline selects hidden channels, removes corresponding FC1 rows/bias and FC2 columns, then compensates FC2 with shared-support LS. Its layer allocation uses its own half-FFN sensitivity, the same four teacher-KL sequences and the same discrete quadratic allocation rule as CC. CC retains a different eligible operator space; that difference must remain visible even when total tiles match.

Report two comparisons separately:

1. **Matched work:** compare PPL and task accuracy at the same realized 128-square tile count.
2. **Matched quality:** compare the cheapest measured configurations satisfying +5% or +10% PPL on both datasets for every specified seed. Preserve nonmonotone points and use dense fallback when needed; do not interpolate an unmeasured crossing.

C4 intervals use 10,000 paired document bootstrap resamples. For three fixed pipelines, average each document's NLL difference across those pipelines before resampling documents. State that these intervals condition on the chosen pipelines; they are not population-seed confidence intervals or multiplicity-corrected tests. WT provides a full contiguous corpus score; its windows should not be presented as independent sampled documents.

The fixed-window evaluation uses all 122 complete 2,048-token windows of the tokenized WT validation corpus, scoring 249,734 next-token targets and dropping the final 1,193 tokens. Each C4 document window scores 2,047 targets; the 64-document development and 128-document confirmation samples have no trailing partial window. These conventions are unchanged across methods and recorded in every PPL result.

Downstream comparisons use saved per-example outcomes, matched document/prompt/target hashes, and paired correctness differences. Report accuracy and normalized accuracy without selecting whichever metric looks favorable after inspection.

SliceGPT is currently a result **under the common-data protocol used here**. Its recommended complete paper protocol has not been reproduced, and no general superiority over optimized SliceGPT is claimed. Include its transformation/shortcut and vocabulary-output work in any deployment comparison.

## 5. Cost model and input delivery

Let T_ref and T_CC be quality-matched block work, U unchanged work, R extra CC routing/gather/stall work in the same time units, and q the global clock ratio. A conditional speedup is

`S = q * (T_ref + U) / (T_CC + U + R)`.

For target speedup s, the additional-work allowance is

`R < q * (T_ref + U) / s - T_CC - U`.

This is meaningful only after stating the time-per-tile and input schedule. The vocabulary head contributes 2,358 unchanged linear tiles for OPT-125M. OPT-350M contributes 1,636 unchanged head/projection tiles. Attention products, nonlinearities and traffic are additional costs.

If the methods have different schedules, use `S = q * (T_ref + U + R_ref) / (T_CC + U + R_CC)`. Equal tile counts alone do not imply equal runtime. The simplified allowance screens positive net CC overhead under its stated baseline; a different compiler or dataflow would need to demonstrate any traffic or scheduling savings separately.

On the **same CC-capable chip**, a graph-pruned layer still pays the provisioned selector area. On **separately provisioned implementations**, that area and any chip-wide clock loss must be charged globally. Under the limited approximation of continuously divisible PE throughput, an area ratio a replaces q with `q/a`; this is not a validated whole-chip model.

For packed group g, let u_g count original input values actually selected by its rows. Supplying one group per cycle requires those u_g values to be available; `u_g <= alpha`. With p reads per cycle and no overlap, delivery takes at least `ceil(u_g/p)` cycles. Prefetch can hide finite latency but cannot create sustained memory bandwidth. Bank conflicts, address gathering, cross-column reuse and bit-serial scheduling need an explicit implementation.

The completed static audit reconstructs all six alpha/budget masks on CPU and checks exact equality with their evaluated mask hashes. It counts distinct selected dimensions and a stated modulo-bank service scenario. This does not evaluate coefficient-zero elimination or a controller that exploits additional reuse. Its group-service counts must not be added to rectangular tile counts. A lower compact selector-bit minimum at larger alpha is also distinct from a lower hardware cost: concentrating removals in fewer large groups can reduce minimum metadata while increasing the physical multiplexer width.

Original-index banking is a scenario, not an inherent lower bound. A group-contiguous permutation makes each group of size at most alpha conflict-free in isolation with at least alpha modulo-address banks. For FC2, the permutation can be absorbed into FC1 rows/bias and FC2 columns because the intervening activation is pointwise. This is established permutation freedom, not a new contribution. It leaves selected-input demand unchanged and does not implement simultaneous delivery to a full array, lane alignment or the memory controller. Those costs still require a concrete schedule.

The original CNN architecture's multi-stream/bit-serial input design has already been checked in the [literature audit](./ProposalC_Literature_and_Evidence_Audit.md). The question for the professor is which precision, streaming schedule and interface this Transformer project should inherit—not whether the old paper had no input mechanism. The current floating-point macros deliberately state a different FP16/FP32 interface.

The arithmetic oracle verifies the macro's fused operation. It does not establish bitwise equivalence to CUDA GEMM reduction order or a complete model in RTL. Language-quality results come from PyTorch; a hardware-in-the-loop model-quality result is not claimed.

## 6. Method novelty and go/no-go rules

Use the [primary-source reading notes](./validation/literature/phase4_novelty_boundaries.md) and [HSP decision](./validation/literature/phase4_hsp_decision.md). Channel permutation, RIA-style assignment, closed-form compensation, mixed sparsity and dynamic programming are established components. The mixed prototype currently optimizes tile work; it must not be labeled a validated routing-aware allocator.

| Gate | Pass condition | If it fails |
|---|---|---|
| Fair quality advantage | A reproducible useful region survives own-allocation channel controls | Report the boundary/negative result; remove blanket CC superiority |
| Same-quality work advantage | Positive measured work allowance after all required seed/data gates | Zero allowance cannot pay positive net extra work in this screen; a changed compiler or schedule needs separate evidence |
| Implementation feasibility | Functional correctness and acceptable timing/electrical behavior under declared constraints | Keep failed target visible; redesign or narrow the implementation claim |
| Net payoff | Measured/validated delivery and provisioned costs fit within the allowance | Report when packing does not pay, rather than calling ideal tile ratios speedups |
| Hybrid contribution | Mixed mode improves the quality/cost frontier over both pure restrictions of the same candidate space | Keep it as an ablation, not a headline method contribution |

Target an efficient/hardware-aware ML workshop first. A full conference paper remains conditional on stronger scale/family evidence and an implementation that supports the net-payoff claim. Completing experiments cannot guarantee acceptance or create novelty that prior work already covers.

The next method study should separate two decisions. First choose a provisioned array design (precision, maximum alpha, PE count and memory interface), paying its input-network area globally. Then choose a graph or CC option per block using measured or cycle-validated execution costs. A graph option may save activation traffic or cycles, but it does not refund provisioned selector silicon. An entirely graph-only model can instead be compared with a separately provisioned direct-input design. This outer-design/inner-allocation distinction is required before calling the prototype overhead-aware.

The next bounded implementation gate is a complete path from a stated memory organization through gathering/broadcast to the array. It must reproduce the selected masks, charge all input and partial-sum movement, and demonstrate that its net overhead fits the measured same-quality allowance. Preserve the present model recipes as controls. A new compiler optimization, finer threshold grid or modern model family is a separately declared follow-up; it must not be inserted retrospectively into the frozen confirmation result.

## 7. Paper structure

1. **Introduction:** the unresolved cost/quality question and why a fair channel baseline matters.
2. **Representation and implementation contract:** grouping, selectors, compensation, tile accounting and supplied-input assumptions.
3. **Evaluation protocol:** model/data revisions, baselines, development versus confirmation, paired statistics.
4. **Quality versus work:** both OPT checkpoints, matched work and matched quality, all failed budgets.
5. **Hardware and break-even:** frontend, single-PE failure, integrated broadcast, explicit unresolved memory/schedule costs.
6. **Ablations and mechanism:** LS, grouping, calibration, alpha and allocation; hybrid only if supported.
7. **Related work and limitations:** bounded comparisons, scale/family limits, SliceGPT protocol, vision appendix.

The [working manuscript](./ProposalC_Paper_Draft.md) now includes the completed results, conditional cost tables and supporting appendices. Its numerical claims link to verified ledgers and reports. It remains a research draft with explicit publication limitations, not a submission-ready paper.

## 8. Resource decisions and the next implementation gate

- This campaign finished on the existing 6 GB GPU. Per-layer statistics and bounded-batch compensation enabled OPT-350M. The observed limitation was runtime, not an out-of-memory result.
- Reproduction should run one GPU experiment at a time and reuse hashed calibration caches. CPU-only synthesis/reporting can proceed concurrently with bounded threads.
- Do not rent merely to obtain a positive result. Consider a 16–24 GB GPU only for a concrete larger-model or throughput requirement after the current gates, with measured runtime/storage needs and an agreed cost cap.
- Do not contact the professor or submit to Canvas automatically. Prepare the concrete evidence and the precision/input-schedule question for the discussion.
- The [new four-slide PDF](./discussion_2026-11-09_phase4_final/Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu.pdf) and [editable PPTX copy](./discussion_2026-11-09_phase4_final/Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu.pptx) contain the complete campaign evidence and a roughly four-minute discussion script. All four PowerPoint slides and PDF pages passed visual review. The [earlier PDF copy](./discussion_2026-11-09_phase4/Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu.pdf) and its PPTX remain unchanged.

## Evidence index

- [Completed campaign and remaining publication limits](./validation/PHASE4_REPORT.md)
- [Chinese discussion brief](./ProposalC_Phase4_Discussion_Brief_zh.md)
- [English working manuscript](./ProposalC_Paper_Draft.md)
- [Fair OPT-125M coarse curves](./validation/PHASE4_CURVES.md)
- [Complete OPT-125M refined frontier](./validation/REFINED_CURVES_REPORT.md)
- [Frozen primary comparison on new C4 documents and seeds](./validation/PHASE4_CONFIRMATION_REPORT.md)
- [Initial complete OPT-350M results](./validation/OPT350_PHASE4_REPORT.md)
- [Three-seed OPT-350M refinement](./validation/OPT350_REFINED_REPORT.md)
- [Joined same-quality hardware bounds](./validation/PAYOFF_REPORT.md)
- [Input-network measurements](./validation/HARDWARE_FRONTEND_REPORT.md)
- [Single-PE arithmetic and failed 5 ns target](./validation/FP_MAC_REPORT.md)
- [Integrated broadcast and common 10 ns checks](./validation/FP_BROADCAST_REPORT.md)
- [Earlier compensation/role evidence](./validation/PHASE2_REPORT.md)
- [Execution contracts and order](./validation/PHASE4_PLAN.md)
- [Downstream execution amendment](./validation/LMEVAL_EXECUTION_NOTES.md)
- [Full downstream results and paired intervals](./validation/LMEVAL_REPORT.md)
- [Complete alpha quality and encoding comparison](./validation/ALPHA_ABLATION_REPORT.md)
- [Mask-verified input-demand audit](./validation/INPUT_DELIVERY_REPORT.md)
- [FFN producer footprint and unimplemented dead-feature compaction](./validation/INPUT_FOOTPRINT_REPORT.md)
- [Execution and reporting amendments](./validation/PHASE4_EXECUTION_NOTES.md)
- [Complete mixed-candidate prototype and pure restrictions](./validation/HYBRID_REPORT.md)
- [Complete grouping, compensation and calibration ablations](./validation/COMPONENT_ABLATIONS_REPORT.md)
- [Specified linear-weight storage, distinct from measured traffic](./validation/LINEAR_STORAGE_REPORT.md)

All listed campaign matrices and reports are complete. Protocol snapshots preserve the chronology of their declarations; they must not be rewritten to make adaptive development appear prospectively confirmed. The complete input schedule, broader model-family validation and routing-aware hybrid remain follow-up work.
