# OPT-350M: LC vs the existing CC recipe. Run from the repo root; recorded configs are skipped.
$ErrorActionPreference = "Stop"
function Run($a) { python @a; if ($LASTEXITCODE -ne 0) { throw "Failed: $a" } }
Run @("validation/run_lc350.py","--rho","0.75","--seed","0")
foreach ($s in 1, 2) { Run @("validation/run_opt350.py","--recipe","cc_sensitive","--rho","0.75","--seed","$s") }
foreach ($s in 1, 2) { Run @("validation/run_lc350.py","--rho","0.75","--seed","$s") }
foreach ($s in 0, 1, 2) { Run @("validation/run_lc350.py","--rho","0.875","--seed","$s") }
Run @("validation/compare_lc350.py")
