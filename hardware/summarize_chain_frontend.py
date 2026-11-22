"""Report only completed, functionally checked frontend circuits; preserve raw evidence."""
import hashlib
import json
from pathlib import Path
import tarfile

ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'.cache/chain_frontend_20261121'
OUT=ROOT/'validation/results/chain_frontend_20261121'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parent=json.loads((OUT/'result.json').read_text())
    continuation=json.loads((OUT/'continuation.json').read_text())
    check=json.loads((OUT/'physical_check.json').read_text())
    records=[r for r in parent['records'] if r['rows']==16]+continuation['records']
    if continuation['status']!='completed' or check['status']!='completed' or len(records)!=6:
        raise ValueError('All declared measurements and final-netlist checks must complete')
    if len(check['records'])!=6:
        raise ValueError('Final checks missing')
    raw=[]
    for r,verified in zip(records,check['records']):
        directory=BUILD/f'r{r["rows"]}_m{r["mode"]}'
        if r['status']!='completed' or verified['status']!='passed' or (r['rows'],r['mode'])!=(verified['rows'],verified['mode']):
            raise ValueError('Design check mismatch')
        if sha(directory/'physical.v')!=r['physical_netlist_sha256'] or verified['physical_sha256']!=r['physical_netlist_sha256']:
            raise ValueError('Physical netlist differs from the measured/checked circuit')
        if sha(directory/'tb_physical.sv')!=sha(directory/'tb_gate.sv'):
            raise ValueError('Pre/post-route checks used different oracle vectors')
        sim='gate_sim.log' if r['rows']==16 else 'verilator_sim.log'
        for log in ('rtl_sim.log',sim,'physical_sim.log'):
            if 'PASS 300 cycles' not in (directory/log).read_text():
                raise ValueError('Simulation completion marker missing')
        if r['rows']==128 and not r['electrical_checks_passed']:
            raise ValueError('Final electrical check failed')
        for name in ('tb.sv','tb_gate.sv','tb_physical.sv','rtl_sim.log',sim,'physical_sim.log',
                     'physical_compile.log','synth.ys','synth.log','stat.json','mapped.v',
                     'openroad.log','physical_metrics.json','physical.v','constraints.sdc'):
            raw.append(directory/name)
    raw += [BUILD/'cells.v',BUILD/'flow_r16.tcl',BUILD/'flow_r128.tcl']
    manifest={p.relative_to(ROOT).as_posix():sha(p) for p in raw}
    archive=OUT/'raw_evidence.tar.gz'
    if archive.exists():
        old=json.loads((OUT/'archive_manifest.json').read_text())
        if old['files_sha256']!=manifest or old['archive_sha256']!=sha(archive):
            raise ValueError('Do not overwrite a changed evidence archive')
    else:
        with tarfile.open(archive,'w:gz') as tar:
            for path in raw:
                tar.add(path,arcname=path.relative_to(ROOT).as_posix())
        (OUT/'archive_manifest.json').write_text(json.dumps(dict(files_sha256=manifest,archive_sha256=sha(archive)),indent=2)+'\n')
    comparisons=[]
    lines=['# Three-of-four input frontend: measured component costs', '',
        'Three variants implement a direct three-lane broadcast, three lane-selection',
        'flags, or a two-bit deletion index. The last two represent the identical four',
        'valid choices per row and use two possible inputs per packed lane. This identity',
        'and compact selector coding are established ideas, not a new sparse format.', '',
        '| Rows | Variant | Flip-flops | Cell area (um2) | Worst setup slack (ns) | Register setup slack (ns) |',
        '|---:|---|---:|---:|---:|---:|']
    names=('direct','lane flags','deletion index')
    for r in records:
        p=r['physical']
        lines.append(f'| {r["rows"]} | {names[r["mode"]]} | {r["flops"]} | {p["cell_area_um2"]:.3f} | '
                     f'{float(p["worst_slack_ns"]):.6f} | {float(p["register_slack_ns"]):.6f} |')
    lines += ['', '## Encoding comparison', '']
    for rows in (16,128):
        selected=sorted([r for r in records if r['rows']==rows],key=lambda r:r['mode'])
        a,b,c=(r['physical']['cell_area_um2'] for r in selected)
        if len({r['physical']['die_side_um'] for r in selected})!=1:
            raise ValueError('Different physical floorplans within a comparison')
        entry=dict(rows=rows,index_vs_flags_area_percent=100*(c/b-1),index_vs_direct_area_percent=100*(c/a-1),
                   side_um=selected[0]['physical']['die_side_um'],lanes=3*rows)
        comparisons.append(entry)
        lines.append(f'- {rows} rows, common {entry["side_um"]} um square floorplan: deletion indexing changes '
            f'frontend cell area by {entry["index_vs_flags_area_percent"]:+.3f}% versus lane flags and '
            f'{entry["index_vs_direct_area_percent"]:+.3f}% versus direct broadcast.')
    lines += ['', 'Selector storage drops from three bits to two per row/group, a 33.3%',
        'reduction in selector bits. That is not a 33.3% circuit-area reduction and',
        'does not apply to weight storage. Per-lane overhead remains nonzero.', '',
        '## Verification and limits', '',
        '- All six RTL, synthesized-netlist and final physical-netlist simulations',
        '  completed the same 300-cycle oracle with explicit pass markers. These',
        '  are targeted functional checks, not exhaustive formal equivalence.',
        '- The 128-row final electrical reports have explicit markers and no slew/',
        '  capacitance/fanout violations. Historical 16-row JSON mixes repair-stage',
        '  diagnostics into its electrical field; do not interpret it as a final',
        '  violation count. The unedited raw logs remain available.',
        '- Nangate45 typical library, 5 ns constraint, 5 fF output load, ideal clock,',
        '  placement plus global-route parasitics. No CTS, hold closure, SDF test,',
        '  detailed routing, energy measurement or silicon result is established.',
        '- The circuit carries opaque 16-bit words. It contains no MAC arithmetic,',
        '  weight SRAM, complete array schedule or external input-delivery fabric.',
        '  Do not turn its component area ratio into whole-chip speedup, or add it',
        '  to a separately registered MAC without removing duplicated interfaces.',
        '- The first 128-row Icarus attempt was interrupted and returned zero without',
        '  its completion marker. Its parent `logic_passed` label is invalid. The',
        '  separate continuation explicitly corrected this and preserved the failure.', '',
        '## Reproduction inputs', '',
        'The lossless [raw archive](raw_evidence.tar.gz) and [manifest](archive_manifest.json)',
        'contain all selected testbenches, cell models, mapped/physical netlists,',
        'constraints, synthesis statistics and raw logs. Verify the archive hash',
        'before extracting its workspace-relative paths into a separate checkout.',
        'Build directories, generated C++ objects and tool executables are excluded.',
        'Protocols and executable drivers are under the repository hardware directory.', '']
    (OUT/'summary.json').write_text(json.dumps(dict(comparisons=comparisons,
        records=records,final_netlist_checks=check['records'],hardware_speedup_measured=False,
        evidence_sha256={p.name:sha(p) for p in (OUT/'result.json',OUT/'continuation.json',OUT/'physical_check.json')}),indent=2)+'\n')
    (OUT/'REPORT.md').write_text('\n'.join(lines),encoding='utf-8')
    print(json.dumps({'circuits':6,'comparisons':comparisons,'archive_bytes':archive.stat().st_size}))


if __name__=='__main__':
    main()
