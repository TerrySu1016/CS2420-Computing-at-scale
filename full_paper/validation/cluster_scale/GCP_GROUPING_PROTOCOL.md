# GCP grouping screen: frozen development protocol (2026-11-21)

This is a separate experiment from the Harvard scale campaign. No publication
result is asserted by this protocol or by successful infrastructure tests.

## Nonduplication and scope

The Harvard campaign reserves `channel_obs_ls`, `pair_ria_ls`, `chain_ria_ls`
and `contiguous_nm_ls` on catalog models 0, 4, 1 and 5 at seed 11. GCP runs
four **new** method IDs, without repeating those full endpoints. A dense
reference is shared within each GCP model batch and is needed for paired
evaluation. Small runtime smokes are labeled and cannot pass scientific gates.

Start with OPT-125M and Qwen2.5-0.5B. Only FFN output projections are compressed,
uniformly to three retained weights in every group of four inputs, with one
anchored LS fit per row. Dense calibration, ridge (0.01 mean covariance
diagonal), FP32 fitting, FP16 endpoints and singleton OBS support selection are
identical for every method. Producers, attention, embeddings and vocabulary
heads stay dense. Total linear MAC reporting includes the vocabulary head;
the reference dense GEMMs do not demonstrate hardware speedup.

## Four endpoints

1. `nm_wanda_lsa_ls`: direct 3:4 coordinate assignment on Wanda scores.
2. `nm_ria_lsa_ls`: same search with normalized RIA scores and activation
   exponent 0.5 (covariance diagonal exponent 0.25).
3. `nm_obs_lsa_ls`: same search using singleton conditional deletion scores
   `W^2 / diag((H + ridge I)^-1)`.
4. `nm_obs_tile128_lsa_ls`: endpoint 3 with each group restricted to an original
   contiguous 128-input band.

For scores S, minimize `sum_rows,sum_groups min_{input in group} S` by one
coordinate assignment sweep over all four slots. Initialize with alternating
ascending/descending score quantiles. Record every objective and reject a
numerically worsening assignment. Fit the resulting fixed support once.
No gradient updates, recovery training, post-LS support refinement, or evaluation
feedback is allowed. The singleton OBS objective does not equal joint LS error;
the final held-out evaluation, not that surrogate, determines success.

These are controlled adaptations of established ingredients, **not claimed new
algorithms**. [RIA's official implementation](https://github.com/biomedical-cybernetics/Relative-importance-and-activation-pruning/blob/7bc55b06924659ea977f7804b773ce3ef0d55c2f/lib/prune.py)
already uses assignment and multiple scoring criteria. Its [author preprint,
Appendices E/G](https://www.preprints.org/manuscript/202310.1487) discusses
reconstruction and restricted permutation search. This common-harness control
uses the same additive assignment objective for 3:4, but the shared OBS mask
selection and LS protocol differ from the authors' complete pipeline. Do not
label it an official reproduction. Pool--Yu, PermLLM, VENOM, Thanos and HSP remain
necessary novelty comparisons before a method claim.

Original input-index spans are a **proxy**, not routed wirelength or circuit
area. Reordering the producer and mapping onto tiles can change physical costs.
Any later hardware claim must use the saved masks, weights and groups in an
actual execution/physical model and include metadata and input delivery.

## Data, gate and scale-up

Use the existing pinned model revisions and data manifest. Seed 11 selects
128 C4 calibration sequences of 2048 tokens. Evaluate all non-overlapping
WikiText validation windows and 64 disjoint C4 development documents. Both
datasets are development data, not untouched confirmation. Save per-window NLL,
token hashes, source hashes, endpoints, failures and all negative results.

Promotion is decided **before** any medium-model run. A candidate must, on
**both** small models and **both** datasets:

- stay within 10% relative PPL of the paired dense reference;
- improve mean NLL by at least 0.002 nats/token against **each** of the two
  optimized permutation controls;
- have an upper paired descriptive 95% bootstrap difference below zero.

Use 2000 fixed-seed bootstrap samples; circular 8-window blocks for WikiText
and individual documents for C4. These are screening intervals, not corrected
confirmatory significance claims. All candidates/comparisons are reported.
No passing candidate means no automatic scale-up. A locality candidate that
misses this gate can only be revisited via a separately declared hardware
non-inferiority study, not by moving this quality threshold after seeing data.

Passing candidates and both controls may advance to OPT-1.3B and Qwen2.5-1.5B
if at least 40 minutes remain before beginning the next model. Larger models
(2.7/3/6.7/7B) require a later bounded run after this evidence is reviewed.
Model-size trends are within-family changes in excess NLL/relative PPL, not
raw cross-family PPL comparisons. Multiple calibration seeds and fresh final
confirmation data are required for a paper's main result.

## Resource and failure contract

One on-demand A100 80GB, project `fcsn-report`, hard four-hour STOP, plus guest
shutdown after completion/error. No Spot, no extra GPUs, no unbounded retry.
The first run is about $20 using the user's approximate $5/h estimate, plus
storage/network charges; credits and actual SKU prices are not verified here.
Use a private research bucket and dedicated bucket-scoped service account.
Save on persistent boot disk, back up every minute, retain results on stopping.
A2 Ultra automatically includes local SSD: it may be discarded on timed stop;
this campaign never writes research data there. Preserve negative, failed and
partial runs; never overwrite an attempt directory or promote a smoke result.
