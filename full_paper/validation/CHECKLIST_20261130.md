# Team Experiment Checklist Audit

The existing CC studies cover multiple seeds, model sizes, budget levels and a concrete systolic implementation. The supplied team slides now define LC as Linear-Combination Column Combining: each cell selects x_a, x_b, x_a+c*x_b or x_a-c*x_b, followed by a constrained LS weight refit. The exact team implementation and c-search settings remain unresolved. Related fixed-c and restricted shared-c code already exists; it must not be counted as the same experiment.

## LC definition from the supplied slides

Pages 3 and 4 specify row-dependent four-stream selection, one packed weight per cell, and an offline constrained LS refit on 128 calibration sequences. The coefficient c controls the input mixture; LS refits the stored weight. The slides do not specify the sharing granularity, search interval or objective for c.

[The existing four-stream forward reference](../ccpack/coded_linear.py) covers c=1. [The shared-shift implementation](../ccpack/shared_shift_codes.py) supports c in {0.25, 0.5, 1, 2, 4} per pair with restricted grouping. These are reusable components, not a reproduction of the slides' GPT-2 results. The [slide review](results/checklist_20261130/lc_slide_definition.json) records the source hash and remaining settings.

Page 3 reports 3,456 to 2,736 tiles, which is a 20.83% reduction. Its separate 75% tile-work / 25% MAC-saving wording needs a clarified denominator or corrected counts. A 4:1 selector area estimate alone also does not include producing and delivering the two mixed streams.

## Checklist

| Request | Current coverage | Remaining work |
|---|---|---|
| OPT-125M LC versus CC at 75%, three seeds | CC seeds 0/1/2 at a 75% block-tile budget; compensated channel controls also exist. | LC source and three LC endpoints; verify intended 75% scope before reuse. |
| c grids 11/21/41/81 versus a refined search, OPT-125M 75%, seed 0 | No identifiable c-search experiment. | Domain/sharing granularity of c, exact search objective and five matched search endpoints. |
| OPT-350M LC versus CC at 75%, three seeds for report | CC seeds 0/1/2 completed; seeds 1/2 were added in this completion. | LC integration and three LC endpoints; align budget/scope to LC. |
| OPT-1.3B evaluation | Completed CC/channel fresh-C4 comparison on seeds 23/37 at 75% FC2 retention. | LC and common-scope size comparison; FC2-only 75% is not 75% of block tiles. |
| Compare different tile usage reductions | OPT-125M 13 retained-budget levels with three seeds; OPT-350M 75/85/87.5/90% CC points. | LC budget curve under an explicitly matched tile and whole-linear denominator. |
| Concrete cost analysis using the correct hardware | 72 paired 48-PE systolic workloads with RTL, mapped and physical estimates; full cost components retained. | LC-specific mixed-stream arithmetic, c storage, input delivery and mapping. |

## CC at the 75 percent block tile budget

These are the existing sensitivity-allocated partial-pair CC protocol, with anchored LS and no gradient recovery. The +10% gate applies separately to both datasets for every seed. The C4 sample is the existing development holdout. This table is ready to join with LC only after its scope, tokens and retention definition match.

| Model | Seed | WT PPL | WT increase | C4 PPL | C4 increase | Both within +10% | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| OPT-125M | 0 | 35.6516 | +23.78% | 27.0022 | +16.04% | False | [Existing record](results/phase4_curves.jsonl) |
| OPT-125M | 1 | 35.6952 | +23.93% | 27.1058 | +16.49% | False | [Existing record](results/phase4_curves.jsonl) |
| OPT-125M | 2 | 35.7535 | +24.13% | 26.9023 | +15.61% | False | [Existing record](results/phase4_curves.jsonl) |
| OPT-350M | 0 | 29.7286 | +30.46% | 23.9185 | +21.71% | False | [Existing record](results/opt350_phase4.jsonl) |
| OPT-350M | 1 | 29.6627 | +30.17% | 23.9529 | +21.89% | False | [New completion](results/checklist_20261130/opt350_cc_completion.jsonl) |
| OPT-350M | 2 | 31.1713 | +36.79% | 24.0337 | +22.30% | False | [New completion](results/checklist_20261130/opt350_cc_completion.jsonl) |

## Existing budget curves

Means are over the listed calibration seeds; individual endpoints and pass/fail results remain in the JSON audit. Requested budgets are rounded down to executable 128-by-128 blocks. The language head and embedding projections remain in whole-linear work accounting.

