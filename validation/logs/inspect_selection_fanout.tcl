set root /mnt/d/CS2420/Project
read_lef $root/.cache/proposalc/hardware/nangate45/lef/NangateOpenCellLibrary.tech.lef
read_lef $root/.cache/proposalc/hardware/nangate45/lef/NangateOpenCellLibrary.macro.mod.lef
read_liberty $root/.cache/proposalc/hardware/nangate45/lib/NangateOpenCellLibrary_typical.lib
read_verilog $root/validation/results/shared_selection_hw/a1_k1/mapped.v
link_design fp16_shared_selection
set high {}
foreach net [[ord::get_db_block] getNets] {
  set n [expr {[llength [$net getITerms]]+[llength [$net getBTerms]]}]
  if {$n > 100} {lappend high [list $n [$net getName] [$net getSigType]]}
}
puts [lrange [lsort -integer -decreasing -index 0 $high] 0 19]
exit
