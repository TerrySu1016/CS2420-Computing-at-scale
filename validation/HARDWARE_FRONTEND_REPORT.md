# Hardware input frontend: tool measurements

Registered 16-bit input network only. Nangate45 typical corner; ideal clock; global-route RC. No FP16 MAC, CTS, detailed route/DRC, power, silicon measurement, or full-system acceleration.

Twelve designs compare alpha 1/2/4/8 at 1/16/128 receivers with identical interfaces and floorplan dimensions within each receiver count. All RTL and mapped-netlist simulations execute 300 checked cycles. The 128-receiver mapped test uses Verilator after an Icarus timeout. Every netlist passes a Liberty-aware structural check. Pilot logs are preserved and excluded.

![Measured input-network area and register timing](./figures/phase4/hardware_frontend.png)

| Receivers | Alpha | Mapped cell area (um²) | Post-repair cell area (um²) | Extra area / receiver vs alpha 1 | Register-path requirement (ns) | Electrical violations reported |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1 | 214.662 | 214.662 | 0.000 | 0.3599 | 0 |
| 1 | 2 | 343.672 | 349.258 | 134.596 | 0.3813 | 0 |
| 1 | 4 | 596.372 | 606.746 | 392.084 | 0.4638 | 0 |
| 1 | 8 | 1087.408 | 1109.486 | 894.824 | 0.5908 | 0 |
| 16 | 1 | 2085.972 | 2101.134 | 0.000 | 0.3699 | 0 |
| 16 | 2 | 2689.792 | 2756.558 | 40.964 | 0.4027 | 0 |
| 16 | 4 | 3924.032 | 4012.344 | 119.451 | 0.4932 | 0 |
| 16 | 8 | 5907.328 | 6137.418 | 252.268 | 0.6017 | 0 |
| 128 | 1 | 16058.420 | 16396.506 | 0.000 | 0.6531 | 0 |
| 128 | 2 | 20207.488 | 21261.646 | 38.009 | 0.7144 | 0 |
| 128 | 4 | 28770.560 | 30325.064 | 108.817 | 0.7624 | 0 |
| 128 | 8 | 41896.064 | 44989.378 | 223.382 | 0.8256 | 0 |

The register-path requirement includes the declared 50 ps uncertainty and is extracted from this frontend at a 5 ns constraint. It is not the full MAC or chip clock period. Signal RC is estimated after global routing; no clock tree or power result is provided. Receiver placements are free within a square macro, not constrained to a physical systolic column, so a real array may have different wire lengths. Residual electrical violations, if present above, remain unresolved.

## Conditional area break-even

For unchanged frequency and ideal, continuously divisible PE throughput: with quality-matched work gain g = T_channel / T_CC - 1, the MAC area must exceed ΔA_frontend / g - A_direct_frontend. This is only a screening bound. A real implementation must include fixed chip area, integer PE counts/array dimensions, actual tiling, memory and routing schedules. Provisioned selector area is paid even when a particular layer uses channel pruning.

| Alpha at 128 receivers | MAC-area threshold for 1% work gain | 3% | 5% | 10% |
|---:|---:|---:|---:|---:|
| 2 | 3672.8 | 1138.9 | 632.1 | 252.0 |
| 4 | 10753.6 | 3499.1 | 2048.2 | 960.1 |
| 8 | 22210.1 | 7318.0 | 4339.5 | 2105.7 |

Thresholds are in um² per PE under this predictive library. They are conditional examples, not measured MAC areas or claims of savings.

## Cycle/clock break-even

Let T_ref and T_CC be quality-matched linear tile-cycle work, U unchanged work, R additional routing/stall work, and q = f_CC / f_ref. Speedup is q(T_ref + U)/(T_CC + U + R). To exceed target s, R must be less than q(T_ref + U)/s - T_CC - U. If this allowance is zero or negative, positive selector/routing work cannot pay off under those assumptions. Tile counts become cycle work only after explicitly assuming equal time per tile and a valid input schedule.

For the old 75% ideal linear comparison including the head, T_ref=7,542 and T_CC=6,246. At equal clock and a 1.2x target, R < 39 - U/6. The old 75% recipes failed the quality gate; this arithmetic is not a usable speedup result. The fair same-quality curve supplies the relevant newer comparison.

Reproduce with [the hardware runner](../hardware/run_frontend.py); constraints and caveats are in [the protocol](../hardware/PROTOCOL.md). Detailed records and hashes are in [the machine-readable summary](./results/hardware_frontend_summary.json).
