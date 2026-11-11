"""Retain the existing summary, adding explicit original/extended ledger joins."""
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
source = (ROOT / 'validation/summarize_recovered_controls.py').read_text()
old = "collect('validation/results/context_controls.jsonl','validation/context_control_launch.json',4)"
new = """collect('validation/results/context_controls.jsonl','validation/context_control_launch.json',2)
        collect('validation/results/context_controls_memory.jsonl','validation/context_control_memory_launch.json',2)
        equivalence=read('validation/results/checkpointed_context_loss_gpu.json')
        assert equivalence['status']=='passed'
        assert all(r['bitwise_loss_and_gradient_equal'] for r in equivalence['records'])
        review=read('validation/results/context_memory_interruption_review.json')
        assert review['status']=='reviewed_execution_interruption'"""
assert source.count(old) == 1
source = source.replace(old, new)
needle = "text+=f'- [Numerical audit]"
assert source.count(needle) == 1
source = source.replace(needle, "text+='The head/FFN and SliceGPT runs use recomputed KL intermediates after a preserved, unnecessarily interrupted native attempt. Exact full-vocabulary loss/gradient tests pass. The two completed original controls are explicitly reused; see the [execution extension](CONTEXT_MEMORY_EXECUTION_EXTENSION.md).\\n\\n'\n    " + needle)
path = ROOT / 'validation/summarize_recovered_controls_memory.py'
assert not path.exists()
path.write_text(source)
