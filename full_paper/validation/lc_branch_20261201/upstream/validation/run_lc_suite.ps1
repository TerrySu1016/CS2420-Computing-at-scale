# LC-CC development suite on OPT-125M (run from the repo root, in the project's Python env).
# Serial on purpose: one GPU job at a time. Already-recorded configs are skipped.
$ErrorActionPreference = "Stop"
python -m pytest -q tests/test_lc.py
if ($LASTEXITCODE -ne 0) { throw "LC unit tests failed" }
python validation/run_lc.py --packing dense --seed 0
foreach ($seed in 0, 1, 2) {
  foreach ($rho in 0.75, 0.875) {
    foreach ($packing in "cc", "lc") {
      python validation/run_lc.py --packing $packing --rho $rho --seed $seed
      if ($LASTEXITCODE -ne 0) { throw "Run failed: $packing $rho $seed (see validation/results/lc_development.jsonl)" }
    }
  }
}
python validation/compare_lc.py
