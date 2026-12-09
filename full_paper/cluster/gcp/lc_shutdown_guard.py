"""Prevent the finite GPU worker from powering off unfinished CPU synthesis."""
import json,os,signal,subprocess,time
from pathlib import Path
BASE=Path('/opt/cc-research/lc-20261201-seed2')
STATE=BASE/'output/hardware_shutdown_guard.json'

def read(p):
    try:return json.loads(p.read_text())
    except (FileNotFoundError,json.JSONDecodeError):return {}

def save(state):
    temporary=STATE.with_suffix('.tmp');temporary.write_text(json.dumps(state,indent=2)+'\n');temporary.replace(STATE)

def main():
    deadline=time.monotonic()+5400;paused=None
    state={'status':'watching','scope':'Orchestrator only; scientific child processes remain running.'};save(state)
    while time.monotonic()<deadline:
        hw=read(BASE/'output/hardware128/status.json')
        if hw.get('status')=='completed':
            if paused:
                assert b'/output/worker.py' in (Path('/proc')/str(paused)/'cmdline').read_bytes()
                os.kill(paused,signal.SIGCONT)
            state.update(status='completed',hardware_completed=True,resumed_pid=paused,finished_unix=time.time());save(state);return
        shard=read(BASE/'output/research/shard.json')
        jobs=shard.get('jobs',[])
        if not paused and jobs and jobs[-1]['name']=='opt1.3b_lc_r0.75_s2_g1':
            pid=int(subprocess.check_output(['systemctl','show','lc-seed2-worker-20261201','-p','MainPID','--value']))
            assert pid>1 and b'/output/worker.py' in (Path('/proc')/str(pid)/'cmdline').read_bytes()
            os.kill(pid,signal.SIGSTOP);paused=pid
            state.update(status='waiting_for_cpu_synthesis',paused_pid=pid,paused_unix=time.time());save(state)
        if hw.get('status')=='failed':
            state.update(hardware_error=hw.get('error'));save(state)
        time.sleep(10)
    state.update(status='deadline_reached',note='Independent VM deadline remains in force. Inspect unfinished hardware before resuming orchestrator.');save(state)
    raise TimeoutError(state)

if __name__=='__main__':main()
