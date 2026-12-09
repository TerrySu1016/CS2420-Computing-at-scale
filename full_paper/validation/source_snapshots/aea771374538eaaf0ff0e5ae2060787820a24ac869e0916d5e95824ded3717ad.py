"""Create isolated runners by four explicit resource/path substitutions only."""
import hashlib
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
original_path = ROOT / 'validation/run_context_controls.py'
original = original_path.read_text()
changes = [
    ('from validation.context_recovery_ops import aligned_teacher_kl',
     'from validation.checkpointed_context_loss import aligned_teacher_kl'),
    ('context_control_launch.json', 'context_control_memory_launch.json'),
    ('context_controls.jsonl', 'context_controls_memory.jsonl'),
    ("CACHE/'context_recovery'", "CACHE/'context_memory_recovery'")]
text = original
for before, after in changes:
    assert text.count(before) == 1, before
    text = text.replace(before, after)
path = ROOT / 'validation/run_context_controls_memory.py'
assert not path.exists() or path.read_text() == text
path.write_text(text)
probe_changes = [('context_control_memory_launch.json', 'context_memory_probe_launch.json'),
                 ('context_controls_memory.jsonl', 'context_memory_probe.jsonl'),
                 ("CACHE/'context_memory_recovery'", "CACHE/'context_memory_probe'"),
                 ('choices=[256,1024]', 'choices=[8]'), ('(step+1)%16==0', '(step+1)%2==0'),
                 ('training_seconds_including_teacher=elapsed,wall_seconds=',
                  'training_seconds_including_teacher=elapsed+time.perf_counter()-interval,wall_seconds=')]
probe = text
for before, after in probe_changes:
    assert probe.count(before) == 1, before
    probe = probe.replace(before, after)
probe_path = ROOT / 'validation/run_context_memory_probe.py'
assert not probe_path.exists() or probe_path.read_text() == probe
probe_path.write_text(probe)
report = {'original_sha256': hashlib.sha256(original_path.read_bytes()).hexdigest(),
          'runner_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
          'probe_sha256': hashlib.sha256(probe_path.read_bytes()).hexdigest(),
          'runner_substitutions': changes, 'probe_substitutions': probe_changes,
          'training_loop_otherwise_identical': True}
(ROOT / 'validation/results/context_memory_runner_derivation.json').write_text(json.dumps(report, indent=2) + '\n')
