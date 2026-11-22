"""Audit all PIQA responses and report paired accuracy differences without a new gate."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np

METHODS = ('dense', 'nm_ria_lsa_ls', 'channel_obs_w8_ls', 'channel_obs_w16_ls')
METRICS = ('acc', 'acc_norm')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def audit_samples(result):
    samples = sorted(result['samples']['piqa'], key=lambda row: row['doc_id'])
    if [row['doc_id'] for row in samples] != list(range(1838)):
        raise ValueError('Every validation item must appear exactly once')
    if result['n-shot']['piqa'] != 0:
        raise ValueError('The declared task is zero shot')
    document_hash = hashlib.sha256()
    values = {metric: [] for metric in METRICS}
    for row in samples:
        doc = row['doc']
        document_hash.update((json.dumps(doc, sort_keys=True, ensure_ascii=False)+'\n').encode())
        scores = np.array([response[0] for response in row['filtered_resps']])
        if scores.shape != (2,) or not np.isfinite(scores).all() or row['target'] != doc['label']:
            raise ValueError('Invalid task responses or targets')
        # lm-eval 0.4.4 multiple-choice normalization uses choice character counts.
        normalizer = np.array([len(doc['sol1']), len(doc['sol2'])])
        predictions = (int(scores.argmax()), int((scores/normalizer).argmax()))
        for metric, prediction in zip(METRICS, predictions):
            value = int(prediction == doc['label'])
            if value != row[metric]:
                raise ValueError('Per-item correctness does not reproduce from likelihoods')
            values[metric].append(value)
    values = {metric: np.array(value) for metric, value in values.items()}
    for metric, value in values.items():
        if not np.isclose(value.mean(), result['results']['piqa'][metric+',none'], rtol=0, atol=1e-12):
            raise ValueError('Aggregate accuracy does not reproduce')
    return samples, values, document_hash.hexdigest()


def paired_difference(candidate, reference):
    delta = candidate-reference
    counts = np.array([(delta == value).sum() for value in (-1, 0, 1)])
    # Multinomial sampling is exactly the item bootstrap for three-valued differences.
    draws = np.random.default_rng(20261121).multinomial(len(delta), counts/len(delta), size=50000)
    bootstrap = 100*(draws[:, 2]-draws[:, 0])/len(delta)
    return dict(difference_percentage_points=100*float(delta.mean()),
                descriptive_paired_95_interval=list(np.quantile(bootstrap, [.025, .975])),
                candidate_only_correct=int(counts[2]), reference_only_correct=int(counts[0]),
                both_same_correctness=int(counts[1]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    directory, output = Path(args.input), Path(args.output)
    record = json.loads((directory/'result.json').read_text())
    if record['status'] != 'completed' or set(record['methods']) != set(METHODS):
        raise ValueError('All four declared endpoints must complete')
    if (record['seed'], record['num_fewshot'], record['gradient_updates']) != (23, 0, 0):
        raise ValueError('Frozen downstream protocol changed')
    if record['model']['model_id'] != 'facebook/opt-1.3b':
        raise ValueError('Different checkpoint')
    identity_fields = ('doc_id', 'doc', 'target', 'arguments', 'doc_hash', 'prompt_hash', 'target_hash')
    reference, arrays, rows = None, {}, []
    evidence = {'result.json': sha(directory/'result.json')}
    for method in METHODS:
        path = directory/f'{method}.json'
        evidence[path.name] = sha(path)
        if evidence[path.name] != record['methods'][method]['result_sha256']:
            raise ValueError('Raw task output hash changed')
        result = json.loads(path.read_text())
        samples, values, digest = audit_samples(result)
        if digest != record['document_sha256']:
            raise ValueError('Task documents differ from the frozen dataset')
        identities = [[s[key] for key in identity_fields] for s in samples]
        if reference is not None and identities != reference:
            raise ValueError('Unpaired task inputs')
        if result['results'] != record['methods'][method]['metrics']:
            raise ValueError('Stored metrics differ')
        reference = identities
        arrays[method] = values
        rows.append(dict(method=method, documents=1838,
                         correct={m: int(v.sum()) for m, v in values.items()},
                         accuracy_percent={m: 100*float(v.mean()) for m, v in values.items()}))
    contrasts = []
    for candidate, reference in [('nm_ria_lsa_ls', r) for r in ('dense', 'channel_obs_w8_ls', 'channel_obs_w16_ls')]:
        for metric in METRICS:
            contrasts.append(dict(candidate=candidate, reference=reference, metric=metric,
                                  **paired_difference(arrays[candidate][metric], arrays[reference][metric])))
    summary = dict(model=record['model'], seed=23, rows=rows, contrasts=contrasts,
                   primary_metric='acc', independent_confirmation=False,
                   statistical_gate_defined=False, hardware_speedup_measured=False,
                   evidence_sha256=evidence)
    output.mkdir(parents=True, exist_ok=True)
    (output/'summary.json').write_text(json.dumps(summary, indent=2)+'\n')
    lines = ['# Full PIQA screen: existing OPT-1.3B replication endpoints', '',
        'All 1,838 official validation items, zero-shot lm-eval 0.4.4 task, FP16,',
        'first prespecified replication seed 23. No further fitting or recovery.',
        'Primary metric is raw multiple-choice accuracy; character-normalized accuracy',
        'is secondary. Both metrics and all declared models are retained.', '',
        '| Method | Correct / 1,838 | Primary accuracy | Secondary normalized accuracy |',
        '|---|---:|---:|---:|']
    for row in rows:
        lines.append(f'| {row["method"]} | {row["correct"]["acc"]} | '
                     f'{row["accuracy_percent"]["acc"]:.3f}% | {row["accuracy_percent"]["acc_norm"]:.3f}% |')
    lines += ['', '## Paired item comparisons', '',
        'Positive differences favor CC. These 50,000-draw paired item-bootstrap',
        'intervals are descriptive and unadjusted; they do not describe calibration-seed',
        'variation. An interval crossing zero does not establish superiority or equivalence.', '',
        '| CC versus | Metric | Difference (percentage points) | Descriptive 95% interval | CC-only / reference-only correct |',
        '|---|---|---:|---:|---:|']
    for row in contrasts:
        low, high = row['descriptive_paired_95_interval']
        lines.append(f'| {row["reference"]} | {row["metric"]} | {row["difference_percentage_points"]:+.3f} | '
                     f'[{low:+.3f}, {high:+.3f}] | {row["candidate_only_correct"]} / {row["reference_only_correct"]} |')
    lines += ['', '## Scope and audit', '',
        '- Every item ID, document, prompt, target and recorded input hash is paired.',
        '  Correctness and aggregates are recomputed from the saved likelihoods.',
        '- Seed 23 was selected before task execution as the first replication seed.',
        '  The public PIQA task was used in earlier project stages; this is a downstream',
        '  screen, not a new held-out task confirmation or a post-hoc pass/fail gate.',
        '- CC retains 75% of FC2. Channel controls retain 87.5% and 93.75% and receive',
        '  coupled producer savings in work accounting. All other parameters are dense.',
        '- A separate virtual environment preserves the running compression environment.',
        '  Recorded exact endpoint file/tensor hashes are checked before loading.',
        '- The harness cannot infer a Hub model ID/revision from an in-memory model',
        '  object and emits metadata warnings. The enclosing record pins the actual',
        '  loaded checkpoint/revision; all declared evaluations completed.',
        '- Shared GPU, dense reference kernels. Wall times are not speed benchmarks.',
        '  Neither a new compression algorithm nor a whole-system win follows here.', '']
    (output/'REPORT.md').write_text('\n'.join(lines), encoding='utf-8')
    print(json.dumps({'rows': rows, 'contrasts': contrasts}))


if __name__ == '__main__':
    main()
