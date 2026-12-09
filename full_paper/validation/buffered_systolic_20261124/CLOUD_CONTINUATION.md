# CPU-only cloud continuation after host failure

The WSL host stopped responding during integrated OpenROAD design repair.
New Linux process queries returned HCS_E_CONNECTION_TIMEOUT; terminating only
the Ubuntu distribution also stalled. Do not reset the user's unrelated
Docker distribution. Both complete RTL runs and both mapped netlists were
already written and remain usable. No completed physical metrics existed.
This is an infrastructure interruption, not a functional hardware failure.

Continue on one temporary GCP e2-standard-8 CPU VM (8 vCPU, 32 GB memory),
Ubuntu 24.04, using the exact saved OpenROAD Debian installer, Nangate45 files,
mapped circuits and test vectors. The machine has a two-hour Compute Engine
STOP deadline and a guest deadline, plus final-result backup and shutdown.
It uses no GPU and does not modify the running Qwen A100 experiment.

Run the two mapped-netlist checks and physical flows sequentially to bound
peak memory. The saved Tcl retains its two-thread OpenROAD setting and all
electrical/floorplan constraints. Record tool versions and hashes. Do not
change the circuit, workload, clock, floorplan sizing or physical settings to
obtain a favorable result. Preserve interrupted local logs and cloud failures.

The dense index-setup sensitivity in the final report is a post-run analytic
control: subtract only the 48 directly measured dense map-load clocks. It is
not another executed circuit and has no measured physical timing or area.
This control limits the interpretation of the indexed-dense benchmark.
