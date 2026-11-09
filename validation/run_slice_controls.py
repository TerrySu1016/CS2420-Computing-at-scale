"""Run real-model SliceGPT endpoint and mild-budget checks, on an idle GPU."""
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
logdir=ROOT/'validation/logs'/('slice_controls_'+datetime.now().strftime('%Y%m%d_%H%M%S'))
logdir.mkdir(exist_ok=False)
for dimension in [768,672]:
    ledger=ROOT/'validation/results/opt125m_slice_dev.jsonl'
    rows=[] if not ledger.exists() else list(map(json.loads,ledger.read_text(encoding='utf-8').splitlines()))
    completed=[r for r in rows if r['status']=='completed' and r['retained_embedding_dimension']==dimension]
    if not completed:
        print('Running SliceGPT dimension',dimension,'log:',logdir/f'{dimension}.log',flush=True)
        with (logdir/f'{dimension}.log').open('w',encoding='utf-8') as log:
            result=subprocess.run([sys.executable,'-X','utf8','-u',str(ROOT/'validation/run_slice.py'),
                                   '--dimension',str(dimension)],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
        if result.returncode:raise SystemExit(result.returncode)
        completed=[r for r in map(json.loads,ledger.read_text(encoding='utf-8').splitlines())
                   if r['status']=='completed' and r['retained_embedding_dimension']==dimension]
    if dimension==768 and abs(completed[-1]['ppl']/28.802829755098283-1)>.01:
        raise RuntimeError('Full-dimensional SliceGPT endpoint differs by more than 1%; investigate before slicing interpretation')
    print('Completed and checked dimension',dimension,'PPL',completed[-1]['ppl'],flush=True)
