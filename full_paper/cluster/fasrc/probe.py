"""Small GPU/runtime probe; no research-quality result is produced."""
import json
import os
import platform
import time

import torch


def main():
    if not os.environ.get('SLURM_JOB_ID'):
        raise RuntimeError('Run inside a Slurm allocation, not on a login node')
    if not torch.cuda.is_available():
        raise RuntimeError('CUDA unavailable')
    torch.backends.cuda.matmul.allow_tf32 = False
    device = torch.cuda.get_device_properties(0)
    x = torch.randn(1024, 1024, device='cuda')
    start = time.perf_counter()
    h = x.T @ x + torch.eye(1024, device='cuda')
    chol = torch.linalg.cholesky(h)
    inverse = torch.cholesky_inverse(chol)
    torch.cuda.synchronize()
    assert torch.isfinite(inverse).all()
    print(json.dumps({'status': 'passed', 'research_result': False,
        'job_id': os.environ['SLURM_JOB_ID'], 'host': platform.node(),
        'torch': torch.__version__, 'cuda_runtime': torch.version.cuda,
        'gpu': device.name, 'gpu_memory_GiB': device.total_memory / 2**30,
        'seconds': time.perf_counter() - start,
        'peak_allocated_MiB': torch.cuda.max_memory_allocated() / 2**20}, indent=2))


if __name__ == '__main__':
    main()
