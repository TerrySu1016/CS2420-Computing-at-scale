# Sequential shared-pair coding: frozen development pilot

Date: 2026-11-22. No outcome from this campaign was consulted when fixing this protocol.
This is algorithm screening, not independent confirmation or a publication claim.

## Hypothesis and established components

Selecting each row-shared pairing after propagating previous macro errors may
improve over choosing every pairing on the original dense weights. Test two
macro orders (forward/reverse) without changing the inference format. The
previous residual-local search accepted zero pairing changes; this construction
tests a different optimization path, not a rerun of that failed screen.

Inverse-curvature error propagation, vector quantization and LS are established
(GPTQ, GPTVQ, AQLM). The candidate contribution is conditional selection of a
hardware-constrained shared pairing. Novelty requires further related-work
verification and is NOT established by a positive benchmark.

Each original contiguous eight inputs has four disjoint pairs shared by output
rows, one coefficient per pair per row and a two-bit code choosing x_i, x_j,
x_i+x_j or x_i-x_j. Search the static incumbent plus two pairings shortlisted
by isolated conditional costs among all 105 matchings. Choose by four-coefficient
primal macro fits. Propagate the macro error by an exact Schur update, then
globally refit all coefficients once. Ridge is 0.01 times mean input variance.
No gradients, epochs, teacher logits or test-driven fitting.

## Controls and common conditions

Nine endpoints: dense, INT8 RTN (storage reference), optimized axis-only pair CC
+ LS, optimized shared 4+4 partition 2:4 + LS, static four-direction coding + LS,
fixed-pair sequential forward/reverse, learned-pair sequential forward/reverse.
Fixed-pair controls get the SAME error propagation, direction selection and
global refit. Axis-only and partition controls have different selector hardware;
equal coefficient count does not imply matched area. INT8 is not area-matched.

Apply each endpoint to every attention/FFN linear map (six per OPT block, seven
per Qwen block). Keep embeddings, vocabulary head, norms and biases dense.
Half of the original linear coefficients are stored by each compressed format.
Full codes use about nine bits per original weight plus shared pairing metadata;
they do not beat INT8 storage. Evaluate actual rounded pre-adds using CodedLinear;
this reference is not a fast sparse GPU kernel or a speed measurement.

Use pinned model revisions: OPT-125M/OPT-1.3B, Qwen2.5-0.5B/1.5B. OPT FP16,
Qwen BF16 because the prior Qwen FP16 dense endpoint was numerically invalid.
BF16 does not inherit the earlier FP16 front-end area evidence. Calibration is
seed 59, 128 x 2048 tokens, same per model/method. Covariances use method-specific
earlier compressed blocks; all linears within a block share its pre-compression
pass. No method receives another method's fitted weights.

## Data and selection

Primary development evaluations: 32 WikiText validation windows (historically
used), 32 fresh official C4-validation documents at source row >=10000, excluding
known historical/calibration text hashes. Secondary: first 16 processed PTB
validation windows (newline-joined sentences, source <unk> retained). Pin URLs,
commits, text identities, token IDs and SHA256s before deployment. Thirty-two
additional fresh C4 documents are reserved and NEVER evaluated by this pilot.
They are not independent confirmation until an algorithm is frozen and tested.

For each candidate, compare with the strongest same-format control on EACH
primary corpus: min NLL of static coding, fixed forward, fixed reverse. Require
gain >=0.03 nats AND >=10% reduction of excess NLL over dense on BOTH corpora,
candidate PPL <=120% of dense on both, and PTB NLL no worse than the strongest
same-format control by >0.01 nats. A nonpositive control excess cannot pass.
Also report every candidate vs axis-only CC and optimized 2:4; failure to beat
those is a limit, not hidden by the candidate-selection gate.

If both orders pass, choose the largest minimum primary-corpus NLL gain; ties
choose forward. All nine endpoints and failures remain in the record. Report
10,000 paired window bootstrap intervals, seed 421, descriptive after selection;
these do not account for calibration variability or certify a paper result.

## Escalation and stopping

Two existing A100 workers, one per family, max three hours EACH including
preparation/backup. Independent GCE STOP bound; periodic private GCS backup;
finish/exception triggers final backup and poweroff. Start on 125M/0.5B. Only if
the family pilot passes, run its next model with the selected order and all
controls (omit the unselected learned order), provided >=45 minutes remain.
No borrowing more time or changing thresholds after outcomes. Incomplete or
failed comparisons cannot pass. A model must complete every required endpoint
to support a gate or scale trend. A scale result cannot by itself prove a general
monotonic trend, architectural explanation, hardware win or novel algorithm.

Successful screening still requires fixed-method replication with new calibration
seeds, sealed confirmation, downstream tasks and complete matched-cost hardware
analysis before a paper can claim a robust contribution. Null outcomes are kept.
