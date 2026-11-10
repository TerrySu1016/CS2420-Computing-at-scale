"""Eight fixed circuits on a common wider bank layout; two independent jobs."""
import concurrent.futures,json,math,os,time
from pathlib import Path
from run_fp_mac import ROOT,run,sha

BASE=ROOT/'validation/results/selection_physical_v3'

def main():
    families=[('shared_selection_hw',[(1,1),(2,1),(2,4),(2,8),(2,16),(2,32)]),
              ('predecode_control_hw',[(1,1),(2,1)])]
    records=[]
    for family,cases in families:
        for alpha,k in cases:
            out=ROOT/'validation/results'/family/f'a{alpha}_k{k}'
            r=json.loads((out/'record.json').read_text())
            assert r['rtl_simulation']==r['mapped_simulation']=='passed'
            assert r['status'] in ['logic_completed','completed']
            records.append((out,r))
    width=math.ceil(math.sqrt(max(r['synthesis']['area'] for _,r in records[:6])/(8*.25)))+8
    height=8*(width-8)+8;assert (width,height)==(284,2216)
    BASE.mkdir(exist_ok=True)
    original=ROOT/'validation/results/selection_physical_v2/flow.tcl'
    flow=BASE/'flow.tcl';flow.write_bytes(original.read_bytes())
    protocol=ROOT/'hardware/SELECTION_BANK_LAYOUT_PROTOCOL.md'
    paths=[Path(__file__),ROOT/'hardware/run_fp_mac.py',flow,protocol,original,
           ROOT/'hardware/SELECTION_PHYSICAL_V2_PROTOCOL.md']
    paths += [ROOT/'validation/results'/family/'launch.json' for family,_ in families]
    paths += [out/'mapped.v' for out,_ in records]
    sources={str(p.relative_to(ROOT)):sha(p) for p in paths}
    launch=BASE/'launch.json'
    if launch.exists():assert json.loads(launch.read_text())['source_sha256']==sources
    else:launch.write_text(json.dumps({'created_unix':time.time(),'source_sha256':sources,'clock_ns':10,
        'width_um':width,'height_um':height,'max_concurrent_cases':2,'openroad_threads_per_case':2,
        'physical_experiment_version':'bank_aspect8','clock_route':'excluded ideal clk only'},indent=2))
    pending=[]
    for out,r in records:
        if r['status']=='completed':assert r['physical_launch_sha256']==sha(launch)
        else:pending.append(out)
    def execute(out):
        r=json.loads((out/'record.json').read_text());assert r['status']=='logic_completed'
        print('BANK PHYSICAL START',out.parent.name,out.name,flush=True)
        env={**os.environ,'CC_HW_OUT':str(out),'CC_HW_WIDTH':str(width),'CC_HW_HEIGHT':str(height),'CC_HW_ROOT':str(ROOT)}
        try:
            run(['openroad','-exit',flow],out/'openroad.log',env=env,timeout=1800)
            assert (out/'openroad.log').read_text().count('SIGNAL_ROUTE_AUDIT: only clk exceeds 2500 terminals')==2
            r['physical']=json.loads((out/'physical_metrics.json').read_text())
            r.update(status='completed',finished_unix=time.time(),physical_flow_sha256=sha(flow),
                physical_launch_sha256=sha(launch),physical_protocol_sha256=sha(protocol),
                physical_experiment_version='bank_aspect8',
                physical_clock_route='excluded ideal clk only; CTS and physical clock costs unmeasured')
        except Exception as error:
            r.update(status='physical_failed',error=repr(error))
            (out/'record.json').write_text(json.dumps(r,indent=2));raise
        (out/'record.json').write_text(json.dumps(r,indent=2))
        print('BANK PHYSICAL DONE',out.parent.name,out.name,r['physical'],flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        for future in concurrent.futures.as_completed([pool.submit(execute,out) for out in pending]):future.result()

if __name__=='__main__':main()
