"""Audit the extra independent-selection control and all common area profiles."""
import hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from validation.hardware_cost_profiles import measured_profiles
from validation.audit_selection_physical import audit_physical

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    base=ROOT/'validation/results/predecode_control_hw';launch=json.loads((base/'launch.json').read_text());audited=[]
    for alpha in [1,2]:
        out=base/f'a{alpha}_k1';r=json.loads((out/'record.json').read_text())
        assert r['status'] in ['completed','physical_failed'] and r['rows']==32 and r['k']==1
        assert r['source_sha256']==launch['source_sha256'] and r['launch_sha256']==sha(base/'launch.json')
        assert r['expected_flops']==16*alpha+32*(80+(alpha-1).bit_length())
        assert r['cycles']==2112 and r['checked_outputs']==67584
        assert r['vector_sha256']==sha(out/'vectors.txt')
        for name in ['rtl_sim.log','gate_sim.log']:
            assert f'PASS alpha={alpha} rows=32 cycles=2112 outputs=67584' in (out/name).read_text()
        for name,h in r['source_sha256'].items():
            assert sha(ROOT/'validation/source_snapshots'/(h+Path(name).suffix))==h
        required=['record.json','mapped.v','rtl_sim.log','gate_sim.log','openroad.log']
        required+=['physical.v','physical_metrics.json','constraints.sdc'] if r['status']=='completed' else ['failure_review.json']
        r['raw_sha256']={name:sha(out/name) for name in required}
        audited.append(r)
    evidence=measured_profiles(ROOT)
    physical_audit=audit_physical(ROOT,[(base/f"a{r['alpha']}_k1",r) for r in audited])
    summary={'complete':True,'functional_audit_passed':True,'control_records':audited,'profiles':evidence,'physical_audit':physical_audit,'analysis_source_sha256':sha(Path(__file__))}
    (ROOT/'validation/results/predecode_control_summary.json').write_text(json.dumps(summary,indent=2))
    lines=['# Activation conversion before independent selection','',
           'The control moves deterministic FP16-to-recoded-FP32 conversion to the shared activation bank, before each row independently selects its input. It preserves the raw FP16 interface, rounding, arithmetic, registers, reset and two-register latency. No mask or model weight changes.',
           'Both new cases pass the independent arithmetic vectors in RTL and mapped-cell simulation (2,112 cycles and 67,584 receiver outputs per case per simulation). This is a circuit implementation comparison, not a new sparse format or a new algebraic identity.','',
           '| Implementation | alpha | k | Absolute area (um2) | Setup slack (ns) | Eligible |',
           '|---|---:|---:|---:|---:|---|']
    for r in evidence['all_measurements']:
        area='unavailable: routing failed' if r['area_um2'] is None else f"{r['area_um2']:.2f}"
        slack='unavailable' if r['slack_ns'] is None else f"{r['slack_ns']:.4f}"
        lines.append(f"| {r['family']} | {r['alpha']} | {r['k']} | {area} | {slack} | {r['eligible']} |")
    baseline=evidence['selected_implementations'][0]
    lines+=['',f"Common denominator: **{baseline['family']} direct input, {baseline['area_um2']:.2f} um2**. The lowest eligible absolute direct-input area is used, so the baseline can benefit from the implementation change too.",'',
            '| Architecture k | Selected implementation | Global area ratio |','|---:|---|---:|']
    for k,r in evidence['selected_implementations'].items():
        lines.append(f"| {k} | {r['family']} | {evidence['area_ratios'][k]:.6f} |")
    lines+=['','All eight circuits attempt the exact same floorplan dimensions and 10 ns target. Seven finish physical measurement; the predecoded direct control fails global routing with GRT-0116. Its routed area and final timing are unavailable, and it is excluded. Timing failures and electrical violations are also excluded from the selected profiles but remain visible above.',
            'These are measurements in the common 284 by 2,216 um wider receiver-bank macro. The earlier 146 by 4,424 um direct baseline failed with routing congestion; its record remains in the original-control directory. The wider layout was declared before any packed-circuit physical outcome or D quality evaluation, and is not proof that a tall systolic column can route.',
            'All eight use the same signal-route-only refinement, with assertions that only the ideal clock net is skipped. Physical clock wires, clock buffering and their congestion/area effects are unmeasured; see [the declared refinement](../hardware/SELECTION_PHYSICAL_V2_PROTOCOL.md).',
            'Area is a whole-macro provisioning cost. A layer that happens to use dense or graph-pruned weights does not remove the selector hardware from a shared accelerator.',
            'Wider internal recoded wires and their fanout repair are included by placement/global-route measurement. CTS, detailed routing/DRC, power, SRAM and input-gather scheduling remain unmeasured.',
            'Moving a deterministic conversion before selection is a standard implementation transformation. The research evidence here is its measured effect on the payoff screen; no end-to-end speedup is claimed.',
            '![Common area comparison](figures/directions/predecode_control.png)','',
            '[Protocol](../hardware/PREDECODE_CONTROL_PROTOCOL.md) | [Raw evidence and selected profiles](results/predecode_control_summary.json) | [Original six circuits](SHARED_SELECTION_HW_REPORT.md)','']
    (ROOT/'validation/PREDECODE_CONTROL_REPORT.md').write_text('\n'.join(lines),encoding='utf8')
    independent=[r for r in evidence['all_measurements'] if (r['alpha']==1 or r['k']==1) and r['area_um2'] is not None]
    fig,ax=plt.subplots(figsize=(8,4),layout='constrained')
    labels=[r['family']+'\n'+('direct' if r['alpha']==1 else 'independent k=1') for r in independent]
    ax.bar(labels,[100*(r['area_um2']/baseline['area_um2']-1) for r in independent],color=['#8298aa' if r['alpha']==1 else '#3478a5' for r in independent])
    fig.supxlabel('Predecoded direct: routing congestion; no final area or timing',fontsize=9)
    ax.set(ylabel='Area overhead vs strongest direct (%)',title='Same 32 receivers, 10 ns target and floorplan')
    ax.axhline(0,color='gray',lw=.8)
    for ext in ['png','pdf']:fig.savefig(ROOT/'validation/figures/directions'/('predecode_control.'+ext),dpi=180)
    plt.close(fig)
    print(json.dumps({'complete':True,'area_ratios':evidence['area_ratios'],'selected_families':{k:r['family'] for k,r in evidence['selected_implementations'].items()}}))

if __name__=='__main__':main()
