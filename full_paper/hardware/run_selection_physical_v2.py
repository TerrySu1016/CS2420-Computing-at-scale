"""Common signal-only routing for eight unchanged, validated logic controls."""
import json,math,os,time
from pathlib import Path
from run_fp_mac import ROOT,run,sha

def main():
    families=[('shared_selection_hw',[(1,1),(2,1),(2,4),(2,8),(2,16),(2,32)]),
              ('predecode_control_hw',[(1,1),(2,1)])]
    records=[]
    for family,cases in families:
        for alpha,k in cases:
            out=ROOT/'validation/results'/family/f'a{alpha}_k{k}'
            record=json.loads((out/'record.json').read_text())
            assert record['status'] in ['logic_completed','completed','physical_failed']
            assert record['rtl_simulation']==record['mapped_simulation']=='passed'
            records.append((out,record))
    width=math.ceil(math.sqrt(max(r['synthesis']['area'] for _,r in records[:6])/(32*.25)))+8
    height=32*(width-8)+8
    assert (width,height)==(146,4424)
    base=ROOT/'validation/results/selection_physical_v2';base.mkdir(exist_ok=True)
    original=ROOT/'validation/results/shared_selection_hw/physical_flow.tcl'
    flow=original.read_text()
    check='''proc assert_only_ideal_clock_above_cutoff {} {
  set excluded {}
  foreach net [[ord::get_db_block] getNets] {
    set count [expr {[llength [$net getITerms]]+[llength [$net getBTerms]]}]
    if {$count > 2500} {lappend excluded [$net getName]}
  }
  if {[lsort $excluded] ne {clk}} {error "Unexpected excluded nets: $excluded"}
  puts "SIGNAL_ROUTE_AUDIT: only clk exceeds 2500 terminals"
}
assert_only_ideal_clock_above_cutoff
'''
    anchor='global_route -guide_file $out/route.guide -congestion_iterations 50'
    assert flow.count(anchor)==1
    flow=flow.replace(anchor,check+anchor+' -skip_large_fanout_nets 2500')
    flow=flow.replace('global_route -start_incremental','global_route -start_incremental -skip_large_fanout_nets 2500')
    flow=flow.replace('global_route -end_incremental','assert_only_ideal_clock_above_cutoff\nglobal_route -end_incremental -skip_large_fanout_nets 2500')
    flow_path=base/'flow.tcl';flow_path.write_text(flow)
    protocol=ROOT/'hardware/SELECTION_PHYSICAL_V2_PROTOCOL.md'
    sources={str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),flow_path,protocol,original]}
    for family,_ in families:
        p=ROOT/'validation/results'/family/'launch.json';sources[str(p.relative_to(ROOT))]=sha(p)
    for out,_ in records:sources[str((out/'mapped.v').relative_to(ROOT))]=sha(out/'mapped.v')
    launch=base/'launch.json'
    if launch.exists():assert json.loads(launch.read_text())['source_sha256']==sources
    else:launch.write_text(json.dumps({'created_unix':time.time(),'source_sha256':sources,'clock_ns':10,
        'width_um':width,'height_um':height,'clock_route':'excluded ideal clk only'},indent=2))
    for out,record in records:
        if record.get('physical_launch_sha256')==sha(launch) and record['status']=='completed':continue
        assert record['status']!='completed','Do not replace a completed physical measurement'
        print('SIGNAL PHYSICAL START',out.parent.name,out.name,flush=True)
        env={**os.environ,'CC_HW_OUT':str(out),'CC_HW_WIDTH':str(width),'CC_HW_HEIGHT':str(height),'CC_HW_ROOT':str(ROOT)}
        try:
            run(['openroad','-exit',flow_path],out/'openroad.log',env=env,timeout=1800)
            log=(out/'openroad.log').read_text()
            assert log.count('SIGNAL_ROUTE_AUDIT: only clk exceeds 2500 terminals')==2
            record['physical']=json.loads((out/'physical_metrics.json').read_text())
            record.update(status='completed',finished_unix=time.time(),physical_flow_sha256=sha(flow_path),
                physical_launch_sha256=sha(launch),physical_protocol_sha256=sha(protocol),
                physical_clock_route='excluded ideal clk only; CTS and physical clock costs unmeasured')
        except Exception as error:
            record.update(status='physical_failed',error=repr(error))
            (out/'record.json').write_text(json.dumps(record,indent=2));raise
        (out/'record.json').write_text(json.dumps(record,indent=2))
        print('SIGNAL PHYSICAL DONE',out.parent.name,out.name,record['physical'],flush=True)

if __name__=='__main__':main()
