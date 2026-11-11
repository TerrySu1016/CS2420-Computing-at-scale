# Matrix-name normalization correction

The first strong-control schedule run reproduced all 36 previous OPT-350M
generation costs under the old convention, but its new final-query branch
used inconsistent matrix names: CC profiles use `23.fc2`, while graph profiles
retain names such as `model.decoder.layers.23.fc2.weight`. Consequently, the
first run removed unused final-block work from CC but not from that graph
baseline. This produced an invalid, overly favorable CC comparison.

Preserve `results/strong_control_schedule.json` and its source snapshot. Its
OPT-350M final-query comparison is not valid evidence. The v2 extension
canonicalizes all operator names before selecting last-token-only work and
adds a naming-invariance test. Recompute the full cost extension without
changing model weights, quality, group maps, issue policy or physical data.
The previously reproduced unoptimized costs must still match exactly.

The normalizer only removes the standard decoder prefix and `.weight`
suffix. It does not alter the matrix shape or transpose a shortcut; the
existing explicit shortcut orientation remains unchanged. A corrected
positive result, if any, still requires independent quality confirmation and
full physical-cost limitations. The first run's apparent positive allowance
must not be quoted.
