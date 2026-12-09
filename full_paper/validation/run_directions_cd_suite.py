"""One-shot queued C recovery and D compiled-cost screen on the same GPU."""
import json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def wait_ledger(name,count):
    while True:
        p=ROOT/'validation/results'/(name+'.jsonl')
        rows=[json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []
        latest={json.dumps(r['config'],sort_keys=True):r for r in rows}
        if any(r['status']=='failed' for r in latest.values()):raise RuntimeError(name+' needs failure review')
        if sum(r['status']=='completed' for r in latest.values())==count:return
        time.sleep(15)

def execute(script,args,log):
    print('START',script,args,flush=True)
    with log.open('a',encoding='utf8') as f:
        subprocess.run([sys.executable,'-X','utf8','-u',script,*args],cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,check=True)
    print('DONE',script,args,flush=True)

wait_ledger('direction_b',6)
logs=ROOT/'validation/logs/directions_cd';logs.mkdir(exist_ok=True)
for mode in ['graph','cc','hybrid']:
    execute('validation/run_direction_c.py',['--mode',mode],logs/f'c_{mode}.log')
execute('validation/run_direction_d.py',['--prepare'],logs/'d_prepare.log')
while True:
    records=[json.loads(p.read_text()) for p in (ROOT/'validation/results/shared_selection_hw').glob('*/record.json')]
    if any('failed' in r['status'] for r in records):raise RuntimeError('Shared hardware requires failure review')
    if len(records)==6 and all(r['status']=='completed' for r in records):break
    time.sleep(15)
execute('validation/run_direction_d.py',[],logs/'d_evaluation.log')
