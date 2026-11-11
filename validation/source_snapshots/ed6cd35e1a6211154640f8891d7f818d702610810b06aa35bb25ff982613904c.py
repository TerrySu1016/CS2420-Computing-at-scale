"""Audit already completed issue-schedule experiments; do not evaluate quality."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

paths = [ROOT/'validation/results/aperiodic_schedule.json',
         ROOT/'validation/results/aperiodic_second_model.json']
first, second = [json.loads(p.read_text()) for p in paths]
for raw in [first, second]:
    assert raw['status'] == 'completed' and raw['new_quality_evaluations'] == 0
    for name, expected in raw['source_sha256'].items():
        assert digest(ROOT/name) == expected, name
    assert all(r['cycles'] <= r['periodic_cycles'] for r in raw['records'])
assert len(first['checks']) == 12 and len(first['records']) == 48
assert len(second['mask_checks']) == 72 and len(second['records']) == 63
assert len(second['workloads']) == 12
rows = []
for r in second['workloads']:
    for policy in ['cycles', 'periodic_cycles']:
        cc = r['cc_with_dense_fallback'][policy]
        graph = r['graph_with_dense_fallback'][policy]
        assert abs(graph/cc-1-r['allowed_extra_area_times_clock'][policy]) < 1e-14
    rows.append({k: r[k] for k in ['kind','length','input_words_per_cycle',
        'cc_with_dense_fallback','graph_with_dense_fallback','allowed_extra_area_times_clock']})
summary = {'status':'audited', 'source_sha256':snapshot([Path(__file__)]),
    'raw_sha256':{str(p.relative_to(ROOT)):digest(p) for p in paths},
    'actual_weight_checks':12, 'second_model_support_hash_checks':72,
    'new_quality_evaluations':0, 'main_result_gate':False, 'workloads':rows,
    'scope':'Finite input calendar and serial metadata preload; controller area, banking and whole-chip costs unmeasured.'}
(ROOT/'validation/results/aperiodic_schedule_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
fig, ax = plt.subplots(figsize=(9,4.5))
labels=[]; old=[]; new=[]
for r in rows:
    if r['kind'] == 'decode' and r['input_words_per_cycle'] != 128:
        continue
    labels.append(f"{r['kind']} {r['length']}\nB={r['input_words_per_cycle']}")
    old.append(100*r['allowed_extra_area_times_clock']['periodic_cycles'])
    new.append(100*r['allowed_extra_area_times_clock']['cycles'])
x=list(range(len(labels)))
ax.bar([v-.19 for v in x],old,.38,label='Periodic issue',color='#b9c7cf')
ax.bar([v+.19 for v in x],new,.38,label='Greedy + periodic fallback',color='#167a8d')
ax.axhline(0,color='black',linewidth=.7)
ax.set_xticks(x,labels,fontsize=8)
ax.set_ylabel('Allowed extra area × clock period (%)')
ax.set_title('OPT-350M: equal-quality development frontier (+10% dense PPL)')
ax.legend(frameon=False,fontsize=8)
ax.grid(axis='y',alpha=.2);ax.set_axisbelow(True)
fig.text(.5,.015,'Logical cycle margin only; physical controller and memory costs are not included.',ha='center',fontsize=8)
fig.tight_layout(rect=(0,.045,1,1))
out=ROOT/'validation/figures/aperiodic_schedule';out.mkdir(parents=True,exist_ok=True)
for ext in ['png','svg']:fig.savefig(out/f'cost_boundary.{ext}',dpi=180)
text = '''# Nonuniform input issue: a useful but limited improvement

The same feasible issue scheduler is applied to CC, structural pruning and the
dense fallback. At OPT-350M's existing +10% development-quality frontier, it
turns the 128-token, 128-input-word/cycle prefill comparison from a negative
2.269% allowance into a positive 1.513% allowance for extra area times clock
period. This is a logical cycle margin, not measured net acceleration.

The scheduler does not change weights, supports, grouping, or accumulation
order. A one-bit-per-cycle issue calendar and its serialized preload are charged.
It chooses the original periodic schedule whenever that schedule is cheaper.
The physical calendar/address controller, SRAM banking, output buffering and
global routing remain unmeasured. No optimality or broad scheduling novelty is
claimed; stream interleaving and filling pipeline gaps are established ideas.

## Workload results

Both methods use their maximum cost over the three previously evaluated
compression seeds, with a dense fallback. This is conservative cost selection,
not independent quality confirmation or a confidence interval. The graph
frontier is rho=0.935 and CC is rho=0.90. Both output projection and vocabulary
projection run only for the final prompt token. QK/AV products are counted;
the assumed unfused prefill attention performs full-square products.

| Workload | Length | Input words/cycle | Periodic allowance | Nonuniform allowance |
|---|---:|---:|---:|---:|
'''
for r in rows:
    a=r['allowed_extra_area_times_clock']
    text += f"| {r['kind']} | {r['length']} | {r['input_words_per_cycle']} | {100*a['periodic_cycles']:.3f}% | {100*a['cycles']:.3f}% |\n"
text += '''
At OPT-125M's fixed 75% CC development point, B=128 and 128 tokens, issue
scheduling lowers CC cycles to 3,289,110, but the structural baseline still
requires fewer cycles (3,246,276). At 2048 tokens the corresponding values are
17,822,016 and 15,468,996. The existing input-volume lower bound is not violated.
These fixed 125M layouts have not both passed the matched-quality gate.

## Validation and interpretation

The source/hash audit covers 12 actual-weight numerical checks, 48 first-model
cost cases, 72 exact second-model support hashes, 63 second-model linear cost
cases, and 12 generation workloads. All original periodic costs and input
volumes are reproduced before comparison. No new PPL evaluations were made.
Separate nonuniform RTL/mapped-netlist checks are tracked in their own records;
their status is not inferred from the logical schedule tests.

The result shows that periodic issue can overestimate the penalty of mixed
input arities, especially for short prompts. It does not remove the input-volume
penalty or establish a CC accelerator win. Any physical premium above the
tabulated allowance erases the corresponding cycle advantage.

- [Raw first-model experiment](results/aperiodic_schedule.json)
- [Raw second-model experiment](results/aperiodic_second_model.json)
- [Audited summary](results/aperiodic_schedule_summary.json)
- [Cost-boundary figure](figures/aperiodic_schedule/cost_boundary.png)
- [Input-service lower bound](INPUT_SERVICE_BOUND.md)
- [Nonuniform RTL protocol](../hardware/APERIODIC_RTL_PROTOCOL.md)
'''
(ROOT/'validation/APERIODIC_SCHEDULE_REPORT.md').write_text(text,encoding='utf-8')
print('APERIODIC SUMMARY AUDITED',len(rows))
