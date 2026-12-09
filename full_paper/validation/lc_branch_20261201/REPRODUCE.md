# Reproducing the imported-LC supplement

The immutable upstream commit is
[`ab9e53acb92c9a2ee0cc478dafa9692283e51853`](https://github.com/TerrySu1016/CS2420-Computing-at-scale/tree/ab9e53acb92c9a2ee0cc478dafa9692283e51853).
The source branch has no merge base with the current checkout. Its 15 added
files were imported individually, preserving the current research. The
byte-for-byte archive and import hashes are in [upstream](upstream/) and
[upstream.json](upstream.json). No Git history was rewritten.

## Numerical replay from saved data

From the repository root with the existing validation environment:

```text
python validation/lc_branch_20261201/summarize.py
python validation/lc_branch_20261201/summarize_tasks.py
python validation/lc_branch_20261201/audit.py
python validation/lc_branch_20261201/build_paper.py
```

The first three commands replay raw losses, task outcomes, paired bootstrap
intervals, source identities, complete experiment coverage and hardware
receipts. They do not rerun model inference or synthesize a chip. Paper building
requires a working LaTeX installation. It creates a separate paper edition
and leaves the original completed paper intact. Inspect the rendered PDF
after building; successful TeX compilation alone is insufficient layout QA.

## Rerunning a fit

```text
python validation/lc_branch_20261201/run.py --model 125m --seed 0 --rho .75 --c-method grid --points 41 --output NEW_OUTPUT
```

Use a new output directory. The frozen runner reuses the existing verified
125M historical moments, or the specified larger-model `--preparation-root`.
The cloud source archive pins checkpoint revisions, calibration/evaluation
token files, original pair partitions and sensitivity metadata. Exact cached
moments and encoded endpoint payloads are preserved separately; source records
contain their SHA256 identities. Recomputing calibration on another device
is a new preparation and must not silently be claimed bit-identical.

The two evaluations of each fit are separately stored:

* `original_dense_validation` / `original_dense_c4_heldout`: original branch
  convention, independently rounded dense effective weights.
* `validation` / `c4_heldout`: physically encoded FP16 coefficients, scales,
  and rounded pre-add streams. This is the primary quality readout.

All configurations use the unmodified [core algorithm](../../ccpack/lc.py).
No retraining, LoRA, gradient update, fallback, or held-out tuning is added.
An A100 is useful for FP64 constrained fitting; GPU software time is not a
systolic-array performance measurement.

For a new workspace, the deployed source/input bundle is preserved at
`.cache/lc-branch-20261201/source.tar.gz` in the release and at
`gs://fcsn-report-cc-research-20261121/inputs/lc-branch-20261201/source.tar.gz`.
Extract it into a new directory, rather than overwriting a populated checkout.
It contains the frozen token inputs and the scientific source used at launch.
The GPU environment inventory is stored in each worker's result directory.
Download the pinned public checkpoint with the included `cloud_assets.py`
script; exact cached moments require the project's private preparation data.
For a fresh preparation, follow the earlier reference guide and treat the
new moments as a separate replication rather than an identical replay.

## Hardware replay

The branch uses the same variable-scale LC architecture as the completed
hardware study. Six real weight patches and dense held-out C4 activation
patches are frozen with hashes. Vectors are produced by the independent
integer FP16-scale/add and FP32-FMA oracle. Under Linux/WSL with Verilator:

```text
python3 validation/lc_branch_20261201/replay_array.py
python3 validation/lc_branch_20261201/replay_array.py --physical
```

Both commands consume the frozen vectors. They check RTL or the existing
placed/global-route-optimized netlists, respectively. Netlist replay has
zero cell delays; it is not SDF simulation. No new synthesis or physical-design
result is inferred from it. The prior physical cost and bandwidth models
remain applicable because the architecture and source hashes are unchanged.
Learned-scale LC pays one shared multiply and two add/subtracts per pair/token;
the fixed-scale variant has a different hardware cost and stays separately
labeled throughout the paper.

## Storage and cloud execution

* New outputs: [results](../results/lc_branch_20261201/).
* Exact cloud runs: `gs://fcsn-report-cc-research-20261121/runs/lc-branch-20261201-small/output/`
  and the corresponding `lc-branch-20261201-large/output/` prefix.
  The three seed-2 jobs also retain their original records under the
  `lc-branch-20261201-seed2/output/` prefix; the large queue imports those exact
  records after checking their configuration and encoded payload SHA256.
* Each endpoint JSON identifies its encoded payload by SHA256. Payloads are
  uploaded before a completed record is published. The release contains raw
  loss/task evidence and source, rather than redistributing pretrained weights.
* Large local payloads use the existing results-path junction to C: because
  D: has little free space. This does not change the scientific file identities.
* Workers have disjoint queues, four-hour host stop guards, per-job timeouts,
  and backup followed by shutdown. Startup does not resume an older campaign.

The final payload index records GCS object generations and checksums. It
distinguishes object availability from independently checked payload content;
only the locally retained task/hardware endpoints are downloaded and hashed
again. The archive verifier independently reconstructs all 136 PPL values and
the numerical report from saved loss records without running a GPU.

The original reference release remains useful for the full earlier hardware
and method history. Its SHA256 is
`51b29ae651e1223178e98f75d92c6ab1a370d7b21946584e0c733583eee14ac2`.
