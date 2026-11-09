"""Verify all physical runs and derive absolute/conditional costs, never chip speed."""
import hashlib,json,math,re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from ccpack.cost_bounds import equal_area_mac_threshold
BASE=ROOT/'validation/results/hardware_frontend_v2'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    records=[];lib='/mnt/d/CS2420/Project/.cache/proposalc/hardware/nangate45/lib/NangateOpenCellLibrary_typical.lib'
    for rows in [1,16,128]:
        for alpha in [1,2,4,8]:
            out=BASE/f'a{alpha}_r{rows}';r=json.loads((out/'record.json').read_text());assert r['status']=='completed'
            assert f'PASS alpha={alpha} rows={rows} cycles=300' in (out/'rtl_sim.log').read_text()
            gate=out/('gate_sim_verilator.log' if rows==128 else 'gate_sim.log')
            assert f'PASS alpha={alpha} rows={rows} cycles=300' in gate.read_text()
            logfile=out/'structural_check.log';net='/mnt/d/CS2420/Project/'+(out/'mapped.v').relative_to(ROOT).as_posix()
            with logfile.open('w') as f:
                p=subprocess.run(['wsl','-d','Ubuntu','--','yosys','-p',f'read_liberty -lib {lib}; read_verilog {net}; hierarchy -check -top cc_frontend; check -assert'],stdout=f,stderr=subprocess.STDOUT)
            assert p.returncode==0,logfile
            log=(out/'openroad.log').read_text()
            r['reported_electrical_violations']=log.count('(VIOLATED)')
            r['setup_met_at_5ns']=float(r['physical']['worst_slack_ns'])>=0
            r['register_path_required_ns_including_uncertainty']=5.-float(r['physical']['register_slack_ns'])
            r['cell_area_per_receiver_um2']=r['physical']['cell_area_um2']/rows
            wire=re.findall(r'Total wirelength[^\n]*',log)
            r['wirelength_log_lines']=wire
            r['artifact_sha256']={p.name:sha(p) for p in [out/'mapped.v',out/'physical.v',out/'physical_metrics.json',out/'constraints.sdc',out/'openroad.log',gate]}
            records.append(r)
    for r in records:
        base=next(x for x in records if x['alpha']==1 and x['rows']==r['rows'])
        r['extra_area_per_receiver_um2']=r['cell_area_per_receiver_um2']-base['cell_area_per_receiver_um2']
        r['area_ratio_vs_direct_frontend']=r['physical']['cell_area_um2']/base['physical']['cell_area_um2']
        r['illustrative_mac_area_threshold_um2']={str(gain):equal_area_mac_threshold(1+gain,1,base['cell_area_per_receiver_um2'],r['extra_area_per_receiver_um2']) for gain in [.01,.03,.05,.1]}
    summary={'complete':True,'configurations':12,'records':records,
             'tools':{'yosys':'0.33 / 2584903a060','openroad':'26Q2-1164-g08f67ee5ec','icarus':'12.0','verilator':'5.020'},
             'library_manifest_sha256':sha(ROOT/'.cache/proposalc/hardware/nangate45/manifest.json'),
             'scope':'Registered 16-bit input network only. Nangate45 typical corner; ideal clock; global-route RC. No FP16 MAC, CTS, detailed route/DRC, power, silicon measurement, or full-system acceleration.'}
    (ROOT/'validation/results/hardware_frontend_summary.json').write_text(json.dumps(summary,indent=2))
    lines=['# Hardware input frontend: tool measurements','',summary['scope'],'',
           'Twelve designs compare alpha 1/2/4/8 at 1/16/128 receivers with identical interfaces and floorplan dimensions within each receiver count. All RTL and mapped-netlist simulations execute 300 checked cycles. The 128-receiver mapped test uses Verilator after an Icarus timeout. Every netlist passes a Liberty-aware structural check. Pilot logs are preserved and excluded.','',
           '![Measured input-network area and register timing](./figures/phase4/hardware_frontend.png)','',
           '| Receivers | Alpha | Mapped cell area (um²) | Post-repair cell area (um²) | Extra area / receiver vs alpha 1 | Register-path requirement (ns) | Electrical violations reported |',
           '|---:|---:|---:|---:|---:|---:|---:|']
    for r in records:lines.append(f'| {r["rows"]} | {r["alpha"]} | {r["synthesis"]["area"]:.3f} | {r["physical"]["cell_area_um2"]:.3f} | {r["extra_area_per_receiver_um2"]:.3f} | {r["register_path_required_ns_including_uncertainty"]:.4f} | {r["reported_electrical_violations"]} |')
    lines+=['','The register-path requirement includes the declared 50 ps uncertainty and is extracted from this frontend at a 5 ns constraint. It is not the full MAC or chip clock period. Signal RC is estimated after global routing; no clock tree or power result is provided. Receiver placements are free within a square macro, not constrained to a physical systolic column, so a real array may have different wire lengths. Residual electrical violations, if present above, remain unresolved.','',
            '## Conditional area break-even','',
            'For unchanged frequency and ideal, continuously divisible PE throughput: with quality-matched work gain g = T_channel / T_CC - 1, the MAC area must exceed ΔA_frontend / g - A_direct_frontend. This is only a screening bound. A real implementation must include fixed chip area, integer PE counts/array dimensions, actual tiling, memory and routing schedules. Provisioned selector area is paid even when a particular layer uses channel pruning.','',
            '| Alpha at 128 receivers | MAC-area threshold for 1% work gain | 3% | 5% | 10% |','|---:|---:|---:|---:|---:|']
    for r in records:
        if r['rows']==128 and r['alpha']>1:
            v=r['illustrative_mac_area_threshold_um2'];lines.append(f'| {r["alpha"]} | '+' | '.join(f'{v[str(x)]:.1f}' for x in [.01,.03,.05,.1])+' |')
    lines+=['','Thresholds are in um² per PE under this predictive library. They are conditional examples, not measured MAC areas or claims of savings.','',
            '## Cycle/clock break-even','',
            'Let T_ref and T_CC be quality-matched linear tile-cycle work, U unchanged work, R additional routing/stall work, and q = f_CC / f_ref. Speedup is q(T_ref + U)/(T_CC + U + R). To exceed target s, R must be less than q(T_ref + U)/s - T_CC - U. If this allowance is zero or negative, positive selector/routing work cannot pay off under those assumptions. Tile counts become cycle work only after explicitly assuming equal time per tile and a valid input schedule.','',
            'For the old 75% ideal linear comparison including the head, T_ref=7,542 and T_CC=6,246. At equal clock and a 1.2x target, R < 39 - U/6. The old 75% recipes failed the quality gate; this arithmetic is not a usable speedup result. The fair same-quality curve supplies the relevant newer comparison.','',
            'Reproduce with [the hardware runner](../hardware/run_frontend.py); constraints and caveats are in [the protocol](../hardware/PROTOCOL.md). Detailed records and hashes are in [the machine-readable summary](./results/hardware_frontend_summary.json).','']
    (ROOT/'validation/HARDWARE_FRONTEND_REPORT.md').write_text('\n'.join(lines),encoding='utf8')
    print(json.dumps({'configurations':12,'all_setup_met':all(r['setup_met_at_5ns'] for r in records),'residual_electrical_violations':sum(r['reported_electrical_violations'] for r in records)},indent=2))

if __name__=='__main__':main()
