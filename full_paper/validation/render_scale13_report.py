"""Render the audited scale analysis with literal layout labels safe in Markdown."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
r = json.loads((ROOT / 'validation/results/scale13_execution_audit_v2.json').read_text())
assert r['status'] == 'audited'
lines = ['# Historical OPT-1.3B scale point under the corrected execution contract', '',
         'Secondary analysis of existing results; no new model run or confirmation data. The controls are the historical compensated FFN-only family. This is not a refined head/FFN comparison.', '',
         '| Workload | Input words/clock | Direct layout | CC layout | CC/direct area-times-cycles |',
         '|---|---:|---|---|---:|']
for row in r['six_circuit_frontier']:
    direct, cc = [row[k]['layout'].replace('|', ' / ') for k in ['direct', 'cc']]
    lines.append(f"| {row['kind']} {row['length']} | {row['input_words_per_cycle']} | {direct} | {cc} | {row['ratio']:.6f} |")
lines += ['', 'Both platforms choose their least-cost option among the six timing-closed original/broadcast circuits; direct also has dense fallback. Values below one favor CC only under this stated cross-scale model.', '',
          '## Same-budget C4 comparisons', '']
for row in r['paired_c4_descriptive']:
    lines.append(f"- Budget {row['rho']}: CC/graph PPL ratio {row['ppl_geometric_mean_ratio']:.6f}; nominal paired-document 95% interval {row['ppl_ratio_nominal_95_interval']}. Conditional on one construction and chosen after development outcomes.")
lines += ['', '## Limits', ''] + ['- ' + item for item in r['limitations']]
lines += ['', 'The initial reporting-schema failure is preserved in the [execution extension](SCALE13_EXECUTION_EXTENSION.md). The CPU cache change preserves the earlier schedule equations; it is not a new hardware acceleration result.',
          '', '[Complete numerical audit](results/scale13_execution_audit_v2.json).']
(ROOT / 'validation/SCALE13_EXECUTION_REPORT.md').write_text('\n'.join(lines) + '\n')