| Model | Requested retention | Actual block tiles | Seeds | Mean WT increase | Mean C4 increase | All three pass |
|---|---:|---:|---|---:|---:|---|
| OPT-125M | 75.000% | 3888 | 0,1,2 | +23.95% | +16.05% | False |
| OPT-125M | 80.000% | 4140 | 0,1,2 | +14.39% | +11.51% | False |
| OPT-125M | 81.000% | 4188 | 0,1,2 | +12.92% | +10.71% | False |
| OPT-125M | 82.000% | 4248 | 0,1,2 | +11.43% | +10.03% | False |
| OPT-125M | 83.000% | 4296 | 0,1,2 | +10.60% | +9.74% | False |
| OPT-125M | 83.333% | 4320 | 0,1,2 | +10.43% | +9.66% | False |
| OPT-125M | 84.000% | 4344 | 0,1,2 | +9.59% | +9.05% | False |
| OPT-125M | 85.000% | 4404 | 0,1,2 | +7.77% | +7.81% | True |
| OPT-125M | 87.500% | 4536 | 0,1,2 | +4.94% | +5.64% | True |
| OPT-125M | 88.000% | 4560 | 0,1,2 | +4.41% | +5.28% | True |
| OPT-125M | 89.000% | 4608 | 0,1,2 | +3.39% | +4.65% | True |
| OPT-125M | 90.000% | 4656 | 0,1,2 | +2.36% | +4.04% | True |
| OPT-125M | 95.000% | 4920 | 0,1,2 | -1.83% | +1.34% | True |
| OPT-350M | 75.000% | 13824 | 0,1,2 | +32.47% | +21.97% | False |
| OPT-350M | 85.000% | 15664 | 0,1,2 | +13.83% | +11.18% | False |
| OPT-350M | 87.500% | 16128 | 0,1,2 | +10.06% | +8.26% | False |
| OPT-350M | 90.000% | 16576 | 0,1,2 | +6.64% | +6.20% | True |

![CC budget curves](results/checklist_20261130/cc_budget_curves.png)

Lines show means and shading shows the minimum-to-maximum range across three calibration seeds, not confidence intervals. The dashed line is the per-dataset +10% gate. This is existing CC evidence, not an LC comparison.

## OPT 1.3B scope and existing result

The [two-seed replication](results/gcp_replication_20261121k/REPORT.md) retains 75% of FC2 only. On fresh C4 documents, CC PPL increases 0.410% and 0.369%; equal-static-work coupled channel controls increase 5.863% and 6.744%. This is completed evidence for one-shot CC, but it is not the all-block 75% budget above and it does not include LC. The same-scope size comparison must be rerun if the team intends 75% of block tiles for all three checkpoints.

At the older 75% block-tile budget, OPT-125M uses 3,888 block tiles plus 2,358 unchanged language-head tiles, versus 5,184 + 2,358 dense tiles: a 17.18% whole-linear tile saving. OPT-350M uses 13,824 + 1,636, versus 18,432 + 1,636: a 22.96% saving. These static tile counts precede input/routing/setup costs and exclude non-linear operators.

## Hardware cost coverage

The [integrated 48-PE experiment](results/buffered_systolic_final_20261124/REPORT.md) provides RTL, mapped-netlist and post-physical functional checks, and Nangate45 global-routing area/timing estimates. All 72 paired workloads and 144 component sums were rechecked. This architecture implements row-dependent CC input selection; it does not yet integrate the LC mixed-stream operation.

| 32 tokens, II=1, no source stalls | Indexed dense | CC |
|---|---:|---:|
| Array-run cycles | 196 | 147 |
| Total cycles | 1864 | 1810 |
| Counter-derived dense control without index installation | 1816 | 1810 |

The array-run reduction is 25%; the integrated reduction is 2.90% against indexed dense and 0.33% against the counter-derived control. The latter is not a separately implemented circuit. Area and timing are implementation estimates, not silicon measurements. For LC, the cost analysis must include its actual arithmetic, coefficient/control storage, input delivery and packing before claiming matched hardware cost.

## Completing the c search and LC comparisons

The [search protocol](results/checklist_20261130/c_search_protocol.json) fixes the requested 11/21/41/81 grids and seed 0. Its remaining inputs are the exact LC implementation/protocol, c search domain, sharing granularity and scope. The refined reference must match the objective; a single local optimizer run does not establish a global optimum. Report calibration objective gap, held-out PPL and synchronized search time as a fraction of the complete compression time. The suggested “within X% and under 0.1%” sentence is a hypothesis, not an existing result.

Once the implementation is supplied: run OPT-125M LC/CC seeds 0/1/2, perform the c comparison, then complete OPT-350M LC/CC seeds 0/1/2, a common-scope OPT-1.3B endpoint and the LC budget curve. Freeze the definition before reusing these CC endpoints. Preserve failures and do not select only the best seed.

## Reproduction and resources

The new [completion runner](checklist_20261130/run_cc_completion.py) verifies cached moments and writes a separate append-only ledger. The [launch record](results/checklist_20261130/launch.json) contains source/cache hashes, logs and per-job time limits. All 48 per-layer moment files for the two new seeds and all nine pinned OPT-350M model/tokenizer files passed hash checks. The local RTX 3060 6 GB supports these 350M completions. Cloud credentials require reauthentication; no new GCP machine was started.

Rebuild this audit with `python validation/checklist_20261130/audit_checklist.py`. The [machine-readable audit](results/checklist_20261130/audit.json) records source hashes, every budget/seed endpoint and outstanding requirements.
