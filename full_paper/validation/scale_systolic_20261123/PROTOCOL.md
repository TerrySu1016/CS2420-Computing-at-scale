# Expanded one shot CC evaluation and data collection

The task is to evaluate conventional column combining on Transformer models
without gradient retraining, with measured quality and an explicit conditional
systolic cost model. No favorable result or scaling law is assumed.

## CPU work now

Reuse all six completed scale endpoints (OPT 125M/1.3B/2.7B and Qwen2.5
0.5B/1.5B/3B), both existing RIA and Wanda grouping controls and their dense
references. Verify original result hashes. No GPU PPL run is duplicated.

Sweep square arrays 64/128/256, on-chip FP16/BF16 word service at half/one/two
times the column count, and 1/128/2048 tokens per projection. This gives 486
method/model/workload records. All results, including slowdowns, are retained.
Use the previous cold serial tile schedule: padded weights and selection/address
metadata transported at 128 16-bit words/cycle, array-row-count installation
cycles, finite periodic input service, and explicit fill/drain. Independent
partial interfaces each deliver one FP32 word per array row per cycle.

Complete (q-1)-lane groups remain within tile boundaries; each lane receives
both candidates. No shared-input reuse or SRAM bank-conflict suppression is
measured. At q=4 this is exactly the previous OPT-1.3B model. BF16 changes word
interpretation, not bit width; **no BF16 RTL arithmetic test is claimed**.

Include actual GQA K/V dimensions, both gated-MLP producers in Qwen, all other
linear projections, and vocabulary output at every token. Reconcile useful
MACs against the original instantiated-model inventory. Exclude QK/AV,
nonlinear operations, embeddings, host, KV-cache and external memory. Equal
PE count and clock do not mean equal chip area or physically achieved timing.

## New GPU campaign after authentication

Priority models are pinned OPT-6.7B FP16 and Qwen2.5-7B BF16. Existing smaller
models are reused for scale context. The first large-model pass uses the prior
seed 11, 128 x 2048 calibration and fixed development documents; it is an
exploratory continuation, not independent confirmation. The two families are
analyzed separately after subtracting each checkpoint's own dense loss.

The declared method matrix is:

1. RIA grouping, 3:4 support, one LS fit.
2. Wanda grouping, 3:4 support, one LS fit.
3. Fixed contiguous groups, 3:4 support, one LS fit.
4. RIA 3:4 with the identical selected support and no compensation.
5. RIA grouping, 7:8 support, one LS fit.
6. Coupled channel removal plus LS, near-matched to 3:4 CC's useful MAC saving.
7. Coupled channel removal plus LS, near-matched to 7:8 CC's useful MAC saving.

Channel removal receives all producer and consumer savings: factor 2 for OPT
and factor 3 for Qwen. The removed channel count is the floor of CC's removed
input count divided by this factor. A fractional mismatch is recorded, not
called exact matching; the structural baseline retains the extra channel.

Always retain per-window NLL, dense-relative PPL, original supports and group
indices, layer weight/mask hashes, setup and compression time, peak GPU memory,
actual achieved MAC count and hardware dimensions. Offline compression time
is distinct from inference latency. Raw results must synchronize to private GCS.

The first pass has no gradient updates and no validation-based method tuning.
After complete large-model results, independent calibration seeds and fresh
held-out documents are a separate confirmation stage. Do not launch that stage
or claim its outcome from the development run. The prior +5% / +10% PPL limits
remain visible; missing or failed endpoints are not successes.

## Resources and operational status

At most two existing on-demand GPUs concurrently. Prepare all code and data
before startup. Set a hard eight-hour STOP per allocation and request guest
poweroff after final backup or failure; no automatic retry or unlimited restart.
At the user's approximate $5 per machine-hour this is about $80 for two full
allocations, excluding storage and with actual pricing/credit terms unverified.
Preflight free disk space, CUDA memory and the exact existing environment.

On November 23 the local source tree and gcloud entry point were missing.
The pushed repository and latest verified LM evidence were recovered; a verified
official Cloud SDK was installed in the C-drive task cache. Both saved credential
paths require reauthentication. **No new GPU allocation has started.** The
Google login page is open for the user's account verification.
