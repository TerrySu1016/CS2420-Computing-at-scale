# Reproducing the December 1 LC study

This directory contains the new English LC manuscript. Earlier CC papers,
slides, results and experiment directories remain unchanged.

## Evidence map

| Question | Evidence and analysis |
|---|---|
| Does LC preserve language-model quality without retraining? | [Raw endpoint index](../../validation/results/lc_20261201/endpoints.csv), [paired PPL analysis](../../validation/results/lc_20261201/summary.json) |
| Is the gain more than a better axis-selection score? | [CC-axis control](../../validation/results/lc_20261201/AXIS_CONTROL.md) |
| Is a learned scale needed? | [Fixed-scale, search and work analysis](../../validation/results/lc_20261201/supplement.json) |
| Does quality extend to downstream tasks? | [Task report](../../validation/results/lc_20261201/downstream/REPORT.md), [raw per-item records](../../validation/results/lc_20261201/downstream/) |
| Can the format execute on a systolic array? | [RTL and mapped replay](../../validation/results/lc_20261201/array_mapped/result.json) |
| When does the compute macro save cycles and area-time? | [Hardware report](../../validation/results/lc_20261201/HARDWARE_REPORT.md), [bandwidth counters](../../validation/results/lc_20261201/bandwidth_area_time.csv) |
| Which planned measurements actually finished? | [Completion audit](../../validation/results/lc_20261201/completion.json) |
| Which settings were chosen before seeing results? | [Protocol and declared amendments](../../validation/lc_20261201/PROTOCOL.md) |

## Environment

Run commands from the repository root. Compression used PyTorch 2.3.1+cu121,
Transformers 4.42.3, NumPy 1.26.4, SciPy 1.13.1, pandas 2.2.2 and
Hugging Face Hub 0.23.4. Local Python was 3.12.4; the cloud software inventory
is preserved separately. GPU fits disable TF32 and use FP32 solves, FP16
coefficients, and explicit FP16 scale/pre-add rounding. No gradient updates
are performed. Start with batch-rows 8; do not interpret concurrent or reused
fit wall times as isolated compression benchmarks.

```bash
python -m venv .venv-lc
# Activate .venv-lc using the command appropriate to your shell.
python -m pip install torch==2.3.1 --index-url https://download.pytorch.org/whl/cu121
python -m pip install transformers==4.42.3 numpy==1.26.4 scipy==1.13.1 \
  pandas==2.2.2 pyarrow==16.1.0 matplotlib==3.8.4 \
  huggingface-hub==0.23.4 safetensors==0.4.3 pytest==7.4.4
```

The package contains the frozen token tensors and their document provenance,
the WikiText-2 validation input, group/sensitivity templates, raw measurements,
and scientific source. Public pretrained model weights are fetched separately:

```bash
python validation/lc_20261201/cloud_assets.py --model 125m
python validation/lc_20261201/cloud_assets.py --model 350m
python validation/lc_20261201/cloud_assets.py --model 1.3b
```

That script pins each checkpoint revision. On Windows it requires permission
to create a directory symlink; alternatively set `LC_MODEL_125M`,
`LC_MODEL_350M`, or `LC_MODEL_1_3B` to the downloaded snapshot directory.
The calibration tokens use the shared OPT vocabulary. Quality evaluation
uses all 122 complete 2048-token WikiText-2 **validation** windows and 64
document-disjoint sequences from a pinned C4 training shard. This is a
development holdout, not the official C4 validation benchmark.

## Fit an endpoint

Use a new output directory to fit anew: the runner deliberately skips an
already completed endpoint. Always fit the paired CC control and LC with
the same preparation directory, seed and tile budget.

