"""Complete identical local physical flows with at most two concurrent jobs."""
import concurrent.futures,hashlib,json,math,os,signal,subprocess,time,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'validation/results/lc_20261201/column_cost'
PARENT=5323;EXISTING_CHILD=5329

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    parent=Path('/proc')/str(PARENT);child=Path('/proc')/str(EXISTING_CHILD)
    assert b'validation/lc_20261201/resume_columns.py' in (parent/'cmdline').read_bytes()
    assert b'r128_f0/physical.tcl' in (child/'cmdline').read_bytes()
    assert (child/'stat').read_text().split(') ',1)[1].split()[1]==str(PARENT)
    os.kill(PARENT,signal.SIGSTOP)
    state=json.loads((OUT/'result.json').read_text());assert state['status']=='running'
    rows=[r for r in state['results'] if r['rows']==128];assert len(rows)==4
    side=math.ceil(math.sqrt(max(r['synthesis']['area'] for r in rows)/.25))+10
    state.update(physical_parallel_source_sha256=sha(Path(__file__)),physical_max_concurrent_jobs=2)
    state['execution_amendment']+=' Physical estimates use two concurrent local jobs with unchanged scripts, tool, clock and common floorplan; the already-running dense flow is retained.'
    def save():
        p=OUT/'parallel_result.tmp';p.write_text(json.dumps(state,indent=2)+'\n');p.replace(OUT/'result.json')
    save()
    def job(fmt):
        d=OUT/f'r128_f{fmt}'
        if fmt==0:
            until=time.monotonic()+5400
            while child.exists():
                parts=(child/'stat').read_text().split(') ',1)[1].split()
                if parts[0]=='Z':assert int(parts[-1])==0;break
                if time.monotonic()>until:raise TimeoutError('Existing dense physical flow')
                time.sleep(5)
        else:
            assert not (d/'physical_metrics.json').exists()
            flow=(OUT/'r128_f0/physical.tcl').read_text()
            (d/'physical.tcl').write_text(flow)
            assert sha(d/'physical.tcl')==sha(OUT/'r128_f0/physical.tcl')
            print('START PHYSICAL',fmt,side,flush=True)
            with (d/'physical.log').open('w') as log:
                subprocess.run(['openroad','-exit',str(d/'physical.tcl')],
                    env={**os.environ,'CC_HW_OUT':str(d),'CC_HW_SIDE':str(side)},
                    stdout=log,stderr=subprocess.STDOUT,check=True,timeout=5400)
        assert (d/'physical.v').exists() and (d/'placed_routed.odb').exists()
        metrics=json.loads((d/'physical_metrics.json').read_text())
        assert metrics['clock_period_ns']==10.0 and metrics['die_side_um']==side
        print('DONE PHYSICAL',fmt,metrics['cell_area_um2'],flush=True)
        return fmt,metrics
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            futures={pool.submit(job,fmt):fmt for fmt in (0,1,2,3)}
            for future in concurrent.futures.as_completed(futures):
                fmt,metrics=future.result();next(r for r in rows if r['format']==fmt)['physical']=metrics;save()
        assert len(state['results'])==12 and all('physical' in r for r in state['results'])
        assert (parent/'stat').read_text().split(') ',1)[1].split()[0] in ('T','t')
        os.kill(PARENT,signal.SIGKILL)
        state.update(status='completed',replaced_orchestrator_pid=PARENT)
    except Exception as exc:
        state.update(status='failed',error=repr(exc),traceback=traceback.format_exc());raise
    finally:save()

if __name__=='__main__':main()
