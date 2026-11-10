# Proposal C — operator roles and fixed-support recovery

**Execution date:** 8 November 2026, America/New_York.  
**Status:** completed and verified: 28 full-model evaluations, three held-out local mechanism measurements, and 21 passing unit tests. One aborted numerical-probe attempt is retained separately.  
**Evidence:** [result tables](./PHASE2_RESULT_TABLES.md), [machine-readable summary](./results/phase2_summary.json), [execution instructions](./README.md), [phase 1 report](./VALIDATION_REPORT.md).

**Subsequent evidence:** [phase 3](./PHASE3_REPORT.md) completes the moderate-budget comparisons and tile/sensitivity allocation study with 40 additional model evaluations. Its 87.5% aligned recipes pass the quality gate across three seeds; its 75% recipes do not. The phase 2 results below remain unchanged.

## Overview

**This round made substantive progress: it identified a more effective compression location, beat a stronger matched-budget channel-pruning baseline across three seeds, and obtained real-model evidence for recovery without gradient retraining. The current configuration still does not consistently meet the quality gate, establish a new algorithm, or demonstrate hardware acceleration.**

- **Compression location mattered more than the proposed grouping.** With the same fixed grouping, LS compensation, and 4,320 ideal array tiles, uniformly compressing all matrices gives validation PPL **36.67**, versus **31.82** when compressing only the second FFN projection. Existing RIA grouping improves this to **31.54**; our covariance-based pair grouping gives **32.18** and does not beat RIA.
- **The strong-baseline comparison is consistent across seeds.** After freezing the configuration, test CC PPL is **30.19 / 30.58 / 31.17** across three seeds, versus **32.16 / 32.25 / 33.44** for channel pruning that actually reduces FFN width and uses LS compensation. CC lowers PPL by **5.17%-6.79%**, but its extra selectors and input routing prevent a claim of measured speed superiority.
- **A fixed-mask experiment provides direct mechanism evidence.** With the same mask, direct weight removal gives PPL **34.28**, versus **31.54** after analytical compensation. On C4 text excluded from calibration, local error decreases by **31.95%**, compared with **3.43%** for mean-only compensation. This supports partial predictability of removed contributions from retained inputs, not data-free compression or unchanged weights.
- **CNNs also support gradient-free recovery.** With fixed masks, ConvNeXt accuracy improves **70.16% to 72.19%**, and DeiT **67.36% to 69.06%**. Their removed parameter fractions are **23.64% and 16.35%**, respectively. These results do not justify assuming Transformer superiority to CNNs.
- **Failed gates are retained.** Only **1/3** seeds pass the maximum 10% PPL-increase gate on validation and test. The 1.2x figure is an ideal work ratio for block linear layers; including the vocabulary output projection reduces it to **1.129x** during decoding, before other operators and routing overhead.
- **No GPU rental was needed.** All runs used the local RTX 3060 Laptop 6 GB, with peak allocated GPU memory of **2,339.3 MiB** recorded by PyTorch. No paid GPU was used. Final checks verified the original 31 records, pinned sources, and consistency of the new experiments.

Complete values appear in the [result tables](./PHASE2_RESULT_TABLES.md). Report-ready figures: [matched-budget quality and three-seed confirmation](./figures/phase2/quality_and_confirmation.png), [fixed-mask local recovery](./figures/phase2/local_recovery.png), and [vision layer-role comparison](./figures/phase2/vision_role_control.png). Vector PDFs are available in the same directory.

## 1. Research question and scope

The previous pilot found that uniform column combining across all OPT block matrices either caused severe quality loss or produced too little ideal tile reduction. This follow-up asks whether the **operator role**, rather than architecture name or global sparsity alone, determines a useful operating region. It also asks how much recovery comes from retaining input means versus reconstructing deleted contributions from surviving activations.

The experiments do not assume that Transformers outperform CNNs under column combining. The language and vision studies address different pieces of that question. Neither a successful local least-squares fit nor a single model comparison establishes an architecture-wide causal explanation.

The current recipe uses existing RIA channel reallocation, Wanda scores and analytical least-squares recovery. These ingredients are prior work. A positive deployment result would support a feasibility or explanatory contribution, not establish a new grouping algorithm.

## 2. Protocol, precision and selection boundaries

