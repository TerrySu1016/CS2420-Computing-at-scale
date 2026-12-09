"""Audit all six shared-selection macros and preserve unfavorable measurements."""
import hashlib,json,math,sys
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'validation/results/shared_selection_hw'
sys.path.insert(0,str(ROOT))
from validation.audit_selection_physical import audit_physical

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    launch=json.loads((BASE/'launch.json').read_text());rows=[]
    assert launch['rows']==32 and launch['target_period_ns']==10
    for alpha,k in [(1,1),(2,1),(2,4),(2,8),(2,16),(2,32)]:
        out=BASE/f'a{alpha}_k{k}';r=json.loads((out/'record.json').read_text())
        assert r['status']=='completed' and (r['alpha'],r['k'],r['rows'])==(alpha,k,32)
        assert r['source_sha256']==launch['source_sha256'] and r['launch_sha256']==sha(BASE/'launch.json')
        assert r['cycles']==2112 and r['checked_outputs']==67584
        assert r['expected_flops']==16*alpha+32*80+math.ceil(32/k)*(alpha-1).bit_length()
        assert r['shared_activation_bank_verified'] and r['vector_sha256']==sha(out/'vectors.txt')
        for name in ['rtl_sim.log','gate_sim.log']:
            assert f'PASS alpha={alpha} rows=32 cycles=2112 outputs=67584' in (out/name).read_text()
        for name,h in r['source_sha256'].items():
            assert sha(ROOT/'validation/source_snapshots'/(h+Path(name).suffix))==h
        p=r['physical'];assert p['clock_period_ns']==10
        violations=[s for s in (out/'openroad.log').read_text().splitlines() if '(VIOLATED)' in s and 'slack' not in s]
        r['electrical_violation_lines']=violations
        r['eligible_at_10ns']=float(p['worst_slack_ns'])>=0 and not violations
        r['register_period_requirement_ns']=10-float(p['register_slack_ns'])
        r['raw_sha256']={n:sha(out/n) for n in ['record.json','mapped.v','physical.v','physical_metrics.json','rtl_sim.log','gate_sim.log','openroad.log','constraints.sdc','vectors.txt']}
        rows.append(r)
    assert len({(r['physical']['die_width_um'],r['physical']['die_height_um']) for r in rows})==1
    for r in rows:r['area_ratio']=r['physical']['cell_area_um2']/rows[0]['physical']['cell_area_um2']
    physical_audit=audit_physical(ROOT,[(BASE/f"a{r['alpha']}_k{r['k']}",r) for r in rows])
    summary={'complete':True,'records':rows,'all_functional_checks_passed':True,'physical_audit':physical_audit,
             'all_timing_and_electrical_checks_passed':all(r['eligible_at_10ns'] for r in rows),'analysis_source_sha256':sha(Path(__file__)),
             'retained_physical_attempts':[a for r in rows for a in r.get('physical_execution_attempts',[])],
             'scope':'32 streaming receivers with one shared activation bank in a common wider macro; signal global-route RC, ideal clock with its physical net excluded, free internal placement. No CTS/clock-wire cost, detailed route, memory/controller, gather scheduling, full array or measured model speedup.'}
    (ROOT/'validation/results/shared_selection_hw_summary.json').write_text(json.dumps(summary,indent=2))
    lines=['# Shared-selection macro measurements','',summary['scope'],'',
           'All six configurations are included, including any timing or electrical failures. Each RTL and mapped netlist checks 2,112 input cycles and 67,584 receiver outputs using independent group selectors and distinct per-receiver operands.','',
           '| alpha | Shared rows k | Cell area (um2) | Area overhead | Setup slack (ns) | Electrical violations | Eligible |',
           '|---:|---:|---:|---:|---:|---:|---|']
    for r in rows:
        p=r['physical'];lines.append(f"| {r['alpha']} | {r['k']} | {p['cell_area_um2']:.2f} | {r['area_ratio']-1:.3%} | {float(p['worst_slack_ns']):.4f} | {len(r['electrical_violation_lines'])} | {r['eligible_at_10ns']} |")
    lines+=['','The area denominator is the newly measured 32-receiver direct-input baseline. Do not combine these ratios with the old 16-receiver baseline.',
            'Before any completed physical result, the flow was refined to skip only the ideal clock net. Assertions verify that no data net crosses the skipped fanout cutoff. All eight original/control circuits use the same refined flow. The first incomplete all-net invocation and its partial log are retained; see [the physical-flow refinement](../hardware/SELECTION_PHYSICAL_V2_PROTOCOL.md).',
            'The tall 146 by 4,424 um direct-input baseline then failed global routing with congestion (GRT-0116). That failure is retained. All reported cases instead use the common 284 by 2,216 um wider reference bank, declared before any packed-circuit physical result or D quality evaluation. This does not establish feasibility of the failed tall column; see [the wider-bank protocol](../hardware/SELECTION_BANK_LAYOUT_PROTOCOL.md).',
            'One selector per k rows reduces dynamic selector bits, but full-macro area also includes arithmetic, registers, conversion, fanout repair and routing. These measurements do not establish a 1/k full-chip area law.',
            'The rectangle is a common 25%-density floorplan sized from the largest synthesized case. Cells are free to move; no per-PE placement fences constrain a specific systolic layout.',
            'The interface assumes alpha ready FP16 activations plus per-receiver weights and partial sums. Supplying those inputs and placing outputs are not a demonstrated memory schedule.',
            'There is one physical implementation per case. Small timing differences are not a repeated maximum-frequency measurement.','',
            '![Measured area and timing](figures/directions/shared_selection_hardware.png)','',
            '[Protocol](../hardware/SHARED_SELECTION_PROTOCOL.md) | [Raw hashes and measurements](results/shared_selection_hw_summary.json)','']
    (ROOT/'validation/SHARED_SELECTION_HW_REPORT.md').write_text('\n'.join(lines),encoding='utf8')
    rr=rows[1:];fig,axs=plt.subplots(1,2,figsize=(10,4),layout='constrained')
    labels=[str(r['k']) for r in rr]
    axs[0].bar(labels,[100*(r['area_ratio']-1) for r in rr],color='#3478a5')
    axs[0].set(xlabel='Shared rows k',ylabel='Area overhead vs direct (%)',title='32 receivers, alpha=2')
    axs[1].plot(labels,[r['register_period_requirement_ns'] for r in rr],'o-')
    axs[1].axhline(10,color='gray',ls=':');axs[1].set(xlabel='Shared rows k',ylabel='Register-path requirement (ns)',title='Global-route RC; ideal clock')
    out=ROOT/'validation/figures/directions';out.mkdir(parents=True,exist_ok=True)
    for ext in ['png','pdf']:fig.savefig(out/('shared_selection_hardware.'+ext),dpi=180)
    plt.close(fig)
    print(json.dumps({'complete':True,'area_ratios':[r['area_ratio'] for r in rows],'all_eligible':summary['all_timing_and_electrical_checks_passed']}))

if __name__=='__main__':main()
