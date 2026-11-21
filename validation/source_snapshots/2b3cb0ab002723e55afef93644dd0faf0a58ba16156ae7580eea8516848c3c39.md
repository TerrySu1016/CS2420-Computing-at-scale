# Whole-model follow-up of the fixed chain pilot

Date: 2026-11-11 local time. Development only, one calibration seed (0).
Execute only after the six-layer chain screen passes its frozen gate.

For both OPT-125M and OPT-350M, apply the same 75%-retained FC2 intervention
uniformly to EVERY decoder block. Leave FC1, attention, embeddings, vocabulary
output and biases unchanged. Each modified projection uses two anchored LS
fits with the already frozen constructor and eta=0.01. There is no recovery
training. The protocol intentionally makes no choice among layer subsets.

Evaluate four full models per size: dense, original disjoint-pair CC,
RIA-derived nested-chain 3:4, and fixed contiguous 3:4. Existing seed-0
calibration moments determine masks; evaluate all 64 old-development C4
documents and every full 2048-token window of WikiText-2 VALIDATION. Neither
benchmark is new independent confirmation. Do not read the main reserved
data, standard test sets or calibration seeds 5--7 for this exploration.

Save construction hashes, layer masks, full per-window NLL, all failures,
resources and all endpoints. Record prior data identities and the exact
source launch. No intermediate checkpoint choice. Report the real retention:
75% of FC2 columns saves 8.333% of decoder static-linear MACs for standard OPT
block dimensions, less after the vocabulary layer and other costs are added.
No end-to-end speedup, equal-area win or coupled-graph superiority is tested.

## Declared full-model usefulness screen

The nested-chain recipe must (a) have lower PPL than the original CC on BOTH
development datasets in BOTH models; (b) be within +10% of each dense reference
on both datasets; and (c) beat fixed contiguous 3:4 on both datasets in both
models. Report mean NLL/PPL and relative changes directly. This is a stringent
development decision, not a significance test or an independent confirmation.
If any condition fails, report which one; do not replace the comparator or
choose a favorable dataset afterward. Even a pass leaves novelty and physical
profitability unresolved.
