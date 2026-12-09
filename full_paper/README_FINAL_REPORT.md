# Team 5: One-Shot Linear-Combination Column Combining

**Course final report, December 2026.** Authors: Terry Su, Simon Kang, Kyle Wang,
and Mark Hu. The submission report is an IEEE US Letter, two-column document:
three main pages, one reference page, and two supplementary pages.

This README is also installed as `README.md` at the root of the submission ZIP.
All commands below run from the extracted ZIP root. The ZIP is a self-contained
source/data release; public pretrained weights and large fitted checkpoints are
not bundled. A GPU is unnecessary to inspect results or regenerate the figures.

## Start here

- [Submission PDF](output/pdf/Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu.pdf)
- [IEEE LaTeX source](paper/final_report_20261203/main.tex)
- [Supplement source](paper/final_report_20261203/supplement.tex)
- [Headline data audit](paper/final_report_20261203/data_audit.json)
- [Report format audit](paper/final_report_20261203/format_audit.json)
- [Reference experiment report](validation/results/lc_20261201/REPORT.md)
- [Hardware report](validation/results/lc_20261201/HARDWARE_REPORT.md)
- [Activation-normalized replication](validation/results/lc_branch_20261201/REPORT.md)

The headline representation is four-stream LC: each paired cell selects
`x_a`, `x_b`, `x_a + c*x_b`, or `x_a - c*x_b` and stores one coefficient.
Least-squares compensation is performed once from calibration inputs; there
is no gradient-based recovery. Fixed `c=1` removes the shared multiplier.
The main quality results and fixed-scale hardware numbers refer to that
specific variant and are not interchangeable with the learned-scale costs.

## 1. Verify the package (Python standard library only)

The ZIP has a SHA-256 manifest for every included payload. Verify before
regenerating files, because rebuilding figures or a PDF changes their hashes.

```bash
python paper/final_report_20261203/verify_release.py --extracted .
```

Alternatively, point `--zip` at the original submission ZIP. Its historical
LC and branch manifests are retained; duplicate entries were checked to be
byte-identical before merging. `FINAL_REPORT_MANIFEST.json` covers the complete
submission, including the new course report. This check does not run a model.

## 2. Replay headline measurements and figures (CPU, no cloud account)

Python 3.10--3.12 is recommended. Create/activate a virtual environment using
your platform's usual commands, then install these lightweight dependencies:

```bash
python -m pip install numpy==1.26.4 matplotlib==3.8.4 pypdf
python paper/final_report_20261203/make_figures.py
```

The script recomputes 60 headline corpus PPL values from raw per-window losses
for 30 dense/CC/LC/fixed-LC endpoints, checks the nine-run pass counts and the
hardware headline against measured counters, and regenerates the three vector
figures and the full PPL table. The audit records the source file hashes.

## 3. Build the course report

Install TeX Live or MiKTeX with `IEEEtran`, `balance`, `booktabs`, and standard
LaTeX packages. `pdflatex` and `bibtex` must be on PATH. Then run:

```bash
python paper/final_report_20261203/build.py
```

This builds the PDF, checks US Letter dimensions, a <=150-word abstract,
exactly three pages before references, all required report sections, and no
undefined references or overfull boxes. The finished file is written to
`output/pdf/Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu.pdf`.
The checked abstract contains 130 whitespace-separated words after TeX cleanup.
Visual review of the delivered PDF was performed separately after rendering.

For Overleaf, upload the extracted project, select
`paper/final_report_20261203/main.tex` as the main document, and use pdfLaTeX.
The report is frozen independently of the earlier long manuscripts.

## 4. Reproduce model fits (GPU recommended)

The complete [reproduction guide](paper/lc_20261201/REPRODUCE.md) records the
environment, pinned checkpoint downloader, token provenance, model paths,
budgets, task evaluation, and hardware commands. NVIDIA A100 was used for the
larger preparations. Start with OPT-125M rather than launching the entire study.

```bash
python -m pip install torch==2.3.1 --index-url https://download.pytorch.org/whl/cu121
python -m pip install transformers==4.42.3 numpy==1.26.4 scipy==1.13.1 pandas==2.2.2 pyarrow==16.1.0 matplotlib==3.8.4 huggingface-hub==0.23.4 safetensors==0.4.3 pytest==7.4.4
python validation/lc_20261201/cloud_assets.py --model 125m
python validation/lc_20261201/run.py --model 125m --method dense --rho 1 --seed 0 --output validation/results/lc_reproduction
python validation/lc_20261201/run.py --model 125m --method cc --rho .75 --seed 0 --fresh-moments --output validation/results/lc_reproduction
python validation/lc_20261201/run.py --model 125m --method lc --rho .75 --seed 0 --points 41 --fresh-moments --output validation/results/lc_reproduction
python validation/lc_20261201/run.py --model 125m --method lc --rho .75 --seed 0 --points 1 --fresh-moments --output validation/results/lc_reproduction
```

`--points 1` means fixed `c=1`; `--method cc_axis` selects the stronger axis-only
control. Repeat calibration seeds 0, 1, and 2 with the same group/preparation
inputs for paired comparisons. `--model 350m` and `--model 1.3b` select the
larger models after downloading their pinned checkpoints. On Windows, if
directory symlinks are unavailable, set `LC_MODEL_125M`, `LC_MODEL_350M`, or
`LC_MODEL_1_3B` to the corresponding downloaded snapshot directory.

Use a new output directory: completed endpoints are intentionally skipped.
Do not modify historical result records to create a new run. Recomputed
moments can differ in floating-point rounding; a fresh fit is a protocol
reproduction, not necessarily a bitwise replay of saved logits.

## 5. Method and hardware entry points

- [Reference LC implementation](ccpack/linear_combination.py)
- [Stronger axis-only control](ccpack/axis_cc.py)
- [Reference experiment protocol](validation/lc_20261201/PROTOCOL.md)
- [Branch implementation and run scripts](validation/lc_branch_20261201/)
- [Shared LC frontend](hardware/lc_shared_frontend.sv)
- [Connected systolic array](hardware/lc_systolic_tile.sv)
- [Hardware replay/synthesis runners](validation/lc_20261201/)

Hardware reproduction uses Linux/WSL with Verilator, Icarus, Yosys, and
OpenROAD. Exact tool versions and open-library provenance appear in the
hardware report and frozen logs. Open HardFloat/Nangate45 files and their
licenses are included. The historical source/archive manifests preserve
upstream attribution. Full synthesis needs those external tools; the ZIP
also includes recorded netlists and counters for inspection without them.

The scientific unit checks used by the original release can be run with:

```bash
python -m pytest tests/test_linear_combination.py tests/test_lc_pair_batch.py tests/test_lc_fit_reuse.py tests/test_lc_cc_reference.py tests/test_axis_cc.py -q
```

## Interpretation and contents

Quality uses WikiText-2 validation and a document-disjoint C4 development
holdout. The 75% retention budget covers decoder-block linear tiles; unchanged
head/projection costs are charged separately. The 1.31x speedup and 9.37%
area-time saving refer to fixed-scale LC on the 48-PE macro at 128 tokens and
24 original FP16 input words/clock. These are simulated run cycles and
global-route cell-area estimates, not measured chip or GPU speedups.

The release retains the prior detailed manuscripts, protocols, all packaged
raw results (including unfavorable controls), frozen token tensors,
group/sensitivity templates, source snapshots, and hardware evidence. It
excludes cloud credentials, pretrained model weights, large fitted binaries,
reusable dense-moment caches, and build executables. The README and code do
not provision a VM or spend cloud credits automatically.
