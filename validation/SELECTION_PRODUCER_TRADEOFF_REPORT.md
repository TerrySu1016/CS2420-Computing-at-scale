# Better survivor selection can remove producer-compaction opportunities

This is a read-only audit of four already evaluated endpoints, not a new
quality experiment. Saved endpoint and parent-ledger hashes were checked.
For every FFN down projection, count an input as used if any output row's
declared support selects it. An input unused by every row allows the matching
up-projection output to be removed using the existing support-compaction pass.

| Model / nominal retention / development seed | Survivor method | Unused FFN producers | Removable FC1 128-by-128 tiles |
|---|---|---:|---:|
| OPT-125M / 0.75 / 0 | Activation-weight score + LS | 2,320 | 96 |
| OPT-125M / 0.75 / 0 | Batch OBS exchanges + LS | 1 | 0 |
| OPT-350M / 0.90 / 0 | Activation-weight score + LS | 3 | 0 |
| OPT-350M / 0.90 / 0 | Batch OBS exchanges + LS | 0 | 0 |

The 125M batch endpoint improves the previously reported PPL while almost
eliminating this extra structural saving. Its nominal number of packed
columns is unchanged. Thus a quality improvement does not automatically
improve executable cost. The 350M example has almost no such opportunity to
begin with. These are single-seed examples, not a causal model-size trend.

## A possible explanation, with an explicit limit

The activation-weight score is zero for a calibration feature whose second
moment is exactly zero. In contrast, for a positive semidefinite moment matrix
`H` with `H[j,j]=0`, the entire row/column `j` is zero. Adding an anchored ridge
`lambda I` gives an inverse-diagonal OBS score proportional to
`lambda * weight[j]^2` for that feature. Preserving the original coefficient
then has value in the anchored objective even though the calibration samples
never exercise it. The two rules can therefore choose different survivors
without either solver violating its stated objective.

This explanation follows from the objectives; it has not been isolated by a
new full-model ablation. Earlier compression may activate a feature that was
zero along the pristine dense trajectory. A calibration-zero feature is not
proved globally dead at inference.

The official [SparseGPT implementation](vendor/sparsegpt/sparsegpt.py) handles
zero-diagonal features explicitly before damping. Our grouped support study
is an adaptation with its own anchored objective, not an exact reproduction
of that selection algorithm. The earlier official SparseGPT validation is a
separate experiment. Any future zero-feature ablation must declare this
distinction and apply equivalent cleanup rules to the structural controls.

## Consequence for the paper

Report both nominal packed slots and executable producer work. Charge the
input service implied by the deployed support. The new moderate-budget cost
audit reports saved and support-cleaned variants without changing a weight
or making an activation-threshold assumption. This interaction is useful
analysis, not established algorithmic novelty or an accelerator win.

- [Raw audit](results/selection_unused_producers.json)
- [Earlier endpoint quality results](CHEAP_SELECTION_REPORT.md)
- [Exact support-compaction implementation](../ccpack/producer_compaction.py)
- [New moderate-budget cost protocol](OPT125_MODERATE_COST_PROTOCOL.md)
