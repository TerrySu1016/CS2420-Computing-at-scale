"""Publication-style visualization of the completed development context pilot."""
import hashlib, json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
summary_path = ROOT / 'validation/results/context_recovery_summary.json'
paired_path = ROOT / 'validation/results/context_paired_analysis.json'
summary = json.loads(summary_path.read_text())
paired = json.loads(paired_path.read_text())
assert summary['status'] == paired['status'] == 'audited'
assert summary['ledger_sha256'] == paired['ledger_sha256']
plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False,
                     'svg.fonttype': 'none', 'pdf.fonttype': 42})
fig, axes = plt.subplots(1, 3, figsize=(11.8, 3.65), gridspec_kw={'width_ratios': [1, 1, 1.2]})
colors = {512: '#285E8E', 2048: '#C75D23'}
for axis, metric, title in zip(axes[:2], ['validation', 'c4_development'], ['WikiText-2 validation', 'C4 development']):
    for context in [512, 2048]:
        points = sorted([r for r in summary['rows'] if r['context'] == context], key=lambda r: r['updates'])
        axis.plot([r['input_tokens'] / 1e6 for r in points],
                  [100 * (r['dense_ratios'][metric] - 1) for r in points],
                  marker='o', color=colors[context], label=f'Context {context}')
    axis.axhline(10, color='#525252', linestyle='--', linewidth=1)
    axis.text(1.02, 10.25, 'Fixed +10% limit', fontsize=8, color='#525252')
    axis.set(title=title, xlabel='Recovery input tokens (millions)', ylabel='PPL above dense (%)',
             xlim=(.85, 4.4), ylim=(6.5, 14.8))
    axis.set_xticks([1.048576, 4.194304], ['1.05', '4.19'])
    axis.grid(axis='y', alpha=.16)
axes[0].legend(frameon=False, loc='upper right', fontsize=8)
axis = axes[2]
ratio = paired['ppl_ratio']
lo, hi = paired['ppl_ratio_percentile_95_ci']
axis.errorbar([ratio], [0], xerr=[[ratio - lo], [hi - ratio]], fmt='o', color=colors[2048], capsize=5)
axis.axvline(1., color='#525252', linestyle='--', linewidth=1)
axis.set(title='Paired C4 comparison at 4.19M tokens', xlabel='PPL ratio: context 2048 / 512',
         yticks=[], xlim=(.985, 1.002), ylim=(-.7, .7))
axis.text(.9935, .34, f'{ratio:.5f}  [{lo:.5f}, {hi:.5f}]', ha='center', fontsize=9)
axis.text(.9935, -.42, '95% paired document bootstrap\n64 documents; one constructed model', ha='center', fontsize=9)
fig.suptitle('Longer recovery context crosses the development quality limit', fontsize=12, x=.5, y=.98)
fig.text(.5, .015, "Matched text, scored positions and updates; teacher and student both use the arm's context.\n"
         'Gradient recovery; seed 0. Equal-context baseline comparisons are pending.',
         ha='center', fontsize=8)
fig.tight_layout(rect=[0, .09, 1, .91], w_pad=2)
directory = ROOT / 'validation/figures/context_recovery'
directory.mkdir(parents=True, exist_ok=True)
for extension in ['png', 'svg', 'pdf']:
    fig.savefig(directory / ('context_effect.' + extension), dpi=220)
plt.close(fig)
metadata = {'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'summary_sha256': hashlib.sha256(summary_path.read_bytes()).hexdigest(),
            'paired_analysis_sha256': hashlib.sha256(paired_path.read_bytes()).hexdigest(),
            'new_quality_evaluations': 0}
(directory / 'provenance.json').write_text(json.dumps(metadata, indent=2) + '\n')
print('CONTEXT FIGURE WRITTEN', directory, flush=True)
