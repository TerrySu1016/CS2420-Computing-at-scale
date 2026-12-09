# Primary-source update after the mechanism launches

Inspected 2026-11-11 local time. This note resolves access/identification items
in the already sealed protocols without editing their bytes or criteria.

## Thanos

Read [the primary arXiv v1 manuscript](https://arxiv.org/html/2504.05346v1),
Sections 4.7--4.8, particularly 4.7.1. It retains important outlier rows without
pruning and increases pruning elsewhere to meet total sparsity. It explicitly
permutes rows and columns and reverses these permutations afterward.

The fixed-density row-exception pilot differs by giving selected rows
independent CC choices while pruning the same number of weights in every row.
This narrow difference does not establish novelty or usefulness; the pilot
failed all six gates. The inaccessible OpenReview submission was not verified
byte-identical to the accessible arXiv version.

## N:M multiplexer bound

The previously unidentified supplement is by Itay Hubara, Brian Chmiel, Moshe
Island, Ron Banner, Joseph Naor and Daniel Soudry, **Accelerated Sparse Neural
Training: A Provable and Efficient Method to Find N:M Transposable Masks**,
[NeurIPS 2021 proceedings](https://proceedings.neurips.cc/paper/2021/hash/b0490b85e92b64dbb5db76bf8fca6a82-Abstract.html).
Read [Supplement A.5](https://proceedings.neurips.cc/paper/2021/file/b0490b85e92b64dbb5db76bf8fca6a82-Supplemental.pdf).
Its convention counts N zeros, and describes N+1 input choices per retained
position; it contrasts 3:1 and 5:1 multiplexers at 2:4 and 4:8. Our convention
counts retained values: keeping M-1 of M needs two choices per position.

Therefore the chain's two-input routing identity is established hardware
reasoning. Do not market it as a newly discovered low-fan-in sparsity format.
The supplement's qualitative area-growth wording is not a physical cost model
for our circuits; none of its area implications are imported quantitatively.

## What remains potentially investigable

The concrete research target is a **calibration-driven candidate graph under
an input-delivery and metadata budget** for one-shot Transformer CC. A graph
would allow a logical input to feed neighboring packed columns while choosing
when the extra flexibility pays for actual fanout and storage. The present
chain pilot is one simple, established-format special case and a diagnostic
of partition-induced conflicts. It is not yet that general method.

Before claiming a new contribution, compare to ordinary N:M with the same
permutation/compensation, RIA/Pool--Yu grouping, VENOM and sparse accelerator
input networks. A positive comparison only to the project's old pair CC is
insufficient. Paper-level evaluation must include strong coupled head/FFN
controls at actual cost, not merely equal retained weights.
