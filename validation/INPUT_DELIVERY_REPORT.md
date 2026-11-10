# Input-delivery audit of evaluated packed masks

This is a CPU-only static audit, not a new quality experiment or a cycle simulator. Every reconstructed mask is required to match the exact hash saved by the evaluated GPU pipeline. All six declared alpha/budget configurations are included.

## What one packed column needs

For each 128-row receiver tile and packed column group, count the distinct original input dimensions selected by those rows. A service is one such group/tile pair. Providing one service per cycle needs that many values already available. The mean below covers compressed operators only, weighted by group services.

| Alpha | Nominal block budget | Compressed operators | Mean input words / service | Original input dimensions still needed |
|---|---:|---:|---:|---:|
| 2 | 87.5% | 12 | 1.4983 | 93.71% |
| 4 | 87.5% | 12 | 1.4953 | 94.42% |
| 8 | 87.5% | 12 | 1.4930 | 94.82% |
| 2 | 75.0% | 48 | 1.6862 | 96.40% |
| 4 | 75.0% | 48 | 1.6789 | 96.69% |
| 8 | 75.0% | 48 | 1.6692 | 96.67% |

## A deliberately simple bank-conflict screen

Place original input c in bank c mod p, allow one word per bank per cycle, and serve one packed group in isolation. Its service time is the maximum number of requested words in any bank. Values below average that exact count. They are not a proposed layout or achieved timing; static permutation, replication, prefetch and concurrent physical columns would change the resource problem.

| Alpha | Budget | 1 bank | 2 banks | 4 banks | 8 banks |
|---|---:|---:|---:|---:|---:|
| 2 | 87.5% | 1.4983 | 1.2480 | 1.1276 | 1.0626 |
| 4 | 87.5% | 1.4953 | 1.2932 | 1.1773 | 1.0990 |
| 8 | 87.5% | 1.4930 | 1.2916 | 1.1796 | 1.1131 |
| 2 | 75.0% | 1.6862 | 1.3412 | 1.1702 | 1.0838 |
| 4 | 75.0% | 1.6789 | 1.3998 | 1.2476 | 1.1397 |
| 8 | 75.0% | 1.6692 | 1.3942 | 1.2422 | 1.1523 |

## Limits and implementation consequence

These counts identify the input demand hidden by a packed-MAC count. They do not imply alpha-fold DRAM reads: values can be reused across receiver tiles and physical columns. Conversely, the macro's alpha-wide input port does not establish that an SRAM/gather network can sustain it. Inter-group bank contention and a full array schedule remain unimplemented. Group service counts are not tile-cycle counts and must not be added to the quality report's tile budgets.

Channel narrowing can remove common input dimensions between coupled FFN matrices. For CC, the table explicitly checks how many dimensions remain necessary anywhere in an operator. This is an address-demand distinction, not measured memory energy.

[Exact per-operator audit](./results/input_delivery_summary.json) | [Integrated arithmetic/broadcast measurements](./FP_BROADCAST_REPORT.md)
