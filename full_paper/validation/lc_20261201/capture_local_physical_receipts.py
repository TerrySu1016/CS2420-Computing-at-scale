"""Preserve finished local physical-flow evidence before reaping its parents."""
import hashlib,json,subprocess
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'validation/results/lc_20261201/column_cost'

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for data in iter(lambda:f.read(4*2**20),b''):h.update(data)
    return h.hexdigest()

def main():
    r=subprocess.run(['wsl','-d','Ubuntu','--','python3','/mnt/d/CS2420/Project/validation/lc_20261201/local_physical_state.py'],check=True,capture_output=True,text=True)
    states=json.loads(r.stdout)
    assert all(s['finished'] and s['exit_code']==0 for s in states)
    tool=subprocess.run(['wsl','-d','Ubuntu','--','sha256sum','/usr/bin/openroad'],check=True,capture_output=True,text=True).stdout.split()[0]
    expected=json.loads((OUT/'physical_runtime_manifest.json').read_text())['runtime']['/usr/bin/openroad']
    assert tool==expected
    for state in states:
        directory=OUT/f"r128_f{state['format']}"
        state['files']={name:{'bytes':(directory/name).stat().st_size,'sha256':sha(directory/name)} for name in
                        ('mapped.v','physical.tcl','physical.log','physical_metrics.json','physical.v','placed_routed.odb')}
        state['physical']=json.loads((directory/'physical_metrics.json').read_text())
        state['stdout_log_scope']='Prefix only: the output directory was relocated while this stdout handle remained open.' if state['format']==0 else 'Complete process stdout.'
        assert state['physical']['clock_period_ns']==10 and state['physical']['die_side_um']==1742
    receipt={'status':'completed','captured_utc':datetime.now(timezone.utc).isoformat(),'openroad_sha256':tool,'results':states,
             'scope':'Exit statuses, completed netlists, metrics and ODBs are preserved. The dense stdout prefix is incomplete; final physical outputs and exit status are available.'}
    (OUT/'local_physical_receipts.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps({'status':receipt['status'],'formats':[s['format'] for s in states]}))

if __name__=='__main__':main()