All language experiments use the same pinned OPT-125M checkpoint and tokenization as phase 1. Calibration consists of 128 unlabeled C4 sequences of length 2,048. We use the complete non-overlapping-window WikiText-2 validation evaluation for development, and preserve the original dense references separately for validation and test. No optimizer steps, task-label fitting or gradient-based recovery are used. Weights are FP16; calibration moments and linear solves are FP32; TF32 is disabled.

The [initial protocol](./phase2_protocol.json) declares six interventions: compress only FC1, FC2, Q, K, V or attention output projections, with fixed pairs and exact anchored row-wise LS. Each intervention leaves the other five operator families dense. FC1 and FC2 each occupy one third of the block-linear weight work, whereas one attention projection occupies one twelfth. Consequently, the six interventions do not all have equal global cost; FC1 and FC2 are the direct equal-cost comparison.

After this screen, [the grouping follow-up](./phase2_fc2_followup.json) compares fixed, swap, RIA/Wanda and covariance-pair grouping in the FC2-only scope. The later [allocation control](./phase2_allocation_control.json) compresses all six families with the same fixed grouping and LS at exactly the FC2-only total tile budget. These are adaptive development experiments; they are not described as a fully preregistered discovery study.

The [confirmation recipe](./phase2_confirmation.json) was frozen after seed-0 development: FC2 only, one survivor per pair, RIA/Wanda reallocation, homogeneous anchored LS, damping fraction 0.01. Seeds 1 and 2 use new C4 calibration samples. The seed-0 saved weights are reused. All three saved states are then evaluated on WikiText-2 test without changing the recipe. The unchanged quality gate is at most a 10% PPL increase relative to the dense reference on the same split. Test results do not select a replacement recipe in this stage.

The test split already appeared in the earlier official-baseline reproduction. This is therefore a frozen-recipe confirmation on a standard benchmark, not a previously unobserved external benchmark. Three pipeline seeds are useful for detecting instability, but do not establish broad population significance or model generality.

## 3. Operator allocation and grouping

The six family results and all negative configurations are retained in [the raw OPT ledger](./results/phase2_opt125m.jsonl). FC1-only compression gives validation PPL **40.390707**, while FC2-only fixed grouping gives **31.824785**, at the same 4,320 versus 5,184 ideal block-linear tiles. The fixed-group, uniform-allocation control gives **36.665106** at that same tile budget. The latter comparison holds grouping and recovery rules constant, isolating the effect of the allocation policy at this operating point.

Within FC2-only compression, seed-0 PPL is **31.824785** for fixed groups, **32.004157** for swap grouping, **32.178178** for the new covariance-pair proxy, and **31.542676** for existing RIA/Wanda grouping. The proposed proxy fails to improve the selected comparator. No additional covariance hyperparameter search follows this negative result.

The proxy scores deleting one member of an isolated pair using

\[
\min(w_i^2H_{ii},w_j^2H_{jj})\left(1-\frac{H_{ij}^2}{H_{ii}H_{jj}}\right).
\]

This is an undamped two-feature residual argument. Summing it over pairs ignores interactions with the other retained features and the nonlinear network. An independent pairwise LS test checks its narrow mathematical identity; the full-model result rejects its sufficiency as a better grouping objective in this pilot.

Calibration local NMSE also fails as a simple task-quality ranking: FC1 has mean local NMSE about 0.0155 and FC2 about 0.0703, yet FC1 compression damages PPL much more. These are different operator roles and output distributions. This is evidence against ranking whole-network interventions solely by unweighted local NMSE, not a proof that local reconstruction metrics are useless.

## 4. Strong channel control and seed confirmation

Dense PPL is **28.802830** on validation and **27.655869** on test. The frozen configuration produces the following results:

| Calibration/pipeline seed | CC validation PPL | Channel validation PPL | CC test PPL | Channel test PPL | CC test increase over dense |
|---:|---:|---:|---:|---:|---:|
| 0 | 31.542676 | 33.749072 | 30.190242 | 32.164353 | 9.16% |
| 1 | 31.741845 | 33.490979 | 30.577989 | 32.246752 | 10.57% |
| 2 | 32.710526 | 35.272370 | 31.169877 | 33.441887 | 12.71% |

