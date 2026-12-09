# Selected support is not the numerical nonzero set

The initial all-linear run completed the ordinary-partition model and eleven
SparseGPT layer endpoints. It then rejected layer 1 FC2 because its numerical
nonzero count was not exactly two per four inputs. SparseGPT may select a slot
whose final numerical value is zero; the numerical nonzero set is therefore
not always its selected support. This was an audit/metadata bug, not a measured
quality failure. Preserve `all_linear_result.json` and all completed endpoints.

Instrument the pinned SparseGPT source with three observer assignments to
record the actual `~mask1` support without changing pruning or weight arithmetic.
A targeted test includes a zero-weight row and a dead activation column, checks
the exact selected count, and compares original/instrumented weights bit for bit.
Use the recorded support for the exact LS control. Reuse the first eleven
endpoints: their recorded numerical support had exactly two entries per group,
which equals their selected support because nonzeros are a subset of it.

Continue unfinished methods under the same source algorithms, data, precision,
scope and gates; do not repeat completed PPL evaluations or completed layers.
Write `all_linear_completed.json` separately. All new checkpoint payloads go to C:.

Storage note: one newly generated FC2 endpoint was moved individually to the C:
task cache after D: filled again; its SHA256 was checked and a file link restores
the original path. Its bytes and all frozen references remain unchanged. No
older research data were deleted. The earlier attempted bulk cache cleanup was
blocked, and was not performed.
