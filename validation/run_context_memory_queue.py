"""Finish the two remaining controls, then release the existing GPU queue."""
import json
from pathlib import Path
import subprocess
import sys
ROOT = Path(__file__).resolve().parents[1]
logs = ROOT / 'validation/logs/context_memory'
logs.mkdir()
for mode in ['graph_heads', 'slice512']:
    for stage, script, updates in [('probe', 'run_context_memory_probe.py', 8),
                                   ('full', 'run_context_controls_memory.py', 1024)]:
        with (logs / f'{mode}_{stage}.log').open('w', encoding='utf8') as stream:
            result = subprocess.run([sys.executable, '-X', 'utf8', '-u', 'validation/' + script,
                '--mode', mode, '--context', '2048', '--updates', str(updates)], cwd=ROOT,
                stdout=stream, stderr=subprocess.STDOUT)
        if result.returncode:
            raise RuntimeError('Inspect preserved context memory ' + mode + ' ' + stage)
        if stage == 'probe':
            rows = [r for r in map(json.loads, (ROOT / 'validation/results/context_memory_probe.jsonl').read_text().splitlines())
                    if r['config']['mode'] == mode]
            assert len(rows) == 1 and rows[0]['status'] == 'completed'
            assert rows[0]['optimizer_updates'] == 8 and rows[0]['endpoints'] == [] and rows[0]['skipped_updates'] == 0
            if rows[0]['training_seconds_including_teacher'] > 120:
                raise RuntimeError('Resource probe still slow; inspect before full training')
        print('CONTEXT MEMORY DONE', mode, stage, flush=True)
with (logs / 'complete_audit.log').open('w', encoding='utf8') as stream:
    subprocess.run([sys.executable, '-X', 'utf8', '-u', 'validation/summarize_recovered_controls_memory.py',
                    '--suite', 'context'], cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, check=True)
out = ROOT / 'validation/results/context_control_branch.json'
assert not out.exists()
out.write_text(json.dumps({'status': 'completed', 'selected_context': 2048, 'updates': 1024,
    'controls': ['graph_fine', 'graph_kl', 'graph_heads', 'slice512'], 'audit_pending': False,
    'execution_extension': 'validation/CONTEXT_MEMORY_EXECUTION_EXTENSION.md',
    'result_ledgers': ['validation/results/context_controls.jsonl', 'validation/results/context_controls_memory.jsonl']}, indent=2) + '\n')
print('CONTEXT BRANCH COMPLETED AND AUDITED', flush=True)
