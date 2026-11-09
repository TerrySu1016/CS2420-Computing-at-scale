"""Sequential follow-ups selected on development data; run after G2 completes."""
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
protocol = json.loads((root/'validation/g2_exact_followup.json').read_text(encoding='utf-8'))
logdir = root/'validation/logs'/('followup_'+datetime.now().strftime('%Y%m%d_%H%M%S'))
logdir.mkdir(parents=True, exist_ok=False)
for config in protocol['configurations']:
    rho = config.get('rho', protocol['rho'])
    name = config['grouping']+'_'+config['compensation']+'_'+str(rho)
    print('Running', name, 'log:', logdir/(name+'.log'), flush=True)
    command = [sys.executable,'-X','utf8','-u',str(root/'validation/run_g2.py'),
               '--grouping',config['grouping'],'--compensation',config['compensation'],
               '--rho',str(rho),'--seed','0']
    with (logdir/(name+'.log')).open('w',encoding='utf-8') as log:
        result = subprocess.run(command,cwd=root,stdout=log,stderr=subprocess.STDOUT)
    if result.returncode: raise SystemExit(result.returncode)
    print('Completed',name,flush=True)
for sparsity in [.5, .125]:
    print('Running official unstructured development baselines, sparsity', sparsity, flush=True)
    with (logdir/f'unstructured_{sparsity}.log').open('w', encoding='utf-8') as log:
        result = subprocess.run([sys.executable,'-X','utf8','-u',str(root/'validation/run_opt.py'),
                                 '--methods','wanda','sparsegpt-original','--sparsity',str(sparsity),
                                 '--eval-split','validation','--output','validation/results/opt125m_unstructured_dev.jsonl'],
                                cwd=root,stdout=log,stderr=subprocess.STDOUT)
    if result.returncode: raise SystemExit(result.returncode)
print('Running SliceGPT',flush=True)
with (logdir/'slicegpt.log').open('w',encoding='utf-8') as log:
    result=subprocess.run([sys.executable,'-X','utf8','-u',str(root/'validation/run_slice.py')],
                          cwd=root,stdout=log,stderr=subprocess.STDOUT)
raise SystemExit(result.returncode)
