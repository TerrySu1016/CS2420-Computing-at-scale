"""Generate a bounded research report from completed immutable experiments."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from validation.routing_graph.run_screen import HERE, digest, dump


def read(name):
    record = json.loads((HERE / name).read_text())
    if record['status'] != 'completed':
        raise ValueError(f'Incomplete evidence: {name}')
    return record


def main():
    graph, codes, budget, whole, all_linear = [read(p) for p in
        ('result.json', 'codes_result.json', 'budget_result.json', 'whole_completed.json', 'all_linear_completed.json')]
    inputs = {name: digest(HERE / name) for name in
        ('result.json', 'codes_result.json', 'budget_result.json', 'whole_completed.json', 'all_linear_completed.json')}
    audit = json.loads((HERE / 'artifact_audit.json').read_text())
    if not audit['passed'] or audit['result_sha256'] != inputs:
        raise ValueError('Result identities do not match the completed artifact audit')
    inputs['artifact_audit.json'] = digest(HERE / 'artifact_audit.json')
    report = [
        '# Collision coding: stronger effects, novelty still unproven', '',
        'This report separates a promising representation change from an unproven algorithmic contribution. '
        'All results are development evidence. No recovery training or gradient updates were used. '
        'All new runs used the local RTX 3060 Laptop GPU; no cloud GPU was started for this study.', '',
        'Ordinary CC selects one input when two weights collide. The tested extension also permits a '
        'single coefficient to multiply the sum or difference of two inputs. Thus two effective weights '
        'may be tied to the same or opposite coefficient. It changes the representable weight set; '
        'it is not merely a different LS solver or 50% effective sparsity.', '',
        'For each contiguous eight-input macro, the implementation searches all 105 perfect pairings. '
        'Each pair is scored using an isolated Hessian-weighted equality-constraint cost and permits '
        '`a*x_i`, `a*x_j`, `a*(x_i+x_j)`, or `a*(x_i-x_j)` independently per output row. '
        'A single global constrained LS solve then fits coefficients with the chosen directions fixed. '
        'The sum of isolated costs is a search proxy, not a globally optimal joint objective.', '',
        '## Decisions', '',
        f"- Overlapping routing: promotion **{graph['decision']['promote_to_whole_model_pilot']}**. "
        'Roughly 10% lower layer error failed the predeclared 20% gate.',
        f"- Full four-code candidate: layer promotion **{codes['decision']['promote_to_whole_model_pilot']}**.",
        f"- Half of pairs enabled for sum/difference: quality gate **{budget['decision']['quality_gate_passed']}**; "
        f"same-format algorithm-effect gate **{budget['decision']['algorithm_gate_passed']}**.",
        f"- FC2-only larger-model software eligibility: **{whole['decision']['larger_model_software_pilot_eligible']}**.",
        f"- All-linear other-model software eligibility: **{all_linear['decision']['other_model_all_linear_pilot_eligible']}**.",
        '- A novel algorithm, matched-area advantage, and publication-quality result are **not established**.', '',
        '## Six-layer screen', '',
        'Three layers per model, seed-0 dense calibration moments, eight historical development documents. '
        'Values are geometric means of candidate/control NMSE; lower is better. Actual input sums/differences '
        'were rounded to FP16 before FP32 product accumulation.', '',
        '| Model | Overlap / optimized 2:4 | Full code / stronger pruning control | Budgeted code / stronger pruning control | Joint / stronger same-format control |',
        '|---|---:|---:|---:|---:|']
    for model in ('opt-125m', 'opt-350m'):
        report.append(f"| {model} | {graph['decision']['geomean_ratios'][model]:.4f} | "
            f"{codes['decision']['geomean_ratios']['rounded_forward'][model]:.4f} | "
            f"{budget['decision']['geomean_ratios']['quality'][model]:.4f} | "
            f"{budget['decision']['geomean_ratios']['algorithm'][model]:.4f} |")
    report += ['', 'The stronger pruning control is chosen per layer from optimized axis-only pair CC and '
        'exhaustive within-eight 2:4 partitions. The same-format controls use the identical two-rich-pair '
        'budget with staged pairing or fixed pairing. Most of the gain comes from the richer representation; '
        'the roughly 4% extra improvement from joint allocation did not pass the 5% algorithm-effect gate.', '',
        '## Whole-model FC2-only pilot', '',
        'All FC2 layers use half as many packed coefficients/MACs; other weights stay dense. '
        'PPL is measured on 16 windows per dataset. C4 is a historical, calibration-disjoint sample '
        'from the pinned training shard, not official C4 validation.', '',
        '| Model | Dataset | Dense PPL | Optimized 2:4 + LS | Full coded + constrained LS | Coded / dense change |',
        '|---|---|---:|---:|---:|---:|']
    for row in whole['decision']['rows']:
        report.append(f"| {row['model']} | {row['dataset']} | {row['dense_ppl']:.3f} | "
                      f"{row['partition_ppl']:.3f} | {row['coded_ppl']:.3f} | {100*row['coded_relative_ppl_increase']:+.2f}% |")
    report += ['', 'Local reconstruction gains must not be presented as equal percentage improvements in PPL. '
        'The current comparison optimizes ordinary partitions only within eight inputs; global RIA/Pool-Yu '
        'and other compression baselines remain outstanding.', '',
        '## All-block-linear OPT-125M stress test', '',
        'All 72 block linear maps are compressed. Embeddings, the vocabulary head and attention matrix '
        'products are outside the compression scope. SparseGPT uses the pinned kernel with common dense-input '
        'moments; this is a protocol adaptation, not its complete recommended sequential pipeline. '
        'The mask-plus-LS control refits the original dense weights on SparseGPT-selected support.', '',
        '| Method | WikiText validation PPL | Historical C4 PPL |', '|---|---:|---:|']
    stress_rows = {r['dataset']: r for r in all_linear['decision']['rows']}
    for method in ('dense', 'partition', 'sparsegpt_static', 'sparsegpt_mask_ls', 'sum_difference_four'):
        report.append(f"| {method} | {stress_rows['wikitext_validation']['ppl'][method]:.3f} | "
                      f"{stress_rows['c4_historical_development']['ppl'][method]:.3f} |")
    report += ['', '| Dataset | Strongest control | Absolute NLL gain | Excess-NLL reduction | Coded minus best NLL 95% interval | +10% PPL target |',
        '|---|---|---:|---:|---|---|']
    for row in all_linear['decision']['rows']:
        ci = row['coded_minus_best_nll_ci95']
        reduction = 'undefined' if row['excess_nll_reduction'] is None else f"{100*row['excess_nll_reduction']:.1f}%"
        report.append(f"| {row['dataset']} | {row['strongest_control']} | {row['absolute_nll_gain']:.4f} | "
                      f"{reduction} | [{ci[0]:.4f}, {ci[1]:.4f}] | {row['meets_plus_10_percent_ppl']} |")
    report += ['', 'Intervals resample the same 16 evaluation windows in pairs (10,000 draws, seed 421). '
        'They are descriptive development intervals, do not capture calibration-seed variation, and do '
        'not correct for adaptive research decisions.', '',
        '## Hardware accounting', '',
        'Per eight logical inputs, per output row unless stated otherwise:', '',
        '| Representation | Coefficients / packed MACs | Candidate endpoints | Direct selector bits | 2:1 mux equivalents | Shared pre-adds per token |',
        '|---|---:|---:|---:|---:|---:|',
        '| Two ordinary 2:4 groups | 4 | 12 | 8 | 8 | 0 |',
        '| Overlapping ring | 4 | 12 | 8 | 8 | 0 |',
        '| Full four-code pairs | 4 | 16 | 8 | 12 | 8 |',
        '| Two rich pairs, two ordinary pairs | 4 | 12 | 6 | 8 | 4 |', '',
        'These are logical counts, not synthesized physical area or timing. Pre-adders, input permutations, '
        'fanout, mode storage, broadcast, and pipeline costs require a common measured circuit flow. '
        'The reference PyTorch module expands features and is intentionally not a speed benchmark. '
        'Dense INT8 and other codebook methods are relevant storage/area controls; half as many FP16 '
        'coefficients alone is not a general compression advantage over them.', '',
        '## Novelty audit and remaining contribution', '',
        '- [Overlapping-window sparsification (2023)](https://trea.com/information/sparsifying-vectors-for-neural-network-models-based-on-overlapping-windows/patentapplication/bf93a0a0-a6aa-42d3-a0ef-d6cc9ce1a246) '
        'already describes cyclic overlapping selection and multiplexers. Ring wiring alone is not our novelty.',
        '- [VENOM (SC 2023)](https://spcl.inf.ethz.ch/Publications/.pdf/castro-sc23.pdf), section 3, combines '
        'shared input candidates with row-wise selection; candidate-set flexibility is prior art.',
        '- [LUT-GEMM (ICLR 2024)](https://arxiv.org/html/2206.09557v4) uses precomputed input combinations '
        'for quantized arithmetic. Input-sum lookup is prior art.',
        '- [HADVQ (2026)](https://arxiv.org/html/2611.22721v1), sections 2–3, separates magnitude and '
        'direction and uses structured directional coding. The mathematical shape/gain idea is prior art.',
        '- [Scaled-codebook quantization (CVPR 2021)](https://faculty.ucmerced.edu/mcarreira-perpinan/papers/cvpr21.pdf) '
        'is additional codebook/scale optimization context, not an identical implementation.', '',
        'The remaining candidate contribution would be a useful hardware-constrained collision-coding '
        'method for one-shot Transformer CC, supported by real cost measurements and strong matched-cost '
        'comparisons. At present the joint pairing/mode algorithm has not cleared its own effect-size gate. '
        'Do not rename LS, a fixed directional dictionary, or generic matching as a novel algorithm.', '',
        '## Next decision', '',
        'Use the software gates above to decide whether a bounded larger-model trial is justified. '
        'Before a paper claim, freeze one candidate; measure FP16 pre-add/mux hardware at common scope; '
        'compare official recommended pruning and relevant quantization methods; and confirm on new '
        'calibration seeds, reserved data, another model family and downstream tasks. A favorable larger '
        'model result cannot by itself establish algorithmic novelty.', '',
        '## Reproduction and raw evidence', '',
        f"- [Completed artifact audit](artifact_audit.json): all {audit['verified_endpoint_files']} "
        'recorded checkpoint hashes verified; all 72 endpoints per stress-test method satisfy their '
        'encoded support or coefficient/direction constraints. This checks stored artifacts rather '
        'than repeating evaluation or measuring a circuit.',
        '- Fifteen focused tests passed across incremental runs: routing (4), directional coding (5), '
        'budgeted coding (2), rounded coded forward (1), decision gates (2), and the SparseGPT support '
        'observer (1). The observer test checks bitwise weight agreement with the unmodified kernel '
        'and preserves selected zero-valued slots.',
        '- [Routing protocol](PROTOCOL.md), [launch](launch.json), [raw results](result.json).',
        '- [Four-code protocol](CODE_PROTOCOL.md), [launch](codes_launch.json), [raw results](codes_result.json).',
        '- [Budget protocol](BUDGET_PROTOCOL.md), [launch](budget_launch.json), [raw results](budget_result.json).',
        '- [FC2 whole-model protocol](WHOLE_MODEL_PROTOCOL.md), [launch](whole_launch.json), '
        '[completed continuation](whole_completed.json), [preserved failed attempt](whole_result.json).',
        '- [All-linear protocol](ALL_LINEAR_PROTOCOL.md), [launch](all_linear_launch.json), '
        '[completed continuation](all_linear_completed.json), [mask audit correction](ALL_LINEAR_CONTINUATION.md), '
        '[preserved failed attempt](all_linear_result.json).',
        '- Run each corresponding Python runner with `freeze`, then `run`, in the pinned validation environment. '
        'Existing outputs deliberately prevent accidental overwrites. Restore the source snapshots listed '
        'by each launch and the exact asset hashes when reproducing in a clean directory.',
        '- Raw endpoints live at the paths recorded in the result files. New source snapshots were '
        'content-addressed before each experiment. Negative gates are retained.', '',
        '![Development evidence](figures/evidence.png)', '']
    (HERE / 'REPORT.md').write_text('\n'.join(report), encoding='utf-8')
    dump(HERE / 'report_inputs.json', {'input_sha256': inputs})
    figures = HERE / 'figures'
    figures.mkdir(exist_ok=True)
    plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False})
    fig, axes = plt.subplots(1, 3, figsize=(17, 5.2), layout='constrained')
    models = ('opt-125m', 'opt-350m')
    x = np.arange(2)
    for offset, label, values, color in [
        (-.24, 'Overlap routing', [graph['decision']['geomean_ratios'][m] for m in models], '#8da0cb'),
        (0., 'Budgeted codes', [budget['decision']['geomean_ratios']['quality'][m] for m in models], '#fc8d62'),
        (.24, 'Full codes', [codes['decision']['geomean_ratios']['rounded_forward'][m] for m in models], '#66c2a5')]:
        axes[0].bar(x+offset, values, width=.23, label=label, color=color)
    axes[0].axhline(1., color='black', lw=.8)
    axes[0].set(xticks=x, xticklabels=['OPT-125M', 'OPT-350M'], ylim=(0, 1.08),
                ylabel='NMSE / pruning control (geometric mean)', title='Six local layer probes')
    axes[0].legend(fontsize=8, loc='lower left')
    rows = whole['decision']['rows']
    x = np.arange(len(rows))
    for offset, method, color in [(-.17, 'partition', '#8da0cb'), (.17, 'coded', '#66c2a5')]:
        values = [100*(r[method+'_ppl']/r['dense_ppl']-1) for r in rows]
        axes[1].bar(x+offset, values, width=.33, color=color, label='2:4 + LS' if method=='partition' else 'Full codes')
    axes[1].axhline(0, color='black', lw=.8)
    axes[1].set(xticks=x, xticklabels=['125M\nWT', '125M\nC4', '350M\nWT', '350M\nC4'],
                ylabel='PPL change versus dense (%)', title='All FC2 layers, 50% packed coefficients')
    axes[1].legend(fontsize=8)
    names = ('partition', 'sparsegpt_static', 'sparsegpt_mask_ls', 'sum_difference_four')
    for offset, dataset, label, color in [(-.17, 'wikitext_validation', 'WikiText validation', '#7570b3'),
                                         (.17, 'c4_historical_development', 'Historical C4', '#d95f02')]:
        row = stress_rows[dataset]
        values = [np.log(row['ppl'][m]/row['ppl']['dense']) for m in names]
        axes[2].bar(np.arange(4)+offset, values, width=.33, label=label, color=color)
    axes[2].axhline(0, color='black', lw=.8)
    axes[2].axhline(np.log(1.1), color='black', ls='--', lw=.8, label='+10% PPL target')
    axes[2].set(xticks=range(4), xticklabels=['2:4\n+ LS', 'SparseGPT\nstatic', 'SG mask\n+ LS', 'Full\ncodes'],
                ylabel='Excess NLL over dense (nats)', title='OPT-125M: all 72 block linear maps')
    axes[2].legend(fontsize=8)
    fig.suptitle('One-shot development evidence — no recovery training; physical costs and novelty unproven', fontsize=13)
    fig.savefig(figures / 'evidence.png', dpi=160)
    fig.savefig(figures / 'evidence.pdf')
    plt.close(fig)
    print('REPORT', HERE / 'REPORT.md')


if __name__ == '__main__':
    main()
