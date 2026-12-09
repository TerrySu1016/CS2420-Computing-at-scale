"""Preserve active EDA children while extending their finite monitoring budget."""
import argparse,importlib.util,json,os,signal,subprocess,sys,time
from pathlib import Path
BASE=Path('/opt/lc-physical');OUT=BASE/'output'

def state(pid):
    p=Path('/proc')/str(pid)
    fields=(p/'stat').read_text().split(') ',1)[1].split()
    return {'pid':pid,'state':fields[0],'parent':int(fields[1]),'start_ticks':int(fields[19]),
            'exit_code':int(fields[-1]),'command':(p/'cmdline').read_bytes().replace(b'\0',b' ').decode()}

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--probe',action='store_true');parser.add_argument('--probe-child',action='store_true')
    parser.add_argument('--ready');parser.add_argument('--run',action='store_true');a=parser.parse_args()
    OUT.mkdir(exist_ok=True)
    if a.probe_child:
        with (OUT/'guard_probe_child.log').open('w') as log:
            p=subprocess.Popen([sys.executable,'-c','import time; time.sleep(1)'],stdout=log,stderr=subprocess.STDOUT)
            Path(a.ready).write_text(str(p.pid));start=time.monotonic()
            p.communicate(timeout=2)
            assert p.returncode==0
        print(json.dumps({'returncode':p.returncode,'elapsed':time.monotonic()-start}));return
    if a.probe:
        ready=OUT/f'guard_probe_{os.getpid()}.ready'
        p=subprocess.Popen([sys.executable,__file__,'--probe-child','--ready',str(ready)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        until=time.monotonic()+10
        while not ready.exists():
            assert time.monotonic()<until
            time.sleep(.02)
        time.sleep(.2);os.kill(p.pid,signal.SIGSTOP)
        time.sleep(3)
        assert state(int(ready.read_text()))['state']=='Z'
        os.kill(p.pid,signal.SIGCONT);stdout,stderr=p.communicate(timeout=10)
        assert p.returncode==0,(stdout,stderr)
        record=json.loads(stdout);assert record['elapsed']>2
        record.update(status='passed',python=sys.version)
        (OUT/'timeout_guard_probe.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps(record));return
    assert a.run
    probe=json.loads((OUT/'timeout_guard_probe.json').read_text());assert probe['status']=='passed' and probe['python']==sys.version
    parent=state(1507);children=[state(p) for p in (1529,1530)]
    assert '/opt/lc-physical/worker.py' in parent['command']
    assert json.loads((OUT/'status.json').read_text())['jobs']==[]
    for fmt,r in zip((2,3),children):
        assert r['parent']==1507 and r['state']!='Z' and f'r128_f{fmt}/physical.tcl' in r['command']
    spec=importlib.util.spec_from_file_location('original_lc_worker',BASE/'worker.py')
    worker=importlib.util.module_from_spec(spec);spec.loader.exec_module(worker)
    record={'status':'waiting_for_existing_children','started_unix':time.time(),'parent':parent,'children':children,
            'probe':probe,'scope':'Only the Python timeout monitor is paused. Exact OpenROAD child processes continue; no design or estimator setting changes.'}
    def save():
        data=(json.dumps(record,indent=2)+'\n').encode();(OUT/'timeout_guard.json').write_bytes(data);worker.put('timeout_guard.json',data)
    save();os.kill(1507,signal.SIGSTOP)
    try:
        deadline=time.monotonic()+5700
        while True:
            current=[state(r['pid']) for r in children]
            assert all(r['start_ticks']==old['start_ticks'] for r,old in zip(current,children))
            if all(r['state']=='Z' for r in current):break
            if time.monotonic()>deadline:raise TimeoutError('Extended finite EDA budget exhausted')
            time.sleep(10)
        assert all(r['exit_code']==0 for r in current),current
        record.update(status='completed',finished_unix=time.time(),completed_children=current)
    except Exception as exc:
        record.update(status='failed',error=repr(exc));raise
    finally:
        try:save()
        finally:
            assert state(1507)['start_ticks']==parent['start_ticks']
            os.kill(1507,signal.SIGCONT)

if __name__=='__main__':main()
