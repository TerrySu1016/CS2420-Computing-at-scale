"""Serial extension -> frozen finalist -> builds -> fresh tests -> transfer."""
import subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
jobs=[('extension_0',['validation/run_conditional_packing.py','--launch','validation/conditional_extension_launch.json','--index','0']),
      ('extension_1',['validation/run_conditional_packing.py','--launch','validation/conditional_extension_launch.json','--index','1']),
      ('freeze',['validation/prepare_cheap_finalist.py']),
      ('builds',['validation/build_cheap_finalists.py']),
      ('confirmation',['validation/evaluate_cheap_confirmation.py']),
      ('transfer',['validation/run_cheap_transfer.py'])]
folder=ROOT/'validation/logs/cheap_selection';folder.mkdir(parents=True,exist_ok=True)
for name,args in jobs:
    print('START',name,flush=True)
    with (folder/f'{name}.log').open('a') as out:
        result=subprocess.run([sys.executable,*args],cwd=ROOT,stdout=out,stderr=subprocess.STDOUT)
    if result.returncode:raise RuntimeError(f'Failed {name}; retained log')
    print('DONE',name,flush=True)
