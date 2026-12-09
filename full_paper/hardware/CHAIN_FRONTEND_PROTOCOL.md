# Three-of-four candidate frontend: feasibility screen

Declared 2026-11-21 before synthesis/placement outcomes. This is a follow-up
to the software 3:4 screen, not a new sparsity format or mux bound. Hubara et al.
(NeurIPS 2021, supplement A.5) already describes the bounded-fan-in construction.

Four distinct source words feed three packed lanes. Removing input d selects
input j for lane j<d, otherwise input j+1. All receiver rows choose independently.
Compare independent stored lane flags (three bits per row) with a stored deletion
index (two bits per row and shared local decode). Both use the same four registered
source words and the same two pipeline stages. Also measure a direct three-word
broadcast with no selection metadata. Independent per-row enables prevent the
direct receiver state from being collapsed into one shared register.

Freeze Q=4, word width 16, receiver rows 16 and 128. Words are opaque bits:
these interfaces transport FP16 or BF16 identically but perform no MAC arithmetic.
Exercise every deletion, independent rows, reset/enable changes and randomized
word patterns. An independent reference constructs the survivor list by deleting
one element, without using the RTL's threshold expression. Test RTL and mapped
logic. Check expected register counts and retain exact source/netlist/library hashes.

Use the project's existing Yosys/Nangate45 typical-corner mapping and OpenROAD
frontend flow: 5 ns, 5 fF load, common die per receiver count chosen from the
largest interface/mapped area before routing results, placement repair and
global-route parasitics. This initial flow has ideal clocks and no CTS/hold
certificate; do not treat it as the completed main study's certified array.
Retain all timing/electrical violations and failed configurations.

Technical gate: all exact-output tests and register-count checks pass. For the
encoding comparison, report both area and slack against lane flags, including
losses. Two selector bits rather than three is only metadata accounting, not a
claim of one-third less frontend/whole-chip area. The direct reference remains
visible. Neither variant establishes model quality, full-array cycles, SRAM
bank service, total energy, a coupled channel-pruning win, or a novel algorithm.

Builds run on the existing local WSL tools, with no extra cloud GPU charge.
