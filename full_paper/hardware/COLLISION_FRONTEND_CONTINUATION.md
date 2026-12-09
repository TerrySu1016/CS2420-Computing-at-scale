# Explicit simulation-driver continuation

The first attempt's 16-row ordinary RTL passed all 768 cycles, but Verilator's
mapped simulation failed at the repeated reset on cycle 377. Inputs were passed
directly as output arguments to `$fscanf`. A diagnostic rerun using temporary
read variables followed by explicit assignments to DUT inputs passed all 768
cycles on the identical mapped netlist and byte-identical vector file.

The original result, compile/simulation logs, mapped netlist and source snapshots
remain intact. The continuation changes only testbench stimulus delivery and
execution plumbing; no vector, expected output, circuit, library, timing bound
or pass criterion is relaxed. It rechecks RTL and mapped logic for every case,
reusing the already synthesized 16-row ordinary netlist. Other cases are new.
The observation establishes a driver/simulator interaction; it is not a general
claim that every `$fscanf`-driven test is invalid.

Build products use a persistent WSL user directory, backed by C:, because D: is
nearly full. `/tmp` is avoided for evidence retention. No old builds are deleted.
Final physical measurements retain the original ideal-clock/global-route scope.
