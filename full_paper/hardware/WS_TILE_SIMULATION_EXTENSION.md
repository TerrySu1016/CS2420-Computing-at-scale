# Explicit testbench input driving

Declared after the mapped alpha-1 test failed at cycle 12 in the v2 attempt.
The original RTL, vectors, netlist, failed output and generated simulator are
preserved. This extension changes the testbench driver, not the circuit or
expected arithmetic results.

The exact three-cell row-zero valid cone passes all 495 cycles with both
Icarus and Verilator. In the full Verilator-generated C++, the shared
`config_en | rst` expression is assigned in the initial settle code but has
no corresponding runtime assignment, although `$fscanf` updates both input
variables. Its stale initial value holds the mapped valid outputs low.
This is evidence of a simulator dependency issue in this testbench; it is
not evidence that the original circuit is functionally correct. An independent
Icarus simulation of the entire unchanged mapped netlist is also required.

The new testbench reads file fields into temporary variables, then explicitly
assigns DUT inputs at the same negative clock edge. The vector bytes, sampling
edge, reset sequence and every output assertion remain unchanged. Both RTL
and gate checks use this driver. The alpha-1 mapped netlist is reused by hash
from v2; alpha-2 uses exactly the same synthesis commands and library. Physical
comparison still requires both variants to pass complete arithmetic checks.
Build objects go to a new C-drive cache because the project drive is low on
space; this does not change source or result provenance.