CC has lower PPL than this strong channel baseline in all three seeds on both splits. Test PPL is **5.17%–6.79% lower** than the paired channel comparator. The validation PPL increases over dense are **9.51%, 10.20% and 13.57%**. Only **1/3 seeds passes the 10% quality gate on each split**. The direction of the comparator advantage is consistent, but robust satisfaction of the absolute quality target is not established. Neither averaging the seeds nor choosing only seed 0 changes this gate outcome.

The [channel control](./run_phase2_channel.py) retains 75% of each FFN hidden dimension, selecting channels by downstream column norm times activation RMS. It slices the corresponding upstream projection rows and biases, and reconstructs the downstream projection with exact shared-support LS. FFN width becomes 2,304 instead of 3,072; attention remains dense. This physically changes the graph and produces exactly 4,320 block-linear tiles, matching FC2-only CC.

The resulting channel model has 111,074,304 parameters. It needs no per-cell selectors and reduces downstream activation width. CC preserves all original input channels and chooses different survivors in different output rows. A quality advantage at equal ideal tiles does not imply equal SRAM traffic, routing cost, clock frequency or latency. The baseline is stronger than uncompensated channel deletion, but is not an official FLAP or globally optimized structured-pruning reproduction.

CC test evaluation loads the hashed saved states. The channel baseline is recompressed from the same checkpoint and corresponding calibration seed for each split; the split affects evaluation only. The verifier checks calibration-token equality for each paired seed. RIA plus LS takes about 293–304 seconds to compress in this local setup, compared with approximately 27–30 seconds for the shared-support channel control. Their search and factorization costs are materially different, as well as their deployment constraints.

## 5. What “without retraining” can mean

The [fixed-support controls](./phase2_mechanism_protocol.json) reuse the exact seed-0 RIA mask in every FC2 layer. The mask-only model keeps original surviving weights and original biases. Homogeneous LS changes surviving weights. Mean-only recovery keeps masked weights and adds the deleted calibration mean to the bias. Affine LS jointly fits retained coefficients and an intercept, with the same absolute ridge penalty as homogeneous LS.

For one output row with retained inputs S and deleted inputs D, homogeneous anchored recovery minimizes

\[
\mathbb E[(w^Tx-v_S^Tx_S)^2]+\lambda\|v_S-w_S\|^2,
\quad \lambda=0.01\,\operatorname{mean}(\operatorname{diag}H).
\]

Ignoring numerical roundoff, its solution is

\[
v_S=w_S+(H_{SS}+\lambda I)^{-1}H_{SD}w_D.
\]

The second term predicts part of the deleted contribution using retained inputs. The usual undamped Schur residual describes the unrecoverable part when the relevant covariance is invertible; our actual implementation retains damping. Mean-only recovery instead uses the offset \(w_D^T\mu_D\). Affine LS centers the moments and restores the appropriate mean afterward. The code is checked against an independently augmented least-squares design, including constant inputs.

The three recovery states share the same global masks and calibration examples. Their later-layer calibration activations follow their own compressed prefixes, so this is a comparison of recovery pipelines rather than identical fitted covariance matrices. Held-out local measurement uses identical **fresh dense trajectories** for every state: 16 additional C4 sequences (32,768 token inputs per layer), with both document-index and text-hash disjointness from seed-0 calibration. Each local operator error is measured directly in FP32; errors are not propagated into later layers. This isolates the changed local maps at common inputs, while full-model PPL measures their accumulated task effect.

Local NMSE is \(\sum\|(W'-W)x+(b'-b)\|^2/\sum\|Wx\|^2\). The denominator uses the original linear contribution without its bias, consistently for all variants; the numerator includes any bias change. It is not the error of the block residual or the model logits.

On the exact same seed-0 masks, validation PPL is **34.275608** without compensation, **33.581893** with mean-only recovery, **31.542676** with homogeneous LS and **31.540726** with affine LS. The additional intercept has no material task-quality advantage here. The mean-only result helps, but explains only part of the full LS improvement.

On the disjoint C4 inputs, homogeneous LS reduces pooled local squared error by **31.95%** relative to masking, affine LS by **31.97%**, and mean-only recovery by **3.43%**. Homogeneous LS lowers error in all 12 FC2 layers; per-layer reductions range from approximately 11.1% to 36.2%. Pooling weights layers by their masked squared error, rather than averaging normalized percentages. These are conditional measurements on one held-out document set, not confidence intervals over model families.

