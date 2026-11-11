"""WSL: preserve and repair completed physical flows with identical margins."""
import json,os,time,traceback
from pathlib import Path
from run_fp_mac import ROOT,run,sha,LIB

base=ROOT/'validation/results/connected_predecode_hold'
if base.exists():raise RuntimeError('Preserve post-route extension')
base.mkdir()
flow=ROOT/'hardware/post_route_hold_flow.tcl'
paths=[Path(__file__),flow,ROOT/'hardware/POST_ROUTE_HOLD_EXTENSION.md',ROOT/'hardware/CONNECTED_PREDECODE_PROTOCOL.md',ROOT/'hardware/run_fp_mac.py']
sources={str(p.relative_to(ROOT)):sha(p) for p in paths}
for p in paths:
    dst=ROOT/'validation/source_snapshots'/(sha(p)+p.suffix)
    if dst.exists():assert dst.read_bytes()==p.read_bytes()
    else:dst.write_bytes(p.read_bytes())
parents = [(f'k{k}_a{a}',ROOT/f'validation/results/connected_predecode/k{k}_a{a}') for k in [4,8] for a in [1,2]]
for label,parent in parents:
    p=parent/'record.json'
    while True:
        if p.exists():
            r=json.loads(p.read_text())
            if r['status'] not in ['logic_completed']:break
        time.sleep(15)
    if r['status']!='completed':raise RuntimeError('Inspect incomplete parent '+label)
    out=base/label;out.mkdir()
    rec={'source_sha256':sources,'parent_record_sha256':sha(p),'parent_directory':str(parent.relative_to(ROOT)),
        'parent_database_sha256':sha(parent/'placed_routed.odb'),'parent_sdc_sha256':sha(parent/'constraints.sdc'),
        'liberty_sha256':sha(LIB),'started_unix':time.time(),'label':label}
    try:
        print('POST ROUTE HOLD START',label,flush=True)
        env={**os.environ,'CC_HW_ROOT':str(ROOT),'CC_HW_PARENT':str(parent),'CC_HW_OUT':str(out)}
        run(['openroad','-exit',flow],out/'openroad.log',env=env,timeout=3600)
        metrics=json.loads((out/'physical_metrics.json').read_text())
        log=(out/'openroad.log').read_text()
        section=log.split('FINAL_ELECTRICAL_CHECKS_BEGIN\n')[1].split('FINAL_ELECTRICAL_CHECKS_END')[0]
        electrical='VIOLATED' not in section and 'violated' not in section
        rec.update(status='completed',physical=metrics,electrical_report=section,
            electrical_checks_passed=electrical,
            timing_closed=metrics['setup_slack_ns']>=0 and metrics['hold_slack_ns']>=0 and electrical,
            physical_netlist_sha256=sha(out/'physical.v'))
    except Exception as exc:
        rec.update(status='failed',error=repr(exc),traceback=traceback.format_exc());traceback.print_exc()
    rec['finished_unix']=time.time();(out/'record.json').write_text(json.dumps(rec,indent=2)+'\n')
    if rec['status']!='completed':raise RuntimeError('Post-route failure preserved '+label)
    print('POST ROUTE HOLD DONE',label,rec['timing_closed'],rec['physical'],flush=True)
