"""Plot the complete three-seed survivor-rule transfer without seed selection."""
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from validation.prepare_phase3 import digest


def main():
    path = ROOT / 'validation/results/opt350_cheap_transfer_summary.json'
    summary = json.loads(path.read_text())
    rawpath = ROOT / 'validation/results/opt350_cheap_transfer.jsonl'
    assert summary['status'] == 'audited' and digest(rawpath) == summary['ledger_sha256']
    raw = sorted(map(json.loads, rawpath.read_text().splitlines()), key=lambda r: r['config']['seed'])
    assert [r['config']['seed'] for r in raw] == [0, 1, 2]
    assert all(r['status'] == 'completed' and r['config']['rho'] == .875 for r in raw)
    directory = ROOT / 'validation/figures/opt350_survivor_transfer'
    directory.mkdir(exist_ok=True)
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.5))
    records = {}
    colors = ['#b16b31', '#176f91']
    for axis, key, title in zip(axes, ['validation', 'c4_development'], ['WikiText-2 validation', 'C4 development (64 documents)']):
        old = [r['parent_quality'][key]['ppl'] for r in raw]
        new = [r[key]['ppl'] for r in raw]
        records[key] = {'original_score_ls': old, 'obs_survivor_ls': new, 'dense': summary['dense_reference'][key]}
        for seed, (before, after) in enumerate(zip(old, new)):
            axis.plot([seed - .13, seed + .13], [before, after], color='#b0b8bc', zorder=1)
            for offset, value, color, marker in [(-.13, before, colors[0], 's'), (.13, after, colors[1], 'o')]:
                axis.scatter(seed + offset, value, c=color, marker=marker, s=42, zorder=3)
                axis.annotate(f'{value:.2f}', (seed + offset, value), xytext=(0, 9 if offset < 0 else -16),
                              textcoords='offset points', ha='center', fontsize=9, color=color)
        dense = summary['dense_reference'][key]
        axis.axhline(dense, color='#778187', linestyle=':', label='Dense')
        axis.axhline(1.1 * dense, color='#333333', linestyle='--', label='Dense +10% limit')
        axis.set_ylim(dense * .98, max(max(old), 1.1 * dense) + .6)
        axis.set_xlim(-.6, 2.6)
        axis.set_xticks([0, 1, 2], ['Seed 0', 'Seed 1', 'Seed 2'])
        axis.set_title(title, fontsize=11)
        axis.set_ylabel('Perplexity (lower is better)')
        axis.grid(axis='y', alpha=.18)
    from matplotlib.lines import Line2D
    handles = [Line2D([], [], marker='s', color=colors[0], linestyle='', label='Original score + LS'),
               Line2D([], [], marker='o', color=colors[1], linestyle='', label='OBS survivor + LS'),
               Line2D([], [], color='#333333', linestyle='--', label='Dense +10% limit'),
               Line2D([], [], color='#778187', linestyle=':', label='Dense')]
    fig.legend(handles=handles, loc='lower center', ncol=4, frameon=False, fontsize=9)
    fig.suptitle('OPT-350M, 87.5% block budget: all three development seeds now pass', fontsize=12)
    fig.text(.5, .075, 'No gradient recovery; fixed groups and allocation. Structural and hardware comparisons remain separate.',
             ha='center', fontsize=8.5, color='#444444')
    fig.tight_layout(rect=[0, .11, 1, .95])
    for suffix in ['png', 'svg']:
        fig.savefig(directory / ('comparison.' + suffix), dpi=180)
    plt.close(fig)
    provenance = {'source_sha256': digest(Path(__file__)), 'summary_sha256': digest(path),
                  'ledger_sha256': digest(rawpath), 'values': records,
                  'study_stage': 'development', 'independent_confirmation': False,
                  'confidence_intervals_displayed': False}
    (directory / 'provenance.json').write_text(json.dumps(provenance, indent=2) + '\n')
    print('SURVIVOR TRANSFER FIGURE SAVED', flush=True)


if __name__ == '__main__':
    main()
