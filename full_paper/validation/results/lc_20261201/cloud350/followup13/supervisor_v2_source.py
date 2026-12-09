"""Guest-only, noninterrupting handoff of the finite LC experiment queue.

The current scientific child finishes normally. Stopped orchestration parents
are replaced; a completed 350M barrier is released only after the new queue.
The independent GCE four-hour STOP and guest poweroff timer remain in force.
"""
import json,os,signal,subprocess,sys,time,traceback
from datetime import datetime,timezone
from pathlib import Path
BASE=Path('/opt/cc-research/lc-20261201-opt350')
WORK=BASE/'followup';SRC=WORK/'source';OUT=BASE/'output/followup13'
PY=Path('/opt/cc-research/cc-grouping-20261121a/venv/bin/python')
DEADLINE=OUT/'execution_deadline.json'

def write(path,obj):
    p=path.with_suffix('.tmp');p.write_text(json.dumps(obj,indent=2)+'\n');p.replace(path)
def args(pid):return (Path('/proc')/str(pid)/'cmdline').read_bytes().split(b'\0')
def children(pid):
    result=[]
    for p in Path('/proc').glob('[0-9]*'):
        try:
            stat=(p/'stat').read_text().split(') ',1)[1].split()
            if int(stat[1])==pid:result.append(int(p.name))
        except (FileNotFoundError,ProcessLookupError):pass
    return result
def finished(pid):
    p=Path('/proc')/str(pid)/'stat'
    return not p.exists() or p.read_text().split(') ',1)[1].split()[0]=='Z'
def send(pid,sig):
    try:os.kill(pid,sig)
    except ProcessLookupError:pass
def seconds_left():return datetime.fromisoformat(json.loads(DEADLINE.read_text())['stop_scientific_work_utc']).timestamp()-time.time()

def main():
    assert not (WORK/'supervisor_v2_started.json').exists()
    # Identify only this task's supervisors from the systemd unit and parent tree.
    shell=int(subprocess.check_output(['systemctl','show','lc-followup-20261201.service','--property=MainPID','--value']))
    assert str(WORK/'run.sh').encode() in args(shell)
    campaign=next(pid for pid in children(shell) if b'validation/lc_20261201/campaign.py' in args(pid))
    main350=next(int(p.name) for p in Path('/proc').glob('[0-9]*') if p.is_dir() and (p/'cmdline').exists()
                 and b'validation/lc_20261201/campaign.py\x00--model\x00350m\x00' in (p/'cmdline').read_bytes())
    barrier=next(pid for pid in children(main350) if any(b'/validation/lc_20261201/run.py' in a for a in args(pid)))
    assert json.loads((BASE/'output/research/opt350m_lc_r0.8_s0_g41.json').read_text())['status']=='completed'
    assert not (WORK/'done.json').exists()
    stopped=[];adopted=False
    state=dict(status='handoff_waiting_for_active_scientific_job',started_utc=datetime.now(timezone.utc).isoformat(),
               old_pids=dict(shell=shell,campaign=campaign,main350=main350,barrier=barrier),jobs=[])
    write(WORK/'supervisor_v2_started.json',state);write(OUT/'supervisor_v2.json',state)
    try:
        for pid in (shell,campaign,main350,barrier):send(pid,signal.SIGSTOP);stopped.append(pid)
        active=children(campaign);assert len(active)<=1,active
        state['preserved_scientific_children']=active;write(OUT/'supervisor_v2.json',state)
        while any(not finished(pid) for pid in active):
            if seconds_left()<300:raise TimeoutError('Preserved scientific child exceeded finite deadline')
            time.sleep(10)
        # No live scientific work remains in this unit. SIGKILL avoids the old
        # shell's EXIT trap, which would prematurely release the VM shutdown.
        subprocess.run(['systemctl','kill','--signal=SIGKILL','--kill-whom=all','lc-followup-20261201.service'],check=False)
        adopted=True
        old=OUT/'campaign.json'
        if old.exists():(OUT/'campaign_v1.json').write_bytes(old.read_bytes())
        state['status']='running';state['adopted_utc']=datetime.now(timezone.utc).isoformat();write(OUT/'supervisor_v2.json',state)
        plans=[dict(seed=0,rho=1.,method='dense',points=41)]
        # Same frozen endpoints, ordered for exact cross-budget fit reuse.
        for seed in (0,1,2):
            for rho in (.75,.875,.9):
                for method in ('cc','lc'):plans.append(dict(seed=seed,rho=rho,method=method,points=41))
        for seed in (0,1,2):plans.append(dict(seed=seed,rho=.75,method='lc',points=1))
        state['planned']=plans
        env={**os.environ,'HF_HOME':'/opt/cc-research/cc-grouping-20261121a/huggingface'}
        for i,c in enumerate(plans):
            remaining=seconds_left()
            if remaining<90:state['status']='time_limit';break
            name=f"opt1.3b_{c['method']}_r{c['rho']:g}_s{c['seed']}_g{c['points']}.json"
            existing=json.loads((OUT/name).read_text()) if (OUT/name).exists() else None
            entry=dict(config=c,started_unix=time.time());state['jobs'].append(entry)
            if existing and existing['status']=='completed':entry.update(status='completed',reused_completed_endpoint=True)
            else:
                cmd=[str(PY),'-u','validation/lc_20261201/run.py','--model','1.3b','--fresh-moments','--batch-rows','16','--output',str(OUT)]
                for key,value in c.items():cmd+=['--'+key,str(value)]
                entry['status']='running';write(OUT/'campaign.json',state);write(OUT/'supervisor_v2.json',state)
                with (OUT/f'v2_job_{i:02d}.log').open('a') as log:
                    r=subprocess.run(cmd,cwd=SRC,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=remaining)
                entry.update(status='completed' if r.returncode==0 else 'failed',exit_code=r.returncode)
                if r.returncode:state['status']='failed';break
            entry['finished_unix']=time.time();write(OUT/'campaign.json',state);write(OUT/'supervisor_v2.json',state)
        else:state['status']='completed'
    except Exception as e:state.update(status='failed',error=repr(e),traceback=traceback.format_exc());raise
    finally:
        state['finished_utc']=datetime.now(timezone.utc).isoformat();write(OUT/'supervisor_v2.json',state)
        if adopted:
            write(OUT/'campaign.json',state)
            write(WORK/'done.json',dict(status=state['status'],finished_unix=time.time(),supervisor='v2'))
            send(barrier,signal.SIGCONT)
            until=time.monotonic()+30
            while not finished(barrier) and time.monotonic()<until:time.sleep(1)
            send(main350,signal.SIGCONT)
        else:
            # Installation/preparation failure leaves the original queue intact.
            for pid in reversed(stopped):send(pid,signal.SIGCONT)

if __name__=='__main__':main()
