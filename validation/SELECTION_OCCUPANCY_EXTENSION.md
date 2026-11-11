# Original OPT-350M checkpoint key prefix

The first occupancy audit completed every OPT-125M mask reconstruction, then
stopped before any OPT-350M reconstruction because that upstream checkpoint
uses `decoder.layers.*`, while OPT-125M uses `model.decoder.layers.*`.
The failed record and source remain preserved. This extension reuses the
completed first-model diagnostics by hash and loads the second checkpoint
with its actual prefix. It changes no support rule, row ordering, expected
mask hash or numerical computation. No quality result is generated.
