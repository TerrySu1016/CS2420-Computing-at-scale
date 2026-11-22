# What would the measured frontend have to fit inside?

This post-hoc sensitivity joins completed quality/work counts with the measured
128-row frontend. It identifies requirements for a future integrated design;
it is not measured chip area, throughput, energy or a demonstrated net benefit.

Let r be the conservative 126-lane CC / observed-channel tile-count ratio.
Let q be the measured fractional frontend cell-area increase (27.37% for the
deletion index). Let f be the unknown fraction of the baseline chip occupied
by precisely the replaceable direct frontend, with interfaces counted once.
Let L be the unknown fraction of baseline time that scales with these linear
tile counts, and s >= 1 the additional slowdown from routing/input service.
Under these explicit separability assumptions the area-time ratio is

`R = (1 + q*f) * (1 - L*(1 - r)) * s`.

Thus a conditional area-time benefit requires

`f < (1 / ((1 - L*(1 - r))*s) - 1) / q`.

A nonpositive threshold means there is no benefit even with zero frontend
share under those assumptions. This model assumes proportional replication
of the measured frontend and unchanged remaining chip area; SRAM, wiring
between groups, clock tree and layout interactions can invalidate it.

## Illustrative requirements at the frozen +5% PPL limit

These rows use RIA-style CC and deletion indexing. Wanda-style CC has the
same static work at this limit; every eligible point and both encodings are
retained in the machine-readable sensitivity. Shares are assumptions, not
fitted values or measured properties of a complete accelerator.

| Model | Assumed linear-time share L | Additional slowdown s | Required frontend share f below |
|---|---:|---:|---:|
| facebook/opt-125m | 100% | 1.00 | 10.99% |
| facebook/opt-125m | 100% | 1.02 | 3.61% |
| facebook/opt-125m | 80% | 1.00 | 8.74% |
| facebook/opt-125m | 80% | 1.02 | 1.40% |
| facebook/opt-125m | 50% | 1.00 | 5.41% |
| facebook/opt-125m | 50% | 1.02 | -1.86% |
| facebook/opt-1.3b | 100% | 1.00 | 13.23% |
| facebook/opt-1.3b | 100% | 1.02 | 5.80% |
| facebook/opt-1.3b | 80% | 1.00 | 10.51% |
| facebook/opt-1.3b | 80% | 1.02 | 3.14% |
| facebook/opt-1.3b | 50% | 1.00 | 6.50% |
| facebook/opt-1.3b | 50% | 1.02 | -0.80% |
| facebook/opt-2.7b | 100% | 1.00 | 23.50% |
| facebook/opt-2.7b | 100% | 1.02 | 15.87% |
| facebook/opt-2.7b | 80% | 1.00 | 18.56% |
| facebook/opt-2.7b | 80% | 1.02 | 11.03% |
| facebook/opt-2.7b | 50% | 1.00 | 11.38% |
| facebook/opt-2.7b | 50% | 1.02 | 3.99% |

## What remains to measure

Obtain f from one integrated direct/CC array with shared interfaces, and L/s
from an identical workload schedule including input-bank service, fill/drain,
nonlinear work and vocabulary-head policy. A 42-group CC tile may demand 168
distinct input words instead of 128 direct words. The current frontend does
not implement that external supply network, so it cannot certify s.

At the looser +10% quality limit the observed 7/8 channel control passes.
Its packed static work matches CC, while conservative group alignment adds
CC work. No positive frontend allowance exists there. At tighter limits the
comparator can be a wider channel point or dense fallback; the full file
preserves this threshold dependence and the sparse sampled-frontier limitation.

This provides a falsifiable engineering target without declaring a novel
encoding or replacing a missing full-system measurement with a component ratio.
