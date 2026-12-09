# FASRC execution for one-shot Transformer column combining

Documentation checked on 2026-11-21. SSH authentication and acceptance of a
GPU setup job were verified on that date. Job submission alone does not mean
the job has started or that any research result exists.

## Account and login

An account-creation email alone does not establish cluster access. Complete
the [Quick Start](https://docs.rc.fas.harvard.edu/kb/quickstart-guide/): password
setup, FASRC OpenAuth (separate from HarvardKey/Duo), and cluster-access
confirmation. The account holder enters authentication interactively:

```powershell
ssh tsu@login.rc.fas.harvard.edu
```

Do not put passwords, one-time codes or OpenAuth enrollment secrets in files,
commands, environment exports or this repository. SSH authentication from the
current workstation succeeded after account provisioning and fresh OpenAuth
verification.
Open OnDemand requires the FASRC VPN. SSH to the login host is a separate path.

After login, use `bash cluster/fasrc/preflight.sh` to discover associations,
partitions and modules. Visible hardware is not proof of scheduling permission.
Verify the account/group association before selecting an `--account` value.
On this account, `sacctmgr` returned no association rows, but the accepted
setup job's `scontrol show job JOBID` record confirmed `Account=kung_lab`.
An empty accounting query alone therefore does not prove access is absent.
The current login node uses Lmod and lacks `module-query`; the preflight
script falls back to `module -t avail`. Python `3.10.13-fasrc01` and CUDA
`12.4.1-fasrc01` were present in its live module inventory.

## Verified scheduling details

From [GPU computing](https://docs.rc.fas.harvard.edu/kb/gpgpu-computing-on-the-cluster/)
and [Running Jobs](https://docs.rc.fas.harvard.edu/kb/running-jobs/):

- Request a GPU using `--gpus=1`; the process uses its allocated `cuda:0`.
- `gpu_test` provides A100 MIG 3g.20GB slices. The documented job limit is
  two jobs, at most 12 hours, fewer than 8 CPUs and 64 GB host RAM per slice.
  Use it for setup and smoke tests, not a production sweep. Our setup asks
  for 4 CPUs, 32 GB host RAM and one hour.
- `gpu` provides A100 nodes; `gpu_h200` provides H200 nodes. The public
  documented maximum is three days. Confirm actual availability with Slurm.
- An explicit A100 80 GB request is `--gpus=nvidia_a100-sxm4-80gb:1`.
  H200 uses `--gpus=nvidia_h200:1` and has about 140 GB as reported by FASRC.
  The site document's GPU type names must still match live Slurm inventory.
- [SEAS resources](https://docs.rc.fas.harvard.edu/kb/seas-compute-resources/)
  include a heterogeneous `seas_gpu` partition, contingent on affiliation.
- `gpu_requeue` can interrupt jobs. The pilot deliberately disables automatic
  requeue and writes partial records; it does not claim checkpoint/resume support.
- Never compute on login nodes. FASRC also requires GPU software installation
  and CUDA compilation to happen inside a GPU allocation.
- `/n/netscratch` is temporary, not backed up, and subject to 60-day deletion.
  Use the approved group/user directory, keep weights/caches there, and copy
  durable logs/results to approved backed-up storage before that deadline.

## Transfer and environment

The repository is private. Clone it using an already authorized GitHub login,
or transfer a source archive; never embed a GitHub token in a clone URL.
On the workstation an archive can be created with:

```powershell
git archive --format=tar.gz --output=.cache/fasrc-source.tar.gz HEAD
scp .cache/fasrc-source.tar.gz tsu@login.rc.fas.harvard.edu:~/
```

An archive includes committed content only. Use a commit containing this
runbook. On the cluster, choose actual paths/module names discovered above:

```bash
# Replace each example with an approved path/module from live discovery.
export CC_REPO=/absolute/path/to/CS2420-Computing-at-scale
export CC_WORK=/n/netscratch/APPROVED_GROUP/Lab/USER/cc-scale
export FASRC_CUDA_MODULE=CUDA_MODULE_FROM_MODULE_QUERY
export FASRC_PYTHON_MODULE=PYTHON_OR_CONDA_MODULE_FROM_MODULE_QUERY
cd "$CC_REPO"
sbatch --test-only cluster/fasrc/bootstrap.sbatch
sbatch cluster/fasrc/bootstrap.sbatch
```

The Python module must expose Python 3.10 or 3.11 as `python3`; alternatively,
activate a suitable environment first and leave `FASRC_PYTHON_MODULE` unset.
The bootstrap uses the repository's pinned environment, checks dependencies,
and runs a small CUDA/Cholesky probe. It refuses to overwrite an environment.
For individual manual runs, wait for setup to finish. The finite campaign below
can be submitted earlier: Slurm's `afterok` dependency prevents its workloads
from starting before setup succeeds.

## Prepare one model, then run a smoke test

The catalog pins eight public base models to immutable revisions. Model 0 is
OPT-125M; model 4 is Qwen2.5-0.5B. Preparation downloads one model, the pinned
C4 training shard and WikiText validation. GPU installation/download setup
is separate from inference; no dataset test split is opened.

```bash
sbatch -p gpu_test --mem=32G --time=01:00:00 cluster/fasrc/job.sbatch \
  validation/cluster_scale/prepare.py --data-dir "$CC_WORK/data" --model-index 0
# Wait for a successful preparation result, then:
sbatch -p gpu_test --mem=32G --time=01:00:00 cluster/fasrc/job.sbatch \
  validation/cluster_scale/pilot.py --model-index 0 --method pair_ria_ls \
  --width 4 --data-dir "$CC_WORK/data" --output "$CC_WORK/runs/opt125-smoke-001" \
  --smoke --samples 2 --length 128 --max-windows 2
```

Use a fresh output directory for every attempt. Smoke results are execution
checks, not research evidence. Verify both model families with their small
models before scheduling larger models. Submission examples are manual;
there is no background automation or automatic full sweep.

## Development experiment

```bash
sbatch --test-only cluster/fasrc/job.sbatch \
  validation/cluster_scale/pilot.py --model-index 0 --method pair_ria_ls \
  --width 4 --seed 11 --data-dir "$CC_WORK/data" \
  --output "$CC_WORK/runs/opt125-pair-w4-s11-001"
sbatch cluster/fasrc/job.sbatch \
  validation/cluster_scale/pilot.py --model-index 0 --method pair_ria_ls \
  --width 4 --seed 11 --data-dir "$CC_WORK/data" \
  --output "$CC_WORK/runs/opt125-pair-w4-s11-001"
```

Methods: `channel_obs_ls`, `pair_ria_ls`, `chain_ria_ls`, `contiguous_nm_ls`.
Width 4 retains 75%; width 8 retains 87.5% of **FFN output-projection columns**.
Every run evaluates its own unmodified dense reference on exactly the same
tokens before compression. `--save-endpoint` additionally saves modified
weights/masks; default output contains reconstructible provenance and hashes.
For a 7B-class run request an A100 80 GB or H200 initially. This is a conservative
planning request, not measured peak memory or a guarantee of runtime.

```bash
squeue -u "$USER"
sacct -j JOBID --format=JobID,State,Elapsed,MaxRSS,AllocTRES
jobstats JOBID
```

See the [research protocol](../../validation/cluster_scale/PROTOCOL.md) before
interpreting results. GPU availability enables a stronger experiment; it does
not resolve novelty, pruning-baseline strength or hardware profitability.

## Finite campaign: keep queued allocations productive

A batch allocation has the time limit requested by that job, not the partition's
maximum. Setup requests one hour. Jobs finish early when their commands finish;
the remaining reservation is released. A downstream job has its own allocation
and may wait again, even when its dependency is satisfied. Closing SSH does not
cancel submitted jobs.

The campaign submits this bounded dependency graph in advance:

1. Existing GPU setup job succeeds.
2. One CPU `shared` job prepares data and all four pinned model snapshots.
3. Two GPU array tasks run OPT-125M and Qwen2.5-0.5B. Each task first checks all
   four recipes with smoke contexts, then runs all four full-context endpoints
   consecutively on its allocated GPU. Each task has a four-hour limit.
4. A CPU gate checks completion, frozen sources/models, paired tokens and dense
   reference agreement. It does **not** select experiments by positive outcome.
5. Two GPU array tasks do the same for OPT-1.3B and Qwen2.5-1.5B, with an
   eight-hour limit per task. An incomplete small-model stage blocks this stage.
6. A CPU report records available outcomes, including negative/missing results.

This first wave contains 16 full endpoints and 16 smoke checks. It uses seed 11
and 75% retained FFN output-projection columns. Methods are channel OBS+LS,
RIA-style pair CC+LS, chain CC+LS and contiguous N:M+LS. No training is used.
GPU stages do not overlap; arrays allow at most two concurrent GPU tasks.
Workers request A100 80 GB GPUs from `gpu`; limits total at most 24 GPU-hours,
plus the existing one-hour setup job. Those are ceilings, not usage forecasts.
Downloads/reporting use no GPUs. Completed and failed endpoint JSON files and
logs are copied to the supplied durable backup directory. A timeout retains
completed endpoints and the last saved partial record; it does not resume a
partially compressed model automatically.

Create an immutable source directory before planning; do not edit it while jobs
are queued. Use a new campaign name, manifest path and backup directory:

```bash
python3 cluster/fasrc/campaign.py plan \
  --manifest /absolute/durable/campaign.json \
  --work "$CC_WORK" --backup /absolute/durable/campaign-output \
  --name scale-pilot-20261121a \
  --cuda-module "$FASRC_CUDA_MODULE" --python-module "$FASRC_PYTHON_MODULE"
python3 cluster/fasrc/campaign.py submit \
  --manifest /absolute/durable/campaign.json --bootstrap-job EXISTING_SETUP_JOB_ID
```

The submitter checks setup state, validates resource requests with `--test-only`,
and saves every accepted job ID in `submission.json`. It refuses to resubmit if
that receipt exists, including after an ambiguous interruption. Inspect saved
receipts and Slurm before recovery; never blindly repeat submission. A failed
dependency cancels blocked work. The final report uses `afterany` so missing or
failed medium-model results remain visible.

Only after this wave is profiled should 2.7B/3B/6.7B/7B models, 87.5% retention,
additional seeds and stronger controls be scheduled. Two sizes per family are
an initial comparison, not evidence of a general scaling law or a new method.
