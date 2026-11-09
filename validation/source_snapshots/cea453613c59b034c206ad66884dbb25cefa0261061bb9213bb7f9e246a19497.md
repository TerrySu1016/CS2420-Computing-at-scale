# A–D research screen

Created 2026-11-09 before running the new interventions. This is a bounded
development screen, followed by a separately frozen confirmation of the best
supported candidate. Prior ledgers and slides stay unchanged. Negative and
failed runs are retained. A larger candidate set only guarantees a no-worse
separable proxy optimum, not calibration PPL or held-out quality.

## Shared controls

FP16 OPT inference, FP32 covariance and anchored LS (ridge 0.01), TF32 off;
128 C4 calibration sequences of length 2048, seed 0 for the first screen.
WT validation (122 full windows) and the existing 64 C4 development windows
are development outcomes. All newly run methods save per-window NLL, hashes,
resource use, and timings. No development sample becomes a confirmation sample.
PPL gates +5% and +10% use both datasets relative to the exact dense baseline.
Tile work rounds both dimensions to 128 and includes the unchanged output head.
No result is a measured array/GPU acceleration unless separately demonstrated.

## A: shared selection

OPT-125M at 87.5% and OPT-350M at 90% nominal block work. Reuse the existing
staged sensitivity allocation and RIA column pairs. Fix the exact singleton /
paired groups chosen by the k=1 control, so changing k isolates row sharing.
Scan k=1,4,8,16,32 with contiguous rows. Within each block of at most k rows,
each paired group keeps the input maximizing the sum of squared Wanda scores.
Anchored LS is then solved on the fixed support. No weights can regrow.
Physically remove unused FFN producers for every k, including the k=1 control,
and report work before and after this pass.

Also test k=8,16 using deterministic greedy row clustering: normalized signed
pair-preference vectors, the lowest unassigned row as each cluster anchor,
and cosine-nearest remaining rows (original-index tie breaks). The evaluated
weight is mapped back to the original output order. Real clustered execution
requires output placement/scatter; it is not assumed free at FC2 residual
boundaries. Primary hardware claims use contiguous rows. Attention permutations,
if investigated later, must respect all Q/K/V/O and head couplings.

Selector bit count falls as ceil(rows/k) times paired groups. Total macro area
does NOT follow 1/k: activation registers, FMA, fanout repair and routing remain.
Measure the same-input-bank FP16/FP32 macro with physically shared selectors.
Use independent baseline and common floorplan/clock within each receiver count.
A is promising if k>=4 preserves the k=1 quality gate on both datasets and
retains conditional hardware headroom after the measured macro cost. Claiming
that it is the main contribution also requires independent confirmation and
a clear boundary against VENOM and tile-wise sparsity.

## B: OPT-1.3B scale point

Pin the public model revision before download. Run dense plus compensated CC
and graph-consistent channel pruning at 90% and 87.5%, seed 0. Use layerwise
calibration to bound VRAM. Both methods use the same calibration, tile accounting
and their own measured layer sensitivities. The pilot tests transfer of the
quality/work advantage; it does not establish a scaling law from three OPTs.
If the graph baseline misses a gate, report same-budget PPL first and bracket
its mild-budget frontier before claiming a same-quality hardware margin.

## C: matched recovery

OPT-125M at 75% block work: CC, graph, and the existing mixed allocation.
Start all three from LS recovery, freeze masks, grouping and retained dimensions.
Only retained block linear weights are trainable. Biases, embeddings, layer
norms, positional parameters and the output head stay frozen. Use identical
new C4 training tokens, order, optimizer, batch size, learning-rate schedule
and target-token count. Training documents must exclude calibration and all
development/confirmation documents by ID and text hash.
First pilot: 1,048,576 input tokens (2048 sequences x 512 tokens), 1,046,528
prediction targets. Evaluate all methods at step zero and at the same endpoint;
no best-checkpoint selection. AdamW, lr 1e-5, weight decay 0, gradient clipping
1, effective batch 8 sequences, linear warmup 16 steps then constant learning
rate, exactly 256 optimizer updates. FP32 master weights with FP16 autocast
and GradScaler; assert zero masked weights after every update. If any method
crosses a gate, its comparator still completes the identical token budget.
The 10M-token extension is optional only after all three pilot endpoints and
a documented resource/benefit decision; it is not required to declare a weak
pilot result. This direction is recovery training, not training-free pruning.

## D: compiled-cost mixed candidates

Use dense, graph and shared-CC candidates; start on OPT-125M. Candidate masks
and LS are constructed from calibration only; scores and actual compiled
work/storage are measured before allocation. Credit HSP for mixed-candidate
optimization. Never add tiles, area and bits as if they share units: use separate
area-adjusted work and storage constraints. Area is charged globally for the
most flexible selector configuration required by the whole model, including
dense/graph stages. Grouped hardware cannot regain k=1 independence for free.
Compare mixed selection against both pure restrictions under the same solver,
candidate grid, cost model and data. Report the frozen candidate's independent
confirmation PPL, not only its selection proxy.

## Selection and confirmation

Complete at least one meaningful pilot for each direction. Retain every result.
Rank directions by (1) valid implementation and fair controls, (2) independent
quality improvement at lower modeled full linear execution cost, (3) measured
input-logic feasibility, (4) novelty relative to verified primary literature,
and (5) required resources. A quality-only recovery result may be useful but
does not satisfy the post-training/no-gradient objective. A negative hardware
screen cannot be relabeled a speedup using ideal storage savings.
Freeze the strongest candidate and matched comparator before evaluating fresh
C4 documents and calibration seeds. Fresh documents must be excluded from all
previous calibration, training, development and confirmation sets. Prefer
three calibration seeds for the finalist; use paired document intervals and
state their scope. If no direction survives, report that outcome and the
quantified constraint rather than manufacture a winner.
