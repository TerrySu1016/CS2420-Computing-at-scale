"""Full-vocabulary random-tensor equivalence and GPU allocation measurements."""
import gc
import hashlib
import json
from pathlib import Path
import sys
import time
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import torch
from validation.context_recovery_ops import aligned_teacher_kl as original
from validation.checkpointed_context_loss import aligned_teacher_kl as checkpointed

out = ROOT / 'validation/results/checkpointed_context_loss_gpu.json'
assert not out.exists()
torch.set_num_threads(4)
torch.manual_seed(242131)
records = []
for length, batch in [(512, 2), (2048, 1)]:
    base = torch.randn(batch, length, 50272, dtype=torch.float16, device='cuda')
    teacher = torch.randn_like(base)
    outputs, measures = [], []
    for label, function in [('original', original), ('checkpointed', checkpointed)]:
        gc.collect()
        torch.cuda.empty_cache()
        x = base.clone().requires_grad_()
        rng = torch.cuda.get_rng_state().clone()
        torch.cuda.reset_peak_memory_stats()
        start = time.perf_counter()
        value = function(x, teacher)
        value.backward()
        torch.cuda.synchronize()
        outputs.append((value.detach().cpu(), x.grad.detach().cpu()))
        assert torch.equal(torch.cuda.get_rng_state(), rng)
        measures.append({'implementation': label, 'peak_allocated_MiB': torch.cuda.max_memory_allocated() / 2**20,
                         'seconds': time.perf_counter() - start})
        del value, x
    exact = torch.equal(outputs[0][0], outputs[1][0]) and torch.equal(outputs[0][1], outputs[1][1])
    records.append({'context': length, 'batch': batch, 'vocabulary': 50272, 'bitwise_loss_and_gradient_equal': exact,
                    'max_gradient_difference': float((outputs[0][1].float() - outputs[1][1].float()).abs().max()),
                    'measurements': measures})
    del base, teacher, outputs
    print('CONTEXT LOSS GPU', records[-1], flush=True)
result = {'status': 'passed' if all(r['bitwise_loss_and_gradient_equal'] for r in records) else 'failed',
          'records': records, 'model_quality_evaluations': 0, 'calibration_or_evaluation_documents_read': False,
          'source_sha256': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                           for p in [Path(__file__), ROOT / 'validation/context_recovery_ops.py',
                                     ROOT / 'validation/checkpointed_context_loss.py']}}
out.write_text(json.dumps(result, indent=2) + '\n')
assert result['status'] == 'passed'
