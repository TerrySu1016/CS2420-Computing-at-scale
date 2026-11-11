"""Extract full paired item outcomes without losing prompt/target identity."""
import math
import numpy as np


def task_items(record, task, *, metric, expected_count, task_manifest_sha256):
    if record.get('status') != 'completed':
        raise ValueError('Task run did not complete')
    if record['task_manifest_sha256'] != task_manifest_sha256:
        raise ValueError('Task manifest changed')
    if record['versions']['lm-eval'] != '0.4.4':
        raise ValueError('Harness version differs from the pinned evaluation')
    if metric not in ['acc', 'acc_norm']:
        raise ValueError('Expected a declared raw or normalized accuracy')
    result = record['result']
    if result['n-shot'][task] != 0:
        raise ValueError('Task is not zero-shot')
    samples = sorted(result['samples'][task], key=lambda s: s['doc_id'])
    if len(samples) != expected_count or [s['doc_id'] for s in samples] != list(range(expected_count)):
        raise ValueError('Task items are incomplete, duplicated or subset-selected')
    values = np.asarray([s[metric] for s in samples], dtype=float)
    if not np.isin(values, [0., 1.]).all():
        raise ValueError('Per-item correctness must be binary')
    if not math.isclose(float(values.mean()), result['results'][task][metric + ',none'], rel_tol=0., abs_tol=1e-12):
        raise ValueError('Item outcomes do not reproduce reported accuracy')
    identities = [(s['doc_id'], s['doc_hash'], s['prompt_hash'], s['target_hash']) for s in samples]
    if any(not all(isinstance(h, str) and h for h in identity[1:]) for identity in identities):
        raise ValueError('Missing item/prompt/target identity')
    return identities, values
