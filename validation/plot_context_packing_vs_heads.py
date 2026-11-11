"""Plot the two completed, matched long-context trajectories without promotion claims."""
import hashlib
import json
import math
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
records = {}
for label, relative, mode in [
    ('CC', 'validation/results/context_recovery.jsonl', 'cc'),
    ('Heads + FFN', 'validation/results/context_controls_memory.jsonl', 'graph_heads')]:
    rows = [json.loads(line) for line in (ROOT / relative).read_text().splitlines()]
    record = next(r for r in rows if r['status'] == 'completed' and r['config']['mode'] == mode
                  and r['config']['context'] == 2048)
    assert record['optimizer_updates'] == 1024 and record['skipped_updates'] == 0
    records[label] = record
assert len({r['training_token_sha256'] for r in records.values()}) == 1
assert len({r['validation_sha256'] for r in records.values()}) == 1
assert len({r['development_c4_sha256'] for r in records.values()}) == 1
assert all((r['microbatch'], r['accumulation']) == (1, 2) for r in records.values())
directory = ROOT / 'validation/figures/context_packing_vs_heads'
directory.mkdir(parents=True, exist_ok=True)
out = ROOT / 'validation/results/context_packing_vs_heads_figure.json'
assert not out.exists(), 'Preserve the figure data snapshot'
result = {'status': 'plotted_completed_trajectories', 'development_only': True,
          'new_model_evaluations': 0, 'main_result_gate_pass': False, 'rows': [],
          'source_record_sha256': {k: hashlib.sha256(json.dumps(v, sort_keys=True).encode()).hexdigest()
                                   for k, v in records.items()},
          'source_hash_scope': 'Canonical completed records; append-only parent ledgers may grow.',
          'plot_source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False})
fig, axes = plt.subplots(1, 2, figsize=(9.6, 4.2))
dense = {'validation': 28.802829755098283, 'c4_development': 23.269588506504377}
for label, color, marker in [('CC', '#087e8b', 'o'), ('Heads + FFN', '#8c4b9f', 's')]:
    endpoints = records[label]['endpoints']
    assert [e['updates'] for e in endpoints] == [256, 1024]
    x = [e['input_tokens'] / 2**20 for e in endpoints]
    for axis, metric in zip(axes, dense):
        y = [e['after'][metric]['ppl'] for e in endpoints]
        assert all(abs(math.log(value) - np.mean(e['after'][metric]['window_nll'])) < 2e-7
                   for value, e in zip(y, endpoints))
        axis.plot(x, y, marker=marker, color=color, lw=2, markersize=6, label=label)
        for xx, yy in zip(x, y):
            offset = (0, 9) if label == 'Heads + FFN' else (0, -16)
            axis.annotate(f'{yy:.2f}', (xx, yy), xytext=offset, textcoords='offset points',
                          ha='center', color=color, fontsize=9)
    for e in endpoints:
        result['rows'].append({'method': label, 'updates': e['updates'], 'input_tokens': e['input_tokens'],
            'endpoint_sha256': e['endpoint_sha256'], 'ppl': {k: e['after'][k]['ppl'] for k in dense},
            'passes_both_development_limits': all(e['after'][k]['ppl'] <= 1.1 * dense[k] for k in dense)})
for axis, metric, title in zip(axes, dense, ['WikiText-2 validation', 'C4 development: 64 documents']):
    axis.axhline(1.1 * dense[metric], color='#555555', ls='--', lw=1.2, label='Dense +10% limit')
    axis.set(title=title, xlabel='Recovery input tokens (Mi tokens)', ylabel='Perplexity', xticks=[1, 4], xlim=(.65, 4.35))
    axis.grid(axis='y', alpha=.18)
axes[0].set_ylim(31.25, 32.68)
axes[1].set_ylim(24.78, 26.10)
handles, labels = axes[0].get_legend_handles_labels()
fig.legend(handles, labels, loc='lower center', bbox_to_anchor=(.5, .09), ncol=3, frameon=False)
fig.suptitle('Matched 2048-token recovery: the dataset rankings exchange at 4M tokens', y=.99, fontsize=12)
fig.text(.5, .025, 'One development construction per method; point estimates, not independent confirmation.\n'
         'The plot shows detail near the quality limits. Remaining SliceGPT control is separate.',
         ha='center', fontsize=8, color='#444444')
fig.tight_layout(rect=[0, .19, 1, .94])
for ext in ['png', 'svg']:
    fig.savefig(directory / f'comparison.{ext}', dpi=180)
plt.close(fig)
out.write_text(json.dumps(result, indent=2) + '\n')
print('MATCHED CONTEXT FIGURE', len(result['rows']), 'completed endpoints', flush=True)
