"""One-shot four-epoch queue; independent of the existing numerical pilots."""
import subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
logs=ROOT/'validation/logs/direction_c4';logs.mkdir(exist_ok=True)
for mode in ['graph','cc','hybrid']:
    print('START C4',mode,flush=True)
    with (logs/(mode+'.log')).open('a',encoding='utf8') as log:
        subprocess.run([sys.executable,'-X','utf8','-u','validation/run_direction_c4.py','--mode',mode],
                       cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True)
    print('DONE C4',mode,flush=True)
