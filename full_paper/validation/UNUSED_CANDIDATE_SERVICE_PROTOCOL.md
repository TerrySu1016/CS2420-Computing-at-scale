# Lossless row-tile candidate-service extension

Declared on 2026-11-10 before this audit runs. The original measured circuits,
source files, GPU results and group-service frontiers remain unchanged.

For each existing 128-row execution tile, omit a candidate only when no
declared mask entry in that tile selects it. Retain at least one candidate
per group and preserve every PE's selected original input identity. Use the
mask, including selected zero-valued weights, rather than deciding from
observed activations. This neither changes weights nor forces shared choices.
There is no GPU inference, new calibration, recovery or quality tuning.

The alpha=2 macro still has two physical lanes. An unused lane is filled with
a constant; the retained candidate is remapped to lane zero when necessary.
Every consumed input bit and stored weight remains identical. The assumed
external candidate scheduler already supports singleton/pair groups. A full
memory/controller implementation remains outside the current physical model;
this audit does not claim its implementation cost was newly measured.

Evaluate the complete three-seed 350M diagonal-OBS family, 350M batch-OBS
family and 125M moderate batch-OBS family. Do not select seeds. Use the same
four generation workloads, B=64/128/256 and broadcast K=1/4/8. Keep the
original weight, selector and group-map preload charge even if the compact
stream could encode less metadata. Count the new issue calendar's own cost.
Retain the original schedule as a feasible fallback; use a changed calendar
only when it is cheaper. Charge the same measured macro area. Include the
last-query optimization equally, without changing dynamic attention.

Report actual consumed-input identities, removable candidate counts and
cycle savings. Join only quality-eligible complete families to the completed
strong structural boundary. The direct dense-operator support declares every
input retained, so the same mask-based rule has no removable direct candidate.
This is an additional execution sensitivity, not permission to overwrite the
original primary frontier or to declare a new algorithm. Any main-confirmation
promotion must explicitly freeze this contract and independently check it.
