# Three-of-four input frontend: measured component costs

Three variants implement a direct three-lane broadcast, three lane-selection
flags, or a two-bit deletion index. The last two represent the identical four
valid choices per row and use two possible inputs per packed lane. This identity
and compact selector coding are established ideas, not a new sparse format.

| Rows | Variant | Flip-flops | Cell area (um2) | Worst setup slack (ns) | Register setup slack (ns) |
|---:|---|---:|---:|---:|---:|
| 16 | direct | 832 | 6194.342 | 4.297583 | 4.512750 |
| 16 | lane flags | 896 | 7982.128 | 4.190737 | 4.480693 |
| 16 | deletion index | 880 | 7821.996 | 4.198299 | 4.457344 |
| 128 | direct | 6320 | 48221.810 | 2.460913 | 4.238828 |
| 128 | lane flags | 6720 | 62881.602 | 1.710122 | 3.991120 |
| 128 | deletion index | 6592 | 61418.602 | 1.697891 | 4.021317 |

## Encoding comparison

- 16 rows, common 184 um square floorplan: deletion indexing changes frontend cell area by -2.006% versus lane flags and +26.276% versus direct broadcast.
- 128 rows, common 950 um square floorplan: deletion indexing changes frontend cell area by -2.327% versus lane flags and +27.367% versus direct broadcast.

Selector storage drops from three bits to two per row/group, a 33.3%
reduction in selector bits. That is not a 33.3% circuit-area reduction and
does not apply to weight storage. Per-lane overhead remains nonzero.

## Verification and limits

- All six RTL, synthesized-netlist and final physical-netlist simulations
  completed the same 300-cycle oracle with explicit pass markers. These
  are targeted functional checks, not exhaustive formal equivalence.
- The 128-row final electrical reports have explicit markers and no slew/
  capacitance/fanout violations. Historical 16-row JSON mixes repair-stage
  diagnostics into its electrical field; do not interpret it as a final
  violation count. The unedited raw logs remain available.
- Nangate45 typical library, 5 ns constraint, 5 fF output load, ideal clock,
  placement plus global-route parasitics. No CTS, hold closure, SDF test,
  detailed routing, energy measurement or silicon result is established.
- The circuit carries opaque 16-bit words. It contains no MAC arithmetic,
  weight SRAM, complete array schedule or external input-delivery fabric.
  Do not turn its component area ratio into whole-chip speedup, or add it
  to a separately registered MAC without removing duplicated interfaces.
- The first 128-row Icarus attempt was interrupted and returned zero without
  its completion marker. Its parent `logic_passed` label is invalid. The
  separate continuation explicitly corrected this and preserved the failure.

## Reproduction inputs

The lossless [raw archive](raw_evidence.tar.gz) and [manifest](archive_manifest.json)
contain all selected testbenches, cell models, mapped/physical netlists,
constraints, synthesis statistics and raw logs. Verify the archive hash
before extracting its workspace-relative paths into a separate checkout.
Build directories, generated C++ objects and tool executables are excluded.
Protocols and executable drivers are under the repository hardware directory.
