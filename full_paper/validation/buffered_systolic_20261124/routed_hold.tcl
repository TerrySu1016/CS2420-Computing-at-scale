set root $::env(CC_HW_ROOT)
set out $::env(CC_HW_OUT)
set initial $::env(CC_HW_INITIAL)
set side 1286
set libdir $root/.cache/proposalc/hardware/nangate45
set_thread_count 2
read_lef $libdir/lef/NangateOpenCellLibrary.tech.lef
read_lef $libdir/lef/NangateOpenCellLibrary.macro.mod.lef
read_liberty $libdir/lib/NangateOpenCellLibrary_typical.lib
read_db $initial/placed_routed.odb
read_sdc $initial/constraints.sdc
source $libdir/setRC.tcl
set_wire_rc -signal -layer metal3
set_wire_rc -clock -layer metal5
set_dont_use {TAPCELL_X1 FILLCELL_X1 AOI211_X1 OAI211_X1}
set_propagated_clock [all_clocks]
set_routing_layers -signal metal2-metal6 -clock metal4-metal6
set_global_routing_layer_adjustment metal2-metal6 0.30
global_route -guide_file $out/before_hold.guide -congestion_iterations 50
estimate_parasitics -global_routing
report_worst_slack -max
report_worst_slack -min
repair_timing -hold -hold_margin 0.05
detailed_placement
check_placement -verbose
global_route -guide_file $out/route.guide -congestion_iterations 50
estimate_parasitics -global_routing
report_design_area
report_worst_slack -max
report_worst_slack -min
report_tns
report_checks -path_delay max -group_path_count 5 -format full_clock_expanded
report_checks -path_delay min -group_path_count 5 -format full_clock_expanded
report_check_types -max_slew -max_capacitance -max_fanout -violators
set paths [find_timing_paths -path_delay max -group_path_count 1]
set worst_slack [get_property [lindex $paths 0] slack]
set paths [find_timing_paths -path_delay min -group_path_count 1]
set hold_slack [get_property [lindex $paths 0] slack]
set paths [find_timing_paths -from [all_registers -output_pins] -to [all_registers -data_pins] -path_delay max -group_path_count 1]
set register_slack [get_property [lindex $paths 0] slack]
set block [ord::get_db_block]
set dbu [$block getDbUnitsPerMicron]
set area 0.0
set cells 0
foreach inst [$block getInsts] {
  set master [$inst getMaster]
  set area [expr {$area+double([$master getWidth])*[$master getHeight]/$dbu/$dbu}]
  incr cells
}
set stream [open $out/physical_metrics.json w]
puts $stream "{\"cell_area_um2\":$area,\"cell_count\":$cells,\"clock_period_ns\":10.0,\"worst_slack_ns\":\"$worst_slack\",\"hold_slack_ns\":\"$hold_slack\",\"register_slack_ns\":\"$register_slack\",\"die_side_um\":$side,\"clock_tree\":\"synthesized, propagated, included in cell area\",\"parasitics\":\"global-route estimate after explicit 0.05 ns hold-margin repair\"}"
close $stream
write_db $out/placed_routed.odb
write_verilog $out/physical.v
write_sdc $out/constraints.sdc
exit
