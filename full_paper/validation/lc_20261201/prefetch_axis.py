"""Run the 1.3B stronger axis control after the seed-0 LC prefetch releases RAM."""
import json,runpy,sys,time
from pathlib import Path
import torch
OUT=Path('/opt/cc-research/lc-20261201-opt350/output/followup13')
torch.cuda.set_per_process_memory_fraction(.22)
until=time.monotonic()+6000
while True:
    p=OUT/'opt1.3b_lc_r0.75_s0_g41.json'
    state=json.loads(p.read_text()) if p.exists() else {}
    if state.get('status')=='completed' and torch.cuda.mem_get_info()[0]>14*2**30:break
    if state.get('status')=='failed' or time.monotonic()>until:raise RuntimeError('LC prefetch not ready or GPU memory unavailable')
    time.sleep(10)
sys.argv=['validation/lc_20261201/run.py','--model','1.3b','--seed','0','--rho','.75','--method','cc_axis',
          '--fresh-moments','--batch-rows','8','--output',str(OUT)]
runpy.run_path(sys.argv[0],run_name='__main__')