```bash
python validation/lc_20261201/run.py --model 125m --method dense \
  --rho 1 --seed 0 --output validation/results/lc_reproduction
python validation/lc_20261201/run.py --model 125m --method cc \
  --rho .75 --seed 0 --fresh-moments --output validation/results/lc_reproduction
python validation/lc_20261201/run.py --model 125m --method lc \
  --rho .75 --seed 0 --points 41 --fresh-moments --output validation/results/lc_reproduction
python validation/lc_20261201/run.py --model 125m --method cc_axis \
  --rho .75 --seed 0 --fresh-moments --output validation/results/lc_reproduction
python validation/lc_20261201/run.py --model 125m --method lc \
  --rho .75 --seed 0 --points 1 --fresh-moments --output validation/results/lc_reproduction
```

Repeat seeds 0, 1 and 2, models 125m/350m/1.3b, and the budgets in the
[protocol](../../validation/lc_20261201/PROTOCOL.md). `--points 1` fixes c=1;
`--refined --points 41` enables the bounded refinement control. The exact
joint LS routine is [linear_combination.py](../../ccpack/linear_combination.py).
The stronger two-axis control is [axis_cc.py](../../ccpack/axis_cc.py).

Recollecting dense moments on a different device can change floating-point
rounding. Exact replay uses the archived moment/payload hashes and the
corresponding saved preparation. Fresh preparation is a protocol reproduction,
not a claim of bit-identical historical losses. GPU memory requirements are
higher for collecting all dense moments than for fitting a prepared layer;
the full 1.3B preparation was run on an A100 40GB.

## Replay the data and rebuild the paper

These commands do not run model inference or rent a GPU:

```bash
python validation/lc_20261201/summarize.py
python validation/lc_20261201/report_extras.py
python validation/lc_20261201/summarize_axes.py
python validation/lc_20261201/summarize_tasks.py
python validation/lc_20261201/hardware_report.py
python validation/lc_20261201/audit.py
python validation/lc_20261201/finalize_text.py
```

PPL is recalculated from every saved window NLL. PIQA and ARC-Easy scores
are recalculated from per-item correctness; paired intervals align document,
prompt and target identities. The statistical seed is fixed to 24201201.
The generated tables and figures are inputs to [paper.tex](paper.tex).
On the original Windows environment, [build.ps1](build.ps1) runs this analysis
and pdflatex/bibtex. Elsewhere, run analysis with the active Python environment,
then run pdflatex, bibtex and pdflatex twice from this paper directory.

The complete release is independently unpacked and its file hashes, raw-loss
analysis, task analysis, hardware analysis and completion audit are replayed
without model inference. The adjacent release verification receipt records
the result. A GPU is needed only to fit or evaluate model endpoints anew.

```bash
python -m pytest tests/test_linear_combination.py tests/test_lc_pair_batch.py \
  tests/test_lc_fit_reuse.py tests/test_lc_cc_reference.py tests/test_axis_cc.py -q
```

## Downstream inference

The study uses lm-eval 0.4.4 (revision
543617fef9ba885e87f8db8930fbbff1d4e2ca49), datasets 2.20.0 and peft 0.11.1.
Exact task YAML files and pinned dataset revisions are verified by
[prepare_lmeval_tasks.py](../../validation/prepare_lmeval_tasks.py).
Use the separate task environment to avoid dependency changes in the
compression environment. The full task output JSON includes sample hashes,
likelihood responses, metrics and endpoint SHA256 values.

The original [downstream.py](../../validation/lc_20261201/downstream.py)
contains execution coordination and private-project endpoint retrieval for
this run. To reproduce independently, place freshly fitted seed-0 endpoints
under the normal LC output directory, prepare the pinned datasets with
`HF_DATASETS_OFFLINE=0 HF_HUB_OFFLINE=0`, and invoke its `job(model, method,
points)` entry point in the task environment with TF32 disabled. The default
orchestrator should only be used with its documented local campaign state.
No cloud credential or SSH key is included in the release.

## Hardware reproduction

The hardware is **synthesizable RTL and simulation**, not a rented physical
systolic-array board. GPU time is used only for model fitting and quality.
The CPU flow uses Yosys 0.33, OpenROAD 26Q2-1164-g08f67ee5ec, Verilator 5.020,
Icarus 12, Berkeley HardFloat, and the Nangate45 typical library. The package
preserves RTL, stimulus, oracle, netlist hashes, synthesis scripts/logs,
physical metrics and tool identities. Open-source IP retains its licenses.

