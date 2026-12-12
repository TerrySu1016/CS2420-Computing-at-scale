# CS2420 Team 5: staff reproduction guide

**Our final project:** One-Shot Linear-Combination Column Combining for
Transformer Systolic Arrays. **Team:** Terry Su, Simon Kang, Kyle Wang, and
Mark Hu.

We implement and evaluate post-training linear-combination column combining
with matched quality controls and RTL/physical-design experiments. Our
[course report](full_paper/output/pdf/Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu.pdf)
is the main submission. The [long paper](full_paper/output/pdf/OneShot_LC_Transformer_Paper_Branch_2026-12-01.pdf)
provides additional detail. Third-party models, baseline implementations, and
hardware IP retain the licenses and attribution included with the project.

The repository and [data release](https://github.com/TerrySu1016/CS2420-Computing-at-scale/releases/tag/full-paper-2026-12-09)
are public. The default checks below need no API key, GitHub login, GCP access,
GPU, or rented instance. They do not create cloud resources.

## 1. Get the current code and frozen evidence

Use Python **3.11 or 3.12**, Git, and an internet connection. Allow about 3 GB
of free space for the restored evidence and its downloaded ZIPs, in addition
to the checkout and Python environment. Run all later commands from
`full_paper`, not the outer repository directory.

```bash
git clone --depth 1 https://github.com/TerrySu1016/CS2420-Computing-at-scale.git
cd CS2420-Computing-at-scale/full_paper
python handoff.py verify --code-only
python handoff.py restore
python handoff.py verify
```

Default restoration downloads `evidence-01.zip` and `evidence-02.zip`, about
268 MB combined. Each archive and extracted file is checked against the
SHA-256 manifest. Expected verification: **2,887 Git payload files**, followed
by **3,040 restored evidence files**, with `status: passed`, no missing files,
and no mismatches. The restored evidence occupies about 2.0 GB.

If automatic downloading is slow or interrupted, manually download those two
ZIPs from the release into a separate directory, then run:

```bash
python handoff.py restore --assets-dir /path/to/downloaded/assets
python handoff.py verify
```

Use a Windows path instead where appropriate. Do not manually extract the
ZIPs over edited files: the restore script checks paths and hashes and refuses
to overwrite changed files. A normal GitHub **Download ZIP** does not contain
release attachments. Old December 1/3 ZIP verifiers describe those historical
packages; use `handoff.py` for this current assembled handoff.

## 2. Replay the final report on a CPU

Create a virtual environment:

```bash
python -m venv .venv-staff
```

Activate it with `source .venv-staff/bin/activate` on Linux, or
`.\.venv-staff\Scripts\Activate.ps1` in Windows PowerShell. Then:

```bash
python -m pip install numpy==1.26.4 matplotlib==3.8.4 pypdf
python paper/final_report_20261203/make_figures.py
```

Expected output includes:

```json
{
  "status": "passed",
  "quality_endpoints_replayed": 30,
  "corpus_ppl_values_replayed": 60
}
```

This independently recomputes headline PPL values from saved per-window
losses, checks the reported quality gates and hardware counters, and rebuilds
the three report figures and PPL table. Outputs include
`paper/final_report_20261203/data_audit.json` and its `figures/` directory.
This is a replay of measured evidence, not a new model fit or new inference.
Verify integrity **before** rebuilding: generated figures and audits may have
different bytes after a rebuild.

## 3. Run scientific unit tests

For the CPU tests on Windows/Linux, add these dependencies in the same venv:

```bash
python -m pip install torch==2.3.1 --index-url https://download.pytorch.org/whl/cpu
python -m pip install transformers==4.42.3 scipy==1.13.1 pandas==2.2.2 pyarrow==16.1.0 huggingface-hub==0.23.4 safetensors==0.4.3 pytest==7.4.4
python -m pytest tests/test_linear_combination.py tests/test_lc_pair_batch.py tests/test_lc_fit_reuse.py tests/test_lc_cc_reference.py tests/test_axis_cc.py tests/test_lc_mway.py -q -rs
```

On the checked Python 3.12 / PyTorch 2.3.1 CPU environment, the result was
**14 passed, 5 skipped**. The five skips explicitly require CUDA FP16
arithmetic. They are not evidence that GPU fitting was tested on that machine.
These checks cover reconstruction, allocation, fit reuse, and controls on
small fixtures; they do not reproduce the full experimental campaign.

## 4. What needs additional resources

| Task | Requirements |
| --- | --- |
| Read the report, inspect records, replay figures | Git files plus the two evidence ZIPs; CPU and the lightweight dependencies above |
| Run CPU unit tests | Additional CPU PyTorch/Transformers dependencies above |
| Fit or evaluate models anew | **CUDA-capable NVIDIA GPU required by the current runner**, CUDA PyTorch, and separately downloaded pinned public pretrained checkpoints |
| Replay RTL / resynthesize / rerun physical design | Linux/WSL and the versioned Verilator, Icarus, Yosys, OpenROAD, HardFloat, and Nangate45 setup documented in the reproduction guide |
| Rebuild the report PDF | TeX Live or MiKTeX with IEEEtran and the documented packages; `pdflatex` and `bibtex` on PATH |

For a new GPU experiment, follow the
[reference reproduction guide](full_paper/paper/lc_20261201/REPRODUCE.md), starting
with OPT-125M and a new output directory. Follow its CUDA installation commands
instead of the CPU-only PyTorch command above. Public pretrained weights are
not in the release. The historical phrase "GPU recommended" understates the
current runner's requirement: it explicitly calls CUDA. The full 1.3B moment
preparation originally used an A100 40 GB. This reviewer check did not rerun
GPU fits or hardware synthesis.

To rebuild the course PDF after installing LaTeX:

```bash
python paper/final_report_20261203/build.py
```

This project's hardware results are simulated cycles and physical-design
estimates under stated assumptions, not measured end-to-end GPU or silicon
speedups. The course report explains those limits.

## 5. Data availability and preservation

All nine release ZIPs total about **8.4 GB**, but only the two evidence ZIPs
are needed for the default checks. The three `fitted-payloads-*.zip` and four
`moment-cache-*.zip` archives are optional retained model states and calibration
caches. To restore everything included in the GitHub handoff:

```bash
python handoff.py restore --all-local-data
python handoff.py verify --all-local-data
```

Allow about 11.6 GB for those restored scientific files plus 8.4 GB for the
downloaded archives, the checkout, and the environment. "All local data" means
everything included in this release, not every historical cloud experiment.

Of 104 fitted endpoint objects in the two December 1 indexes, **29 are included
in the GitHub handoff and 75 are not**. The
[availability inventory](full_paper/LOCAL_PAYLOAD_AVAILABILITY.json) records
the private GCS locations and hashes. A December 12 follow-up confirmed that
all 104 GCS objects still had matching sizes and checksum metadata; it did
not download and rehash every payload. Exact reuse of an omitted historical
state requires that separate archive. The saved loss/task/hardware records
needed for the default reviewer checks are already in GitHub.

The research VMs, persistent disks, and old disk snapshot were deleted after
the experiments. The separate GCS result bucket remains. Staff should not
depend on an old VM or on paths on a team member's computer. GCS credentials
are unnecessary for the default checks and must never be put in this repository.

## Verification performed for this guide

The December 11/12 reviewer check used an independent copy of GitHub commit
`dd700a6`, downloaded both evidence archives from GitHub, verified all 3,040
evidence files, passed the CPU tests above, and reproduced all 60 course-report
PPL values. It used an existing Python environment with the recorded package
versions; it was not a fresh dependency-installation certification on every
platform. Subsequent changes to this guide/public downloader leave the frozen
scientific files and their manifests unchanged.
