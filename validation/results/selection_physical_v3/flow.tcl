set root $::env(CC_HW_ROOT)
set libdir $root/.cache/proposalc/hardware/nangate45
set out $::env(CC_HW_OUT)
set width $::env(CC_HW_WIDTH)
set height $::env(CC_HW_HEIGHT)
set threads 2
set_thread_count $threads
read_lef $libdir/lef/NangateOpenCellLibrary.tech.lef
read_lef $libdir/lef/NangateOpenCellLibrary.macro.mod.lef
read_liberty $libdir/lib/NangateOpenCellLibrary_typical.lib
read_verilog $out/mapped.v
link_design fp16_shared_selection
create_clock -name core_clk -period 10.0 [get_ports clk]
set_input_delay 0.1 -clock core_clk [get_ports -filter {direction == input && name != clk}]
set_output_delay 0.1 -clock core_clk [all_outputs]
set_driving_cell -lib_cell BUF_X1 -pin Z [get_ports -filter {direction == input && name != clk}]
set_load 5.0 [all_outputs]
set_clock_uncertainty 0.05 [get_clocks core_clk]
set_dont_use {TAPCELL_X1 FILLCELL_X1 AOI211_X1 OAI211_X1}
initialize_floorplan -die_area "0 0 $width $height" -core_area "2 2 [expr {$width-2}] [expr {$height-2}]" -site FreePDK45_38x28_10R_NP_162NW_34O
source $libdir/make_tracks.tcl
source $libdir/setRC.tcl
set_wire_rc -signal -layer metal3
set_wire_rc -clock -layer metal5
place_pins -hor_layers metal5 -ver_layers metal6
global_placement -density 0.30
estimate_parasitics -placement
repair_design -slew_margin 20 -cap_margin 20
detailed_placement
check_placement -verbose
set_routing_layers -signal metal2-metal6 -clock metal4-metal6
set_global_routing_layer_adjustment metal2-metal6 0.30
proc assert_only_ideal_clock_above_cutoff {} {
  set excluded {}
  foreach net [[ord::get_db_block] getNets] {
    set count [expr {[llength [$net getITerms]]+[llength [$net getBTerms]]}]
    if {$count > 2500} {lappend excluded [$net getName]}
  }
  if {[lsort $excluded] ne {clk}} {error "Unexpected excluded nets: $excluded"}
  puts "SIGNAL_ROUTE_AUDIT: only clk exceeds 2500 terminals"
}
assert_only_ideal_clock_above_cutoff
global_route -guide_file $out/route.guide -congestion_iterations 50 -skip_large_fanout_nets 2500
estimate_parasitics -global_routing
global_route -start_incremental -skip_large_fanout_nets 2500
repair_design -slew_margin 20 -cap_margin 20
detailed_placement
assert_only_ideal_clock_above_cutoff
global_route -end_incremental -skip_large_fanout_nets 2500
estimate_parasitics -global_routing
report_design_area
report_worst_slack -max
report_tns
report_checks -path_delay max -group_path_count 5 -format full_clock_expanded
report_check_types -max_slew -max_capacitance -max_fanout -violators
set paths [find_timing_paths -path_delay max -group_path_count 1]
set worst_slack NA
if {[llength $paths] > 0} {set worst_slack [get_property [lindex $paths 0] slack]}
set regpaths [find_timing_paths -from [all_registers -output_pins] -to [all_registers -data_pins] -path_delay max -group_path_count 1]
set register_slack NA
if {[llength $regpaths] > 0} {set register_slack [get_property [lindex $regpaths 0] slack]}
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
puts $stream "{\"cell_area_um2\":$area,\"cell_count\":$cells,\"clock_period_ns\":10.0,\"worst_slack_ns\":\"$worst_slack\",\"register_slack_ns\":\"$register_slack\",\"die_width_um\":$width,\"die_height_um\":$height,\"clock_tree\":\"ideal; no CTS\",\"parasitics\":\"global-route estimate\"}"
close $stream
write_db $out/placed_routed.odb
write_verilog $out/physical.v
write_sdc $out/constraints.sdc
exit
