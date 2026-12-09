"""Finish fixed-c ablations alongside the finite 1.3B main queue."""
import json,subprocess,sys,time
from datetime import datetime
from pathlib import Path
import torch
OUT=Path('/opt/cc-research/lc-20261201-opt350/output/followup13')
CODE="import runpy,torch; torch.cuda.set_per_process_memory_fraction(.22); runpy.run_path('validation/lc_20261201/run.py',run_name='__main__')"

def read(p):return json.loads(p.read_text()) if p.exists() else {}
def left():return datetime.fromisoformat(read(OUT/'execution_deadline.json')['stop_scientific_work_utc']).timestamp()-time.time()

for seed in (0,1,2):
    name=f'opt1.3b_lc_r0.75_s{seed}_g1.json'
    if read(OUT/name).get('status')=='completed':continue
    while True:
        if left()<120:raise TimeoutError('Finite scientific deadline reached')
        axis=read(OUT/'opt1.3b_cc_axis_r0.75_s0_g41.json')
        cc=read(OUT/f'opt1.3b_cc_r0.75_s{seed}_g41.json')
        if axis.get('status')=='completed' and cc.get('status')=='completed' and torch.cuda.mem_get_info()[0]>14*2**30:break
        time.sleep(10)
    print('FIXED PREFETCH',seed,flush=True)
    cmd=[sys.executable,'-u','-c',CODE,'--model','1.3b','--seed',str(seed),'--rho','.75','--method','lc',
         '--points','1','--fresh-moments','--batch-rows','8','--output',str(OUT)]
    with (OUT/f'prefetch_fixed_seed{seed}.log').open('a') as log:
        r=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,timeout=max(60,left()))
    if r.returncode:raise RuntimeError(f'Fixed prefetch {seed} failed with {r.returncode}')
print('FIXED PREFETCH COMPLETED',flush=True)
