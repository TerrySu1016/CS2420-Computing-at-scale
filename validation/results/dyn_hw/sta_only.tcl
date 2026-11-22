set libdir /w/.cache/proposalc/hardware/nangate45
read_lef $libdir/lef/NangateOpenCellLibrary.tech.lef
read_lef $libdir/lef/NangateOpenCellLibrary.macro.mod.lef
read_liberty $libdir/lib/NangateOpenCellLibrary_typical.lib
read_verilog $::env(CC_NET)
link_design $::env(CC_TOP)
create_clock -name core_clk -period 5.0 [get_ports clk]
set_input_delay 0.1 -clock core_clk [get_ports -filter {direction == input && name != clk}]
set_output_delay 0.1 -clock core_clk [all_outputs]
set_driving_cell -lib_cell BUF_X1 -pin Z [get_ports -filter {direction == input && name != clk}]
set_load 5.0 [all_outputs]
set_clock_uncertainty 0.05 [get_clocks core_clk]
set regpaths [find_timing_paths -from [all_registers -output_pins] -to [all_registers -data_pins] -path_delay max -group_path_count 1]
set rs NA
if {[llength $regpaths] > 0} {set rs [get_property [lindex $regpaths 0] slack]}
puts "STA_RESULT $::env(CC_NAME) register_slack_ns=$rs"
exit