Together, the common-mask PPL comparison and held-out local measurements support a concrete mechanism: reconstruction from surviving activations contributes beyond simply restoring the removed mean. They do not prove that activation correlation alone explains all task effects, that every removed contribution is recoverable, or that the mechanism is unique to Transformers. The previous synthetic distribution-shift counterexample remains relevant.

The appropriate claim is **calibration-based post-training compression without gradient-based recovery**. It is not data-free compression, unchanged weights, or downstream zero-shot task evaluation. Analytical compensation is allowed to alter surviving pretrained coefficients. Mean recovery and adaptive allocation have direct precedents in [FLAP](https://arxiv.org/html/2312.11983); [the reading notes](./literature/phase2_reading_notes.md) identify the inspected v1 and remaining final-version check.

## 6. CNN/ViT role control

The [vision extension](./phase2_vision_protocol.json) compresses only MLP contraction layers (`mlp.fc2`): 36 layers in ConvNeXt-B and 12 in DeiT-B. Both use the exact earlier public ImageNet-V2 split, 2,000 calibration images and 8,000 disjoint evaluation images, identical preprocessing and pinned checkpoints. Each model's fixed one-of-two masks are computed from dense calibration moments and frozen across masking and LS variants. Every variant starts from pristine weights; bias is unchanged.

This holds operator role, data, preprocessing and masks within each recovery comparison constant. The models still differ in depth, training, dense accuracy and the fraction of total parameters removed. It does not match whole-model cost or establish an architecture-only effect. The paired bootstrap resamples within the fixed 1,000 classes and conditions on this one checkpoint pair and calibration split.

| Model | Dense top-1 | FC2 mask only | Same mask + LS | LS gain, pp (conditional 95% CI) | Total parameters removed |
|---|---:|---:|---:|---:|---:|
| ConvNeXt-B | 73.9000% | 70.1625% | 72.1875% | 2.0250 [1.5500, 2.4875] | 23.64% |
| DeiT-B | 70.9250% | 67.3625% | 69.0625% | 1.7000 [1.2000, 2.2250] | 16.35% |

Both models improve with same-mask analytical recovery. Residual accuracy losses are 1.7125 pp for ConvNeXt and 1.8625 pp for DeiT, under their unequal total pruning fractions. The result does not establish universal CNN superiority either. It rejects the premise that no-gradient recovery is exclusive to Transformers and shows why coverage must be controlled before interpreting a cross-model difference. The intervals use 2,000 paired within-class resamples; they are not intervals over training runs, calibration splits or architectures. No interval for the difference between architectures is claimed.

## 7. Hardware interpretation and resource use

[Actual-shape accounting](./results/phase2_hardware_bounds.json) includes all 72 block-linear matrices, even those left dense. A 128-by-128 array gives 5,184 dense tiles and 4,320 compressed tiles: a **1.2× ideal block-linear work ratio**, under equal per-tile time. The 50,272-by-768 vocabulary projection adds 2,358 tiles per decoded token. Including that unchanged head reduces the ideal decode ratio to **1.12938×**, before attention, KV traffic, other operators, routing, fill/drain or clock effects.

For a 2,048-token prefill that projects only the last prompt position through the head, the corresponding ideal ratio is about **1.19995×**. Full-logit perplexity evaluation projects every position; its workload must not be labeled last-token-only prefill. These ratios are conditional arithmetic models, not GPU or accelerator timing measurements.

An illustrative tightly packed FP16 block-weight encoding uses one selector bit per nonempty pair slot and 12 bits per original-channel ID. It occupies **84.4076%** of dense block-weight bits, versus 83.3333% for retained values alone. This optimistic format omits valid bits because every slot is occupied. It excludes alignment, buffers, biases, embeddings and other state. The current evaluation uses dense masked tensors and does not realize this storage format or a speedup kernel.

CC still requires 3,072 possible FC2 activation channels; the physically sliced baseline requires 2,304. The CC hardware analysis must account for that difference. The 2019 MX cell and input-forwarding network are prior art; a modern precision, schedule and area/clock contract remains necessary before claiming practical acceleration.

All jobs ran sequentially on the existing RTX 3060 Laptop 6 GB. No GPU rental or paid cloud job was used. The largest recorded PyTorch allocated-memory peak was **2,339.3 MiB** (about 2.28 GiB); this does not include allocator reserves, driver or display memory. RIA reallocation includes CPU linear assignment, so its approximately five-minute compression wall time is not an isolated GPU runtime or a reliable large-model scaling estimate. The source ledgers retain per-run calibration/compression/evaluation times.

## 8. Validation, failures and reproducibility

The [final ledger verification](./results/phase2_consistency.json) passed. There are 14 main OPT runs, four saved-state full-model evaluations, three saved-state local probes, six successful graph-sliced channel evaluations, and four vision evaluations: **28 full-model evaluations plus three local probes**. The [unit-test report](./results/phase2_tests.xml) records **21 passing tests**, including independent pairwise recovery and affine-LS identities. These supplement the phase-1 partition, packing, LS, official-adapter and vision-split tests.

One channel-control attempt stopped before full-model evaluation because different FP16 GEMM shapes exceeded an overly strict numerical probe tolerance. The successful implementation checks the graph identity independently in FP32 and records FP16 accumulation drift. The aborted record is retained. This changed a numerical-equivalence diagnostic, not the task-quality gate or a completed PPL outcome.

The final check binds saved states to hashes, validates mask counts and budgets, verifies evaluation token identity, checks distinct calibration seeds, confirms identical vision masks and validates per-image outcomes. It does not turn a failed quality threshold into a pass. Raw ledgers retain negative outcomes and aborted attempts. The original 31 toy-model records and phase-1 experiment ledgers are preserved.

The [historical/asset integrity check](./results/integrity.json) passed for all 68 tracked inputs/assets and confirms 31 unchanged original result lines. The source files and declared protocols, raw results and reproducible table-generation commands are linked from [the README](./README.md). The numerical figure data come from those ledgers; all three generated PNG figures were visually checked, and vector PDF versions are retained alongside them.

## 9. Paper claim and next decision

The useful result is a narrower, testable research direction: **operator-aware packing with held-out reconstruction evidence and explicit deployment costs**. Uniformly packing every matrix is a poor default in this pilot. Existing grouping plus exact recovery gives a consistent quality advantage over a substantially stronger channel baseline at equal ideal block work, while failing the desired absolute quality robustness gate.

| Candidate statement | Evidence in this phase | Limit |
|---|---|---|
| Compression placement matters at equal ideal work | Fixed grouping and LS: FC2-only 31.8248 versus uniform 36.6651 on validation | One model and seed; placement was selected adaptively |
| FC2 CC has a quality advantage over this compensated channel control | Three paired seeds on validation and frozen test | Cost matches ideal tiles, not deployment overhead; stronger current structured methods remain |
| Analytical recovery explains part of the no-retraining behavior | Same-mask PPL ablation plus disjoint-input local errors | One mask set; not a complete task-causal or architecture-causal explanation |
| A new covariance grouping algorithm is better | Not supported; the proxy loses to RIA | Do not claim algorithmic novelty or superiority |
| The absolute quality target is robustly met | Not supported; only 1/3 seeds passes per split | Preserve the 10% gate |
| End-to-end 1.2× speedup is achieved | Not supported; no hardware execution measurement | Decode bound including the head is only 1.12938× even before other costs |

The next software question should be tested before buying compute: does the operator-role effect recur in a second small pretrained model, and does measuring FC1 activation-gate changes or downstream sensitivity predict damage better than unweighted local NMSE? These are prospective hypotheses, not explanations already established by the current observations. Any new allocation policy should be developed on validation/calibration data with a new declared protocol; this test set must not become an iterative tuning target disguised as fresh confirmation.

The paper-scale decision then needs at least one modern larger model, broader evaluation tasks, stronger official structured/permutation comparators, and more than one vision checkpoint pair. Exact per-row LS and full RIA assignment scale poorly enough that a timed small layer/profile should precede a large GPU reservation. There is no present memory-based reason to rent a GPU for finishing this pilot. A later 7B/8B stage needs a concrete memory plan, trial duration and spending cap discussed with the user before rental; no cost quote or paid allocation has been committed.

The professor discussion can now be specific: whether the target is an FC2-focused operating region, which arithmetic precision and inherited MX input network are intended, and which area/clock/bandwidth constraints define a fair comparison with physically sliced channels. Access to an existing RTL design or its execution contract may be more decisive than renting a larger GPU. The present pilot supplies evidence for those decisions; it does not establish publication readiness.