From Linux/WSL with those tools installed:

```bash
python validation/lc_20261201/run_hardware.py
python validation/lc_20261201/run_array.py
python validation/lc_20261201/array_physical.py
python validation/lc_20261201/array_mapped.py
python validation/lc_20261201/array_postphysical.py
python validation/lc_20261201/bandwidth_replay.py
python validation/lc_20261201/column_cost.py
```

Allow substantial CPU time for the 128-row no-CTS routing cases. The current
column runner allows three hours per subprocess, configurable through
`LC_HW_TIMEOUT_SECONDS`. The original executed runner is preserved under
the column-cost execution-source snapshot; only this timeout was lengthened
for future reproductions, without changing the physical estimator.

Preserved vector files are sufficient for replay without model downloads.
To regenerate vectors, use the original dense checkpoint and the identified
saved endpoint payloads, then run `array_vectors.py` and
`bandwidth_vectors.py`. Mapped-netlist replay is zero delay; timing is a
separate ideal-clock global-route estimate, without CTS or silicon signoff.
The 4x12 macro contains no external SRAM/DRAM controller. The matched input
bandwidth sweep charges original activation words each clock and assumes a
conflict-free feeder. Do not relabel its cycle counts as GPU or end-to-end
Transformer latency.

The 128-row sweep uses a common 1742-um floorplan. The two LC physical flows
were moved to a finite CPU-only C3 VM to avoid local memory pressure; its
OpenROAD executable, complete dynamic-library closure, Tcl scripts, mapped
netlists and technology inputs were copied byte-for-byte. The runtime manifest
and per-flow receipts document this execution amendment. Dense and ordinary CC
continued locally. Relocation of the dense output directory left only a prefix
of its stdout log; its zero exit status, final netlist, metrics and placed/routed
database are independently recorded. Bulky physical databases are retained on
the local and stopped cloud disks rather than included in the portable release.
The long-running cloud flows are preserved across a memory-resident VM
suspend/resume and a finite timeout-monitor extension. Process identities and
exit statuses are recorded; neither physical design is restarted or retuned.

## Integrity and retained artifacts

Every release file has a SHA256 entry in the package manifest. Model endpoint
JSONs also identify calibration tokens, held-out tokens, source versions,
moment preparation, allocation and encoded payloads. The archive excludes
model weights, moment caches, credentials and bulky executable build trees.
Large saved endpoint payloads and cloud moment caches remain in the project's
GCS run archive; local payloads remain in the workspace. The accompanying
payload index distinguishes local availability from remote backing objects.

The [source index](../../validation/results/lc_20261201/sources/index.json)
reports which exact historical execution snapshots are available. A hash
without recovered bytes is explicitly marked unavailable; the numerical
optimizer, current runner, frozen protocol and all result settings are
included. A cross-budget fit is reused only after provenance, shape, mask,
grouping and payload checks; a CPU/CUDA regression test verifies that matched
CC-fit reuse leaves LC coefficients and objectives bit-identical.

## Relationship to earlier project material

The November 23 slides defined the four candidate streams but did not provide
the exact shared-scale range, objective, damping or implementation. This study
supplies an explicit reference protocol. Its OPT measurements are newly audited
results; they do not reproduce unavailable GPT-2 code from those slides. The
slides' 3,456-to-2,736 tile reduction is 20.83%, and is not used as a 25%
headline. Current denominators come from the evaluated OPT model shapes.

An earlier 48-PE conventional-CC experiment reduced array-run cycles by 25%
but total cycles by 2.90% for its 32-token workload, or 0.33% against a stronger
dense setup control. The original November 24 report and data are preserved.
That experiment used a different format, feeder and setup protocol, so it is
not an LC speed measurement and is not pooled with this study. The current
paper retains its own full configuration trace, stronger CC-axis control,
metadata costs and bandwidth-limited cases. The historical notes live here
to keep the manuscript focused on the actual method and matched evidence.
