"""Complete the fixed batch transfer after all stronger baseline runs."""
import json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
while True:
    records=[]
    for seed in [0,1,2]:
        p=ROOT/f'validation/results/opt350_head_ffn_seed{seed}.json'
        if p.exists():
            r=json.loads(p.read_text())
            if r['status']=='failed':raise RuntimeError('Inspect stronger baseline failure')
            records.append(r)
    if len(records)==3 and all(r['status']=='completed' for r in records):break
    time.sleep(20)
directory=ROOT/'validation/logs/opt350_batch_transfer';directory.mkdir()
for seed in [0,1,2]:
    with (directory/f'seed{seed}.log').open('w',encoding='utf8') as stream:
        result=subprocess.run([sys.executable,'-X','utf8','-u','validation/run_opt350_batch_transfer.py',
            '--seed',str(seed)],cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT)
    if result.returncode:raise RuntimeError('Inspect batch transfer failure '+str(seed))
    print('BATCH TRANSFER SEED DONE',seed,flush=True)
