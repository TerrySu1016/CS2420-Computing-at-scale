"""Execute remaining independent cases of the already frozen physical flow.

Use only after the sequential executor has stopped. Two independent OpenROAD
processes each retain the frozen two-thread setting; circuit inputs and flow
are unchanged. Completed cases are never rerun.
"""
import concurrent.futures,json,os,time
from pathlib import Path
from run_fp_mac import ROOT,run,sha

BASE=ROOT/'validation/results/selection_physical_v2'

def main():
    launch=BASE/'launch.json';definition=json.loads(launch.read_text())
    for name,h in definition['source_sha256'].items():assert sha(ROOT/name)==h,name
    source=Path(__file__);execution=BASE/'parallel_execution_launch.json'
    evidence={'physical_launch_sha256':sha(launch),'source_sha256':sha(source),
              'helper_sha256':sha(ROOT/'hardware/run_fp_mac.py'),'max_concurrent_cases':2,
              'openroad_threads_per_case':2}
    if execution.exists():assert json.loads(execution.read_text())['definition']==evidence
    else:execution.write_text(json.dumps({'created_unix':time.time(),'definition':evidence},indent=2))
    pending=[]
    for family,cases in [('shared_selection_hw',[(1,1),(2,1),(2,4),(2,8),(2,16),(2,32)]),
                         ('predecode_control_hw',[(1,1),(2,1)])]:
        for alpha,k in cases:
            out=ROOT/'validation/results'/family/f'a{alpha}_k{k}'
            r=json.loads((out/'record.json').read_text())
            assert r['rtl_simulation']==r['mapped_simulation']=='passed'
            if r['status']=='completed':
                assert r['physical_launch_sha256']==sha(launch);continue
            assert r['status']=='logic_completed','A failed physical case requires explicit review'
            pending.append(out)
    def execute(out):
        r=json.loads((out/'record.json').read_text());assert r['status']=='logic_completed'
        print('PARALLEL PHYSICAL START',out.parent.name,out.name,flush=True)
        env={**os.environ,'CC_HW_OUT':str(out),'CC_HW_WIDTH':str(definition['width_um']),
             'CC_HW_HEIGHT':str(definition['height_um']),'CC_HW_ROOT':str(ROOT)}
        try:
            run(['openroad','-exit',BASE/'flow.tcl'],out/'openroad.log',env=env,timeout=1800)
            assert (out/'openroad.log').read_text().count('SIGNAL_ROUTE_AUDIT: only clk exceeds 2500 terminals')==2
            r['physical']=json.loads((out/'physical_metrics.json').read_text())
            r.update(status='completed',finished_unix=time.time(),physical_flow_sha256=sha(BASE/'flow.tcl'),
                physical_launch_sha256=sha(launch),physical_protocol_sha256=sha(ROOT/'hardware/SELECTION_PHYSICAL_V2_PROTOCOL.md'),
                physical_clock_route='excluded ideal clk only; CTS and physical clock costs unmeasured',
                physical_executor_launch_sha256=sha(execution))
        except Exception as error:
            r.update(status='physical_failed',error=repr(error))
            (out/'record.json').write_text(json.dumps(r,indent=2));raise
        (out/'record.json').write_text(json.dumps(r,indent=2))
        print('PARALLEL PHYSICAL DONE',out.parent.name,out.name,r['physical'],flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        for future in concurrent.futures.as_completed([pool.submit(execute,out) for out in pending]):future.result()

if __name__=='__main__':main()
