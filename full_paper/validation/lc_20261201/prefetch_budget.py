"""Fill GPU idle periods during CPU pairing without duplicating endpoints.

The worker uses the runner's endpoint locks and a strict allocator memory cap;
the regular campaign will either reuse each result or wait for the same lock.
"""
import os,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
OUT=Path('/opt/cc-research/lc-20261201-opt350/output/followup13')
CODE="import runpy,torch; torch.cuda.set_per_process_memory_fraction(.22); runpy.run_path('validation/lc_20261201/run.py',run_name='__main__')"

def main():
    for method in ('cc','lc'):
        cmd=[sys.executable,'-u','-c',CODE,'--model','1.3b','--seed','0','--rho','.75','--method',method,
             '--fresh-moments','--batch-rows','8','--output',str(OUT)]
        with (OUT/f'prefetch_seed0_{method}75.log').open('a') as log:
            r=subprocess.run(cmd,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,timeout=5400)
        print('PREFETCH',method,r.returncode,flush=True)
        if r.returncode:break  # The normal queue can retry a failed prefetch.

if __name__=='__main__':main()
