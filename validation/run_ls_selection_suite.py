"""Execute the frozen eight-run comparison serially; retain every failure."""
import json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
launch=json.loads((ROOT/'validation/ls_selection_launch.json').read_text())
logs=ROOT/'validation/logs/ls_selection';logs.mkdir(exist_ok=True)
for config in launch['plans']:
    path=logs/f"{config['method']}_rho{config['rho']}_seed{config['seed']}.log"
    command=[sys.executable,'-X','utf8','-u','validation/run_ls_selection.py']
    for key,value in config.items():command += ['--'+key,str(value)]
    print('START',config,flush=True)
    with path.open('a',encoding='utf8') as log:
        subprocess.run(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True)
    print('DONE',config,flush=True)
