# How to choose c: OPT-125M, 75% tile work, seed 0 (development). Run from the repo root.
$ErrorActionPreference = "Stop"
function Run($a) { python @a; if ($LASTEXITCODE -ne 0) { throw "Failed: $a" } }
Run @("-m","pytest","-q","tests/test_lc.py","tests/test_lc_c_methods.py")
Run @("validation/run_lc.py","--packing","dense","--seed","0")
Run @("validation/run_lc.py","--packing","lc","--rho","0.75","--seed","0")
foreach ($pts in 11, 21, 81) { Run @("validation/run_lc.py","--packing","lc","--rho","0.75","--seed","0","--grid-points","$pts") }
Run @("validation/run_lc.py","--packing","lc","--rho","0.75","--seed","0","--c-method","refine")
Run @("validation/run_lc.py","--packing","lc","--rho","0.75","--seed","0","--c-method","alternate")
Run @("validation/compare_c.py","--rho","0.75","--seed","0")
