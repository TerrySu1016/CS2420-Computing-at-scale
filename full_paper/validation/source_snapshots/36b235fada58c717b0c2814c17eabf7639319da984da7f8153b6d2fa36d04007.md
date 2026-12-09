# Strong structural frontier on OPT-350M

Declared before constructing or evaluating this new frontier. The completed
OPT-125M control showed that excluding head removal can exaggerate the CC
advantage. A second-model comparison therefore needs the same challenge.

Use original development seeds 0/1/2, each with its existing 128-by-2048 C4
calibration moments. Score the same first four calibration sequences using
whole-model `KL(dense || single-block intervention)`. Cache the dense teacher
logits once per seed. Do not use development PPL to select individual layers.

For each of 24 blocks, evaluate all coupled FFN widths from 4096 down to 2048
in steps of 128. Use the unchanged stable importance ranking and exact
anchored LS in the existing structural baseline. Separately remove 2, 4 or
8 of the 16 heads, ranked by output-projection weight-squared times the input
second-moment diagonal. Physically delete matching Q/K/V rows and output
columns, with the same anchored output-projection LS. Preserve 64-dimensional
heads and OPT-350M's post-LN computation and embedding projections.

Combine the two single-block scores additively. This proxy ignores their
interaction. Use the existing exact integer-tile DP to choose one alternative
per block. Evaluate four fixed decoder tile caps: retention 0.90, 0.925,
0.935 and 0.95, using the same 16-tile rounding as the earlier OPT-350M study.
All 17 FFN widths and the unpruned attention choice remain available. Do not
remove a strong previously measured FFN-only baseline from the final frontier.

Run all three seeds and all four caps. Save the candidate tables, chosen
graphs, remaining heads, actual linear shapes and model checkpoints. Evaluate
the same two development datasets with unchanged settings. The cheapest
quality-passing point must pass +10% on both datasets for all three seeds.
Afterwards compute actual generation costs including QK/AV, KV, vocabulary and
both embedding projections. Static tile matching is not the final cost metric.

This is no-gradient baseline strengthening, not a novel algorithm and not an
equal-recovery control for a trained candidate. The three seeds are old
development seeds; reserved independent calibration and confirmation stay
unopened. Serialize this work after the context branch and three-seed OBS
transfer. Its outcome may remove an apparent CC hardware advantage.
