"""Run a supplied frozen experiment list serially on the local GPU."""
import json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
launch_path=sys.argv[1];launch=json.loads((ROOT/launch_path).read_text())
logs=ROOT/'validation/logs/cheap_selection';logs.mkdir(parents=True,exist_ok=True)
for i,config in enumerate(launch['plans']):
    log=logs/f'{Path(launch_path).stem}_{i}.log'
    print('START',i,config,flush=True)
    with log.open('a') as out:
        r=subprocess.run([sys.executable,str(ROOT/'validation/run_cheap_selection.py'),'--launch',launch_path,'--index',str(i)],cwd=ROOT,stdout=out,stderr=subprocess.STDOUT)
    if r.returncode:raise RuntimeError(f'Failed child {i}; inspect {log}')
    print('DONE',i,config,flush=True)
