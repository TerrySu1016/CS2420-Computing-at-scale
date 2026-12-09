"""Audit completed K=1 implementation and compare to logical cost allowances."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

parents=[];fixed=[];raw_hashes={}
for alpha in [1,2]:
    p=ROOT/f'validation/results/ws_tile_v3/a{alpha}/record.json';parent=json.loads(p.read_text())
    q=ROOT/f'validation/results/post_route_hold/k1_a{alpha}/record.json';rec=json.loads(q.read_text())
    assert parent['status']=='completed' and parent['rtl_simulation']==parent['mapped_simulation']=='passed'
    assert rec['status']=='completed' and rec['timing_closed'] and rec['electrical_checks_passed']
    assert rec['parent_record_sha256']==digest(p)
    assert rec['physical']['setup_slack_ns']>=0 and rec['physical']['hold_slack_ns']>=0
    assert parent['physical']['die_side_um']==796 and rec['physical']['clock_period_ns']==10.
    assert digest(q.parent/'physical.v')==rec['physical_netlist_sha256']
    for path,expected in rec['source_sha256'].items():assert digest(ROOT/path)==expected,path
    n=ROOT/f'validation/results/aperiodic_ws_gate/a{alpha}/record.json';nonuniform=json.loads(n.read_text())
    assert nonuniform['status']=='completed' and nonuniform['mapped_simulation']=='passed'
    assert digest(n.parent/'parent_logic_record.json')==nonuniform['parent_record_sha256']
    assert nonuniform['vectors']['checked_fp32_outputs']==1600
    parents.append(parent);fixed.append(rec)
    for source in [p,q,n]:raw_hashes[str(source.relative_to(ROOT))]=digest(source)
area_ratio=fixed[1]['physical']['cell_area_um2']/fixed[0]['physical']['cell_area_um2']
schedule=ROOT/'validation/results/aperiodic_second_model.json';s=json.loads(schedule.read_text())
assert s['status']=='completed';raw_hashes[str(schedule.relative_to(ROOT))]=digest(schedule)
workloads=[]
for r in s['workloads']:
    allowed=r['allowed_extra_area_times_clock']['cycles']
    workloads.append({'kind':r['kind'],'length':r['length'],'input_words_per_cycle':r['input_words_per_cycle'],
        'allowed_extra_area_times_clock':allowed,'measured_macro_area_premium':area_ratio-1,
        'area_normalized_cycle_ratio':area_ratio/(1+allowed),
        'premium_within_allowance':area_ratio<=1+allowed})
assert not any(r['premium_within_allowance'] for r in workloads)
summary={'status':'audited','source_sha256':snapshot([Path(__file__)]),'raw_sha256':raw_hashes,
    'physical':[r['physical'] for r in fixed],'macro_area_ratio':area_ratio,'workloads':workloads,
    'main_result_gate':False,'scope':'8x4 connected macro, Nangate45 typical, 10ns, CTS and global-route parasitics; 128x128 logical-workload sensitivity only.'}
(ROOT/'validation/results/connected_tile_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
text='''# Connected CC hardware: valid arithmetic, insufficient K=1 cost margin

The alpha=1 and alpha=2 8-by-4 connected tiles both pass exact RTL and mapped
arithmetic/forwarding checks. Under the same 796 um square die and 10 ns
clock target, both now pass setup, hold and final electrical checks after
the declared post-route repair extension. Clock trees and repair buffers
are included. The final alpha=2 cell-area premium is **%.4f%%**.

| Design | Cell area (um²) | Cells | Setup slack (ns) | Hold slack (ns) |
|---|---:|---:|---:|---:|
''' % (100*(area_ratio-1))
for alpha,r in zip([1,2],fixed):
    p=r['physical'];text+=f"| alpha={alpha} | {p['cell_area_um2']:.3f} | {p['cell_count']} | {p['setup_slack_ns']:.6f} | {p['hold_slack_ns']:.6f} |\n"
text+='''
The original flow repaired hold using placement estimates, but left a small
post-route hold violation. Those original results are retained. The extension
resumes the saved databases and applies identical fixed repair passes to both
designs; the added cells are charged in the table. It does not change arithmetic
precision or synthesis settings. The input/weight format is FP16, with ordered
FP32 fused accumulation; it is not the original CNN bit-serial MX design.

## Comparison with the fixed OPT-350M development frontier

The strongest positive logical allowance among the tested prefill/decode
workloads is about 3.33%, below this macro's premium. Thus importing this
measured premium into the declared logical cost model yields no positive
area-normalized result at the +10% quality frontier. A start-calendar controller
has not been priced and cannot be counted as free in a final accelerator.

| Workload | Context | Input words/cycle | Allowed premium | Area-normalized CC/graph cost |
|---|---:|---:|---:|---:|
'''
for r in workloads:
    text+=f"| {r['kind']} | {r['length']} | {r['input_words_per_cycle']} | {100*r['allowed_extra_area_times_clock']:.3f}% | {r['area_normalized_cycle_ratio']:.5f} |\n"
text+='''
This joins a measured **small-macro** premium to a **128-by-128 logical**
schedule. It is a sensitivity calculation, not a measured routed 128-by-128
array, chip throughput, or universal impossibility proof. The same typical
corner and fixed clock are used; maximum frequency and multi-corner signoff
were not measured. SRAM/banking, global wiring, controller, nonlinear work,
output buffering and finite partial-sum merge bandwidth remain outside this
macro. No energy result is claimed. Physical repair uses the implementation
tool's standard semantics; parent mapped simulation does not constitute
formal equivalence of the final physical netlist.

## Functional evidence

Each alpha passed 1,224 FP32 output checks under the original vectors and
1,600 additional output checks under irregular issue calendars, along with
forwarded FP16 word checks. Special values, nonzero incoming partial sums,
configuration/reset and consecutive/gapped tokens are covered. An independent
Icarus full-netlist cross-check resolved the earlier Verilator testbench
scheduling artifact; failed attempts remain preserved.

The lossless row-broadcast K=4/8 variants are a separate ongoing implementation
study. They must receive the same timing repair and baseline options before
being compared. No claim of an accelerator win is made here.

- [Audited numbers](results/connected_tile_summary.json)
- [Post-route extension](../hardware/POST_ROUTE_HOLD_EXTENSION.md)
- [Simulation diagnosis](../hardware/WS_GATE_DIAGNOSTIC_REPORT.md)
- [Logical scheduling results](APERIODIC_SCHEDULE_REPORT.md)
- [Original MX input contract](literature/original_mx_input_contract.md)
'''
(ROOT/'validation/CONNECTED_TILE_REPORT.md').write_text(text,encoding='utf8')
print('CONNECTED TILE AUDITED',area_ratio-1,'net-positive workload sensitivities',sum(r['premium_within_allowance'] for r in workloads))
