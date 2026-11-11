# Audit of the fixed OPT-125M moderate batch-selection experiment

Declared before the three new 0.82 development endpoints finish. Require all
three seeds, both unchanged +10% PPL limits, the frozen launch/source hashes,
parent-mask identities and saved tensor identities. Report every seed even
when the family fails. No independent confirmation text is read here.

For execution, compare the new batch recipe with dense and every completed
three-seed FFN structural budget in the original coarse and refined grids.
Admit a structural budget only when all three seeds pass both quality limits.
Choose one method/budget per workload by worst-seed cost, never separately per
seed. This is the FFN structural frontier; the stronger head/FFN frontier must
also be considered before a publication-facing superiority claim.

Count the vocabulary head, dynamic attention and final-query prefill
optimization using the validated generation scheduler. Use lengths 128/2048,
input bandwidths 64/128/256 and broadcast clusters 1/4/8. These are logical
128-by-128 schedules under the existing serial preload/service contract.

Report both the original saved CC layout and a support-based FFN producer
cleanup. The cleanup removes only input columns unselected by every FC2 row,
and the corresponding FC1 outputs. It preserves packed values, group order
and every selected original input. It uses no activation threshold, numerical
zero heuristic or new weight fit. Attention projections retain their original
input basis. The cleanup is the already tested algebraic transformation in
`ccpack/producer_compaction.py`; a changed FP16 reduction shape still requires
endpoint quality checks before deployment claims.

Retain original hardware tile counts alongside recounted work. An allowance
computed from a failed quality endpoint is descriptive only. No measured
whole-chip latency, energy or equal-area throughput is inferred.
