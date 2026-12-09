"""Assemble a scoped research update from the completed, independently audited summaries."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT/'validation/results'


def read(name):
    return json.loads((RESULTS/name).read_text())


def main():
    scale = read('gcp_scale_20261121/summary.json')
    matched = read('gcp_matched_20261121g/summary.json')
    frontier = read('gcp_frontier_20261121h/summary.json')
    replication = read('gcp_replication_20261121k/summary.json')
    task = read('gcp_downstream_20261121m/summary.json')
    hardware = read('chain_frontend_20261121/summary.json')
    if scale['missing_model_indices'] or not replication['gate_passed']:
        raise ValueError('This update requires the complete declared scale curve and replication')
    if len(task['rows']) != 4 or len(hardware['final_netlist_checks']) != 6:
        raise ValueError('Downstream/physical evidence incomplete')
    lines = ['# One-shot CC: replicated quality advantage and a measured hardware budget', '',
        'Research update, 21 November 2026. This supplements the earlier negative',
        'small-model main study; it does not overwrite that study or turn its',
        'unfavorable hardware ratios into positive measurements.', '',
        '## Result and scope', '',
        'A three-of-four, row-dependent FFN-output packing construction preserves',
        'substantially more language-model quality than a compensated coupled-channel',
        'control at equal static matrix work in the tested OPT family. The advantage',
        'replicates at OPT-1.3B with two fixed calibration seeds and new C4 documents.',
        'A full PIQA screen observes similar accuracy, without establishing task',
        'superiority. Physical frontend measurements and conservative tile rounding',
        'turn the remaining hardware claim into a quantitative engineering target.', '',
        'This is positive evidence for a quality/work tradeoff. It is not an observed',
        'whole-system acceleration, a new LS or grouping algorithm, a universal',
        'parameter-scaling law, or proof that Transformers are easier than CNNs.', '',
        '## What one shot means here', '',
        'Each projection uses 128 calibration sequences of 2,048 tokens. There are',
        'zero gradient updates, no LoRA and no recovery training. Calibration data',
        'are essential: this is not data-free compression. Zero-shot downstream',
        'evaluation separately means zero task demonstrations.', '',
        'For input covariance H, define A = H + lambda I, with lambda equal to 0.01',
        'times the mean diagonal of H. A fixed deleted support D is compensated by',
        'minimizing the dense-output reconstruction error plus an anchored ridge:',
        '`(w_new-w) H (w_new-w)^T + lambda ||w_new-w||^2`, with `w_new[D]=0`.',
        'The constrained quadratic is solved once, in FP32, then cast to the',
        'checkpoint precision. This standard LS/OBS identity is not a novelty claim.', '',
        'All CC rows retain three weights per learned group of four inputs. Group',
        'assignment uses established Wanda-style or RIA-style scores; every method',
        'uses the same singleton OBS deletion rule and one LS fit. These common-',
        'harness controls are adaptations, not official complete-method reproductions.',
        'Only FFN output weights change; producers, attention and the vocabulary head',
        'remain dense. A 25% reduction in this projection is not 25% model compression.', '',
        '## Equal static work: the strongest current quality result', '',
        'A channel control retains 87.5% of FFN channels. Its removed producer rows',
        'and consumer columns both receive work credit. CC retains 75% of the consumer',
        'projection only. This matches static FFN work, not selector area or runtime.',
        'The following is the single development-seed C4 result; both CC controls',
        'are shown as a range, with all individual results in the linked report.', '',
        '| OPT model | CC PPL change from dense | Coupled-channel PPL change |',
        '|---|---:|---:|']
    for model in ('facebook/opt-125m', 'facebook/opt-1.3b', 'facebook/opt-2.7b'):
        rows = [r for r in matched['rows'] if r['model'] == model and r['dataset'] == 'c4_development']
        values = [r['cc_dense_relative_percent'] for r in rows]
        lines.append(f'| {model} | +{min(values):.3f}% to +{max(values):.3f}% | '
                     f'+{rows[0]["channel_dense_relative_percent"]:.3f}% |')
    lines += ['', 'The observed CC-versus-channel loss gap grows with OPT size. This differs',
        'from saying CC loss itself always falls: the RIA-style OPT WikiText curve',
        'is not monotone. Source, token and calibration-covariance identities are',
        'checked before joining results. Larger-model compressibility is known prior',
        'art; these three-size observations alone are not a new scaling law.', '',
        'See [matched-work evidence](results/gcp_matched_20261121g/REPORT.md) and',
        '[the complete six-model scale analysis](results/gcp_scale_20261121/REPORT.md).', '',
        '## A second family: complete Qwen size characterization', '',
        'After a dense FP16 numerical failure, the whole Qwen series was evaluated',
        'in BF16. The earlier FP16 small-model point is preserved but excluded from',
        'this matched-precision curve. Each number subtracts its own dense baseline.',
        'The ranges include both declared controls rather than selecting the better one.', '',
        '| Qwen model | WikiText PPL increase | C4 PPL increase |',
        '|---|---:|---:|']
    for index in (4, 5, 6):
        rows = [r for r in scale['rows'] if r['model_index'] == index]
        cells = []
        for dataset in ('wikitext_validation', 'c4_development'):
            values = [r['relative_ppl_percent'] for r in rows if r['dataset'] == dataset]
            cells.append(f'+{min(values):.3f}% to +{max(values):.3f}%')
        lines.append(f'| {rows[0]["model"]} | {cells[0]} | {cells[1]} |')
    lines += ['', 'Both methods decrease in observed loss at every tested size on both',
        'datasets. However, the adjacent C4 intervals and the 1.5B-to-3B WikiText',
        'intervals cross zero. This is encouraging descriptive evidence, not a',
        'confirmed monotonic scaling law. There is no matched coupled-channel Qwen',
        'frontier in this batch; OPT hardware comparisons must not be transferred',
        'to Qwen by ignoring its gated producer.', '',
        '## Fresh-data replication', '',
        'The predeclared gate requires both fixed seeds, on both datasets, to remain',
        'within +5% dense PPL and beat the equal-work channel control by at least 1%.',
        'It passed. The 64 new official-C4 validation documents exclude previously',
        'recorded document hashes. Calibration seeds share a training pool and can',
        'overlap. WikiText test is secondary and was used in earlier project stages.', '',
        '| Seed | Fresh-C4 CC change | Fresh-C4 channel change | CC versus channel |',
        '|---:|---:|---:|---:|']
    for row in replication['rows']:
        if row['dataset'] == 'c4_confirmation':
            lines.append(f'| {row["seed"]} | {row["cc_dense_relative_percent"]:+.3f}% | '
                f'{row["matched_channel_dense_relative_percent"]:+.3f}% | {row["cc_vs_matched_channel_percent"]:+.3f}% |')
    lines += ['', 'Both descriptive paired C4 intervals favor CC. They resample documents,',
        'not calibration seeds; two seeds are insufficient for precise population',
        'claims. [Frozen gate and full results](results/gcp_replication_20261121k/REPORT.md).', '',
        '## Actual task behavior', '',
        'The first fixed replication seed was evaluated on all 1,838 PIQA validation',
        'items using the pinned official zero-shot task. This public task is an',
        'exploratory screen, not a new untouched task confirmation.', '',
        '| Model endpoint | Primary accuracy | Correct items |',
        '|---|---:|---:|']
    for row in task['rows']:
        lines.append(f'| {row["method"]} | {row["accuracy_percent"]["acc"]:.3f}% | {row["correct"]["acc"]} |')
    lines += ['', 'Every CC-versus-reference paired interval crosses zero, including those',
        'for the secondary normalized metric. Matching the dense point estimate does',
        'not establish equivalence, and PPL gains do not prove accuracy superiority.',
        '[Raw-response audit and intervals](results/gcp_downstream_20261121m/REPORT.md).', '',
        '## How much hardware overhead can the quality margin fund?', '',
        'At the frozen +5% PPL limit on both development datasets, compare CC with',
        'the least-work *observed* eligible channel point. Restrict packed tiles to',
        '42 complete groups / 126 lanes, avoiding groups straddling a 128-column',
        'boundary. Static counts include attention projections and the vocabulary',
        'head at every scored token, but omit input service and nonlinear operations.', '',
        '| OPT model | Conservative CC tile reduction versus eligible channel control |',
        '|---|---:|']
    for row in frontier['quality_gates']:
        if row['limit_percent'] == 5 and row['cc_method'] == 'nm_ria_lsa_ls':
            lines.append(f'| {row["model"]} | {100*(1-row["group_aligned_tile_ratio"]):.3f}% |')
    lines += ['', 'The sampled frontier is sparse and does not optimize over every channel',
        'budget or algorithm. At +10%, the equal-work 7/8 channel control becomes',
        'eligible and the additional CC overhead no longer has this margin.',
        '[All thresholds and payload accounting](results/gcp_frontier_20261121h/REPORT.md).', '',
        'A physical frontend study measures the direct interface, three lane flags,',
        'and a compact two-bit deletion index at 16 and 128 receiver rows. All six',
        'RTL, mapped-netlist and final-netlist 300-cycle checks complete. At 128 rows,',
        'deletion indexing reduces cell area by 2.327% relative to lane flags but',
        'increases it by 27.367% relative to the direct interface. The 33.3% selector-',
        'bit reduction is not a 33.3% circuit-area reduction.', '',
        'This Nangate45 global-route study has ideal clocks and no MAC, complete',
        'array, CTS/hold closure or external input fabric. Its component ratio cannot',
        'be reported as whole-chip cost. A full tile may need 168 distinct input words',
        'instead of 128. The [conditional area-time analysis](results/chain_frontend_20261121/BREAK_EVEN.md)',
        'exposes the unknown frontend share and input-service slowdown explicitly.',
        '[Physical evidence and preserved simulator failure](results/chain_frontend_20261121/REPORT.md).', '',
        '## Novelty and next decisive experiment', '',
        'The original OBS-grouping and locality-grouping candidates failed their',
        'promotion gates. The present result does not promote them retrospectively.',
        'LS compensation, channel permutations, larger-model compressibility and',
        'two-choice packed lanes already have relevant prior art. The defensible',
        'contribution is currently an audited empirical quality/cost boundary.', '',
        'The next decisive systems experiment is one integrated direct/CC array with',
        'the same MACs, interfaces, clock constraints, SRAM service and workload.',
        'Use the saved masks and charge input demand, metadata, padding, fill/drain',
        'and the actual vocabulary-head policy. A result above break-even must remain',
        'negative. This can be investigated locally before spending on larger models.', '',
        'For a method-level paper, also reproduce strong SparseGPT/SliceGPT/RIA',
        'baselines under their recommended settings and the declared scope; neither',
        'a global OBS channel selector nor this shared-harness RIA control covers that',
        'requirement. A new method needs a separate novelty check and a frozen test',
        'on fresh data. Do not continue searching on the current confirmation set.', '',
        '## Answers to the original questions', '',
        '- **Can CC work without fine-tuning?** Yes, at the specific moderate FFN-',
        '  output compression scope above, using substantial calibration and one',
        '  analytical compensation fit. This does not imply arbitrary sparsity works.',
        '- **Why can it retain quality?** Row-dependent supports preserve choices',
        '  that common-channel removal discards, and the LS objective restores local',
        '  outputs. That explains the construction; it is not a causal proof that',
        '  this is the only mechanism behind the held-out differences.',
        '- **Are Transformers easier than CNNs?** Not established. A matched CNN',
        '  study with compensation, calibration and execution costs is still missing.',
        '- **Is the project now a publishable new algorithm?** Not established. It',
        '  has a replicated positive quality result, a complete size characterization',
        '  and measured component limits. Novelty, strong full-method controls and',
        '  integrated system benefit remain separate publication requirements.', '',
        '## Reproduction', '',
        'Use the [GCP runbook](../cluster/gcp/README.md), frozen protocol/source',
        'archives, raw loss/task records and physical evidence manifest. The CPU',
        'analyzers replay stored evidence; they are not clean-machine GPU reruns.',
        'Failures, the FP16-to-BF16 Qwen continuation and both unsuccessful grouping',
        'candidates remain available. GPU wall times from shared workers are not',
        'performance measurements. This update is generated by',
        '[write_research_update.py](../cluster/gcp/write_research_update.py).', '']
    path = ROOT/'validation/GCP_RESEARCH_RESULT.md'
    path.write_text('\n'.join(lines), encoding='utf-8')
    print(path)


if __name__ == '__main__':
    main()
