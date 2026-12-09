# Large receiver-bank simulator continuation

The 16-row circuits completed their RTL and mapped checks and physical screen.
The 128-row Icarus mapped simulation ran for more than ten minutes without its
completion marker. It was stopped to continue with the existing Verilator
toolchain. Icarus handled SIGTERM with exit code zero, which exposed a driver
bug: the initial driver treated zero exit as sufficient simulation evidence.
The parent 128-row `logic_passed` field is therefore **invalid**. Its empty
mapped log is preserved, and no quality/hardware claim uses that flag.

The parent was then interrupted and archived as failed. The corrected driver
requires `PASS 300 cycles` from both RTL and mapped runs. Continue only rows=128,
reuse completed synthesis where available, and run the identical mapped
netlists/vectors under Verilator. Preserve original 16-row outcomes and avoid
rerunning them. Circuit, test vectors, cell library, common-die rule and physical
constraints remain the declared ones. Explicit markers separate final electrical
reports from violations encountered and repaired during placement.

The continuation has a separate record with the parent hash. All completed
16-row logs were inspected for the completion marker. No 128-row mapped pass
may be reported until the new explicit completion check succeeds.
