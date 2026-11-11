set root $::env(CC_HW_ROOT)
set parent $::env(CC_HW_PARENT)
set out $::env(CC_HW_OUT)
set libdir $root/.cache/proposalc/hardware/nangate45
set_thread_count 1
read_liberty $libdir/lib/NangateOpenCellLibrary_typical.lib
read_db $parent/placed_routed.odb
read_sdc $parent/constraints.sdc
source $libdir/setRC.tcl
set_wire_rc -signal -layer metal3
set_wire_rc -clock -layer metal5
set_dont_use {TAPCELL_X1 FILLCELL_X1 AOI211_X1 OAI211_X1}
set_propagated_clock [all_clocks]
set_routing_layers -signal metal2-metal6 -clock metal4-metal6
set_global_routing_layer_adjustment metal2-metal6 0.30
global_route -guide_file $out/initial.guide -congestion_iterations 50
estimate_parasitics -global_routing
for {set pass 0} {$pass < 3} {incr pass} {
  puts "POST_ROUTE_REPAIR_PASS $pass"
  global_route -start_incremental
  repair_design -slew_margin 20 -cap_margin 20
  repair_timing -setup -hold -setup_margin 0.05 -hold_margin 0.05
  detailed_placement
  global_route -end_incremental
  estimate_parasitics -global_routing
  report_worst_slack -max
  report_worst_slack -min
}
check_placement -verbose
report_design_area
report_tns
report_checks -path_delay max -group_path_count 3 -format full_clock_expanded
report_checks -path_delay min -group_path_count 3 -format full_clock_expanded
puts "FINAL_ELECTRICAL_CHECKS_BEGIN"
report_check_types -max_slew -max_capacitance -max_fanout -violators
puts "FINAL_ELECTRICAL_CHECKS_END"
set setup 1e30
foreach p [find_timing_paths -path_delay max -group_path_count 1] {
  set setup [expr {min($setup,[get_property $p slack])}]
}
set hold 1e30
foreach p [find_timing_paths -path_delay min -group_path_count 1] {
  set hold [expr {min($hold,[get_property $p slack])}]
}
if {$setup == 1e30 || $hold == 1e30} {error "Missing timing path evidence"}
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
puts $stream "{\"cell_area_um2\":$area,\"cell_count\":$cells,\"clock_period_ns\":10.0,\"setup_slack_ns\":$setup,\"hold_slack_ns\":$hold,\"repair_passes\":3,\"repair_margin_ns\":0.05,\"parasitics\":\"global-route estimate\"}"
close $stream
write_db $out/placed_routed.odb
write_verilog $out/physical.v
write_sdc $out/constraints.sdc
exit
