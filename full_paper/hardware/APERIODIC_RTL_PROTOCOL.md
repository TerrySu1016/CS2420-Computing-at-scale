# Nonuniform input calendars on the frozen connected netlists

The logical scheduler changed token-start times, not PE arithmetic or topology.
Exercise the already frozen connected alpha-1 and alpha-2 RTL and mapped
netlists with independently generated nonuniform event calendars. Do not
resynthesize or modify them to pass these tests.

Use eight cases per design: 17/33 tokens and input port capacities alpha times
1/2/3/4 words per cycle for four physical columns. A standard-library greedy
calendar generator verifies its full demand convolution directly. The middle
capacities produce bursts and gaps. Random and special FP16 inputs, changing
weights/selectors, nonzero FP32 incoming partial sums, resets and reconfiguration
remain checked against the exact integer FMA oracle. Verify all output bits
and forwarded words with the existing explicit-driver testbench.

This checks whether arbitrary legal token starts preserve connected-array
execution. It does not implement or price a calendar reader, memory-bank
addresses or a complete input controller. A passing result is not a timing,
energy or end-to-end speed measurement.
