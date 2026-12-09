"""Freeze a numerically validated execution extension before remaining controls."""
import copy
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

parent_path = ROOT / 'validation/context_control_launch.json'
parent = json.loads(parent_path.read_text())
for name, sha in {**parent['source_sha256'], **parent['asset_sha256']}.items():
    assert digest(ROOT / name) == sha, name
gpu_path = ROOT / 'validation/results/checkpointed_context_loss_gpu.json'
gpu = json.loads(gpu_path.read_text())
assert gpu['status'] == 'passed' and all(r['bitwise_loss_and_gradient_equal'] for r in gpu['records'])
assert not (ROOT / 'validation/results/context_controls_memory.jsonl').exists()
assert not (ROOT / 'validation/results/context_memory_probe.jsonl').exists()
rows = list(map(json.loads, (ROOT / 'validation/results/context_controls.jsonl').read_text().splitlines()))
assert {r['config']['mode'] for r in rows if r['status'] == 'completed'} == {'graph_fine', 'graph_kl'}
derivation = json.loads((ROOT / 'validation/results/context_memory_runner_derivation.json').read_text())
assert digest(ROOT / 'validation/run_context_controls.py') == derivation['original_sha256']
assert digest(ROOT / 'validation/run_context_controls_memory.py') == derivation['runner_sha256']
assert digest(ROOT / 'validation/run_context_memory_probe.py') == derivation['probe_sha256']
paths = ['validation/checkpointed_context_loss.py', 'tests/test_checkpointed_context_loss.py',
         'validation/check_context_loss_gpu.py', 'validation/run_context_controls_memory.py',
         'validation/run_context_memory_probe.py', 'validation/prepare_context_memory_extension.py',
         'validation/create_context_memory_runners.py', 'validation/create_context_memory_auditor.py',
         'validation/summarize_recovered_controls_memory.py', 'validation/run_context_memory_queue.py',
         'validation/CONTEXT_MEMORY_EXECUTION_EXTENSION.md']
source = {**parent['source_sha256'], **snapshot([ROOT / p for p in paths])}
assets = {**parent['asset_sha256']}
for path in [parent_path, gpu_path, ROOT / 'validation/results/context_controls.jsonl',
             ROOT / 'validation/results/context_memory_interruption.json',
             ROOT / 'validation/results/context_memory_interruption_review.json',
             ROOT / 'validation/results/context_memory_runner_derivation.json',
             ROOT / 'validation/results/checkpointed_context_loss_tests_v2.xml']:
    assets[str(path.relative_to(ROOT))] = digest(path)
for filename, updates in [('context_control_memory_launch.json', 1024), ('context_memory_probe_launch.json', 8)]:
    record = copy.deepcopy(parent)
    record.update(created_utc=datetime.now(timezone.utc).isoformat(), parent_launch_sha256=digest(parent_path),
                  source_sha256=source, asset_sha256=assets,
                  plans=[{'mode': mode, 'context': 2048, 'objective': 'kl', 'updates': updates}
                         for mode in ['graph_heads', 'slice512']],
                  resource_probe_only=updates == 8, changed_training_hyperparameters=False,
                  execution_strategy='Non-reentrant checkpointing of unchanged KL chunk expressions')
    destination = ROOT / 'validation' / filename
    assert not destination.exists()
    destination.write_text(json.dumps(record, indent=2) + '\n')
    print('CONTEXT MEMORY FROZEN', filename, digest(destination), flush=True)
