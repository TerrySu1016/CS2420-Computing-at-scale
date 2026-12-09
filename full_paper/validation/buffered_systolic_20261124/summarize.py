"""Publish measured clock counts without conflating them with silicon timing."""
import argparse,hashlib,json,sys
from collections import Counter
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def selection_coverage(out):
    cases=json.loads((out/'cases.json').read_text());lines=iter((out/'cc1.txt').read_text().splitlines())
    seen=set();counts=Counter();mixed=groups=0
    decoding={7:0,6:1,4:2,0:3}
    for header in lines:
        cid,n,ii,stall,tiles=map(int,header.split());key=(cases[cid]['seed'],cases[cid]['layer']);fresh=key not in seen
        for _ in range(n):next(lines)
        for tile in range(tiles):
            for _ in range(16):next(lines)
            selectors=[int(next(lines).split()[1],16) for _ in range(4)]
            for g in range(4):
                deleted=[decoding[(v>>(3*g))&7] for v in selectors]
                if fresh:counts.update(deleted);groups+=1;mixed+=int(len(set(deleted))>1)
            for _ in range(n*16+n):next(lines)
        seen.add(key)
    result=dict(unique_weight_endpoints=len(seen),row_group_deletion_counts=dict(sorted(counts.items())),
                unique_groups=groups,groups_with_different_row_choices=mixed)
    (out/'selection_coverage.json').write_text(json.dumps(result,indent=2)+'\n');return result
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=ROOT/'validation/results/buffered_systolic_final_20261124');a=p.parse_args();out=a.out
    status=json.loads((out/'status.json').read_text())
    if status['status']!='completed':raise RuntimeError('Do not publish an incomplete physical run as completed')
    records=json.loads((out/'cycles.json').read_text());launch=json.loads((out/'launch.json').read_text())
    assert sha(out/'cycles.json')==status['cycles_sha256']
    phys=[json.loads((out/f'cc{cc}/record.json').read_text()) for cc in (0,1)]
    assert all(r['mapped_simulation']=='passed' for r in phys)
    assert all(r['post_physical_simulation']=='passed' for r in phys)
    area_ratio=phys[1]['physical']['cell_area_um2']/phys[0]['physical']['cell_area_um2']
    timing_pass=all(float(r['physical']['worst_slack_ns'])>=0 and float(r['physical']['hold_slack_ns'])>=0 for r in phys)
    periods=[10-float(r['physical']['worst_slack_ns']) for r in phys]
    coverage=selection_coverage(out)
    components=[('initial_psum_cycles','Initial partial sums'),('map_cycles','Index installation'),
        ('weight_cycles','Weight and selector installation'),('fill_control_cycles','Fill control'),
        ('source_word_cycles','Accepted source words'),('source_stall_cycles','Source stalls'),
        ('run_cycles','Array run, including startup/drain'),('output_cycles','Final output transfer')]
    for r in records:
        assert sum(r[k] for k,_ in components)==r['total_cycles']
        assert r['source_word_cycles']==48*r['tokens']
    pairs=[]
    for cid in range(status['paired_workloads']):
        d=next(r for r in records if r['id']==cid and not r['cc']);c=next(r for r in records if r['id']==cid and r['cc'])
        speed=d['total_cycles']/c['total_cycles']
        pairs.append(dict(id=cid,seed=d['seed'],layer=d['layer'],tokens=d['tokens'],issue_interval=d['issue_interval'],source_stalls=d['source_stalls'],
            dense_cycles=d['total_cycles'],cc_cycles=c['total_cycles'],dense_run_cycles=d['run_cycles'],cc_run_cycles=c['run_cycles'],
            cycle_speedup=speed,cycle_reduction_percent=100*(1-1/speed),
            setup_period_sensitivity_speedup=speed*periods[0]/periods[1],
            optimistic_dense_no_index_install_cycles=d['total_cycles']-d['map_cycles'],
            speedup_vs_dense_no_index_install=(d['total_cycles']-d['map_cycles'])/c['total_cycles'],
            max_cc_clock_period_increase_percent=100*(speed-1),
            cell_area_ratio=area_ratio,common_clock_area_latency_ratio=area_ratio/speed,
            dense_estimated_latency_us=d['total_cycles']*.01 if timing_pass else None,
            cc_estimated_latency_us=c['total_cycles']*.01 if timing_pass else None))
    quality_path=ROOT/'validation/results/gcp_replication_20261121k/summary.json'
    quality=json.loads(quality_path.read_text())
    for name,h in quality['evidence_sha256'].items():assert sha(ROOT/name)==h
    downstream=ROOT/'validation/results/gcp_downstream_20261121m/REPORT.md'
    (out/'quality_reference.json').write_text(json.dumps(dict(summary_sha256=sha(quality_path),summary=quality,
        downstream_report=downstream.relative_to(ROOT).as_posix(),downstream_report_sha256=sha(downstream)),indent=2)+'\n')
    summary=dict(completed_utc=datetime.now(timezone.utc).isoformat(),cycles_sha256=sha(out/'cycles.json'),analysis_source_sha256=sha(Path(__file__)),selection_coverage=coverage,
                 paired_workloads=len(pairs),both_setup_and_hold_nonnegative=timing_pass,area_ratio=area_ratio,
                 physical=phys,pairs=pairs,quality_evidence='../gcp_replication_20261121k/summary.json',quality_summary_sha256=sha(quality_path),
                 hardware_evidence_level='RTL and mapped-netlist cycle measurement; global-route parasitic timing estimate; no silicon or FPGA')
    (out/'summary.json').write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n')
    lines=['# Integrated buffered CC systolic-array results','',
      'This experiment measures actual clocked RTL and synthesized-netlist execution of a 48-PE macro. It estimates timing and cell area using an open Nangate45 typical-cell flow at 1.10 V and 25 C. It is not a measurement from fabricated silicon, an FPGA, a GPU, or a cloud TPU.','',
      'Two different comparisons are required. GPU evaluation compares the original model with the one-shot compressed model to measure any quality loss. Hardware simulation compares ordinary execution and packed execution of the same compressed weights to test numerical correctness and clock counts. Passing the hardware check does not prove that compression preserves model quality; a small GPU PPL change does not prove hardware acceleration.','',
      '## Main result and baseline boundary','',
      f"All {len(pairs)} paired workloads passed RTL, mapped-netlist and post-physical-netlist functional verification. Indexed dense and CC compute the same compensated matrix bit for bit. The run segments use 25% fewer cycles with CC (three tiles instead of four); source transfers remain unchanged. Total-cycle gains are smaller once transfers and control are charged. This indexed-dense functional comparison is not sufficient to establish acceleration over an optimized ordinary contiguous-dense implementation.",'',
      '| Tokens | II | Periodic source stalls | Indexed dense cycles | CC cycles | Cycle speedup | Total-cycle reduction | CC/indexed-dense area-latency |',
      '|---:|---:|:---:|---:|---:|---:|---:|---:|']
    representatives=[v for v in pairs if v['seed']==23 and v['layer']==0]
    for v in representatives:
        lines.append(f"| {v['tokens']} | {v['issue_interval']} | {'yes' if v['source_stalls'] else 'no'} | {v['dense_cycles']} | {v['cc_cycles']} | {v['cycle_speedup']:.4f}x | {v['cycle_reduction_percent']:.3f}% | {v['common_clock_area_latency_ratio']:.4f} |")
    lines += ['', '### Stronger dense index-setup control','',
      'The measured dense macro installs all 48 original logical indices to execute the same learned-group order as CC. A native contiguous dense operator can generate addresses without loading those indices; preinstalled indices could also amortize this cost. As a post-run sensitivity, subtract the observed 48 map-installation clocks from dense alone, leaving every CC clock charged. This is an optimistic counter-derived dense control, not a separately implemented or timed circuit. Its area and frequency are unmeasured. It demonstrates why the preceding short-workload speedup must not be presented as a measured win over ordinary dense inference.','',
      '| Tokens, II=1, no source stalls | Dense with free index setup (cycles) | CC (cycles) | Dense/CC speedup |',
      '|---:|---:|---:|---:|']
    for v in representatives:
        if v['issue_interval']==1 and not v['source_stalls']:
            lines.append(f"| {v['tokens']} | {v['optimistic_dense_no_index_install_cycles']} | {v['cc_cycles']} | {v['speedup_vs_dense_no_index_install']:.4f}x |")
    lines += ['', 'Under this stronger control, short workloads lose and the 32-token II=1 advantage is only about 0.33%. Therefore the robust conclusion is functional CC feasibility and compute-segment savings, with workload/bandwidth/index-overhead conditions on total speed. An optimized contiguous-dense hardware control and larger integrated workloads are required for a strong overall acceleration claim.']
    lines += ['', 'The other five saved-weight endpoints have exactly the same control schedule and cycle counts. They validate different weights and selection patterns; they are not independent timing samples. Confidence intervals on deterministic cycle counts would be misleading. Area-latency below 1 is better. This metric does not replace a genuinely equal-area optimized architecture.', '',
      'The observed schedule obeys T_dense = 50N + 140 + 4(N-1)II + S and T_CC = 50N + 117 + 3(N-1)II + S, where S is the source stall count. Thus the total saving is 23 + (N-1)II clocks. These formulas are checked against observed simulation counters, not used as a substitute for running the circuit. II=1 is the primary schedule; II=2 is an explicitly slowed issue-rate control.','',
      'For 32 tokens, II=1 and no source stalls, the directly measured components are:', '',
      '| Component | Indexed dense clocks | CC clocks |', '|---|---:|---:|']
    breakdown=[next(r for r in records if r['seed']==23 and r['layer']==0 and r['tokens']==32 and r['issue_interval']==1 and not r['source_stalls'] and r['cc']==cc) for cc in (False,True)]
    for key,label in components:lines.append(f"| {label} | {breakdown[0][key]} | {breakdown[1][key]} |")
    lines += ['',f"Accepted input transfers alone account for {100*breakdown[0]['source_word_cycles']/breakdown[0]['total_cycles']:.2f}% of dense clocks. CC does not reduce these transfers in this implementation. This is why a 25% reduction in array-run clocks becomes only a {100*(1-breakdown[1]['total_cycles']/breakdown[0]['total_cycles']):.2f}% total-cycle reduction against indexed dense.",'',
      '![Measured cycle and estimated physical-cost tradeoff](buffered_tradeoff.png)','',
      '## Integrated physical estimates','',
      '| Design | Cell area (um^2) | Cell count | Setup slack at 10 ns | Hold slack | Setup-period sensitivity (ns) |',
      '|---|---:|---:|---:|---:|---:|']
    for cc,r in enumerate(phys):
        x=r['physical'];lines.append(f"| {'CC' if cc else 'Indexed dense'} | {x['cell_area_um2']:.3f} | {x['cell_count']} | {float(x['worst_slack_ns']):.6f} | {float(x['hold_slack_ns']):.6f} | {10-float(x['worst_slack_ns']):.6f} |")
    lines += ['',f"CC placed cell-area change relative to dense: **{100*(area_ratio-1):+.3f}%**. Both use the same die and constraints; clock-tree cells are included. The die footprint is identical: a lower sum of cell areas is not a measured reduction in chip size. The area-latency metric uses cell area. The reported parasitics come from global routing, not detailed routing or signoff. The final column is only 10 ns minus worst setup slack, not a measured maximum frequency. Electrical-violation reports are retained in each OpenROAD log.",'',
      'Both designs reuse one technology-mapped combinational FMA implementation, then flatten all gates for integrated physical design. This fixed arithmetic boundary avoids repeated synthesis and prevents cross-boundary arithmetic optimization equally in both designs. See the [declared mapping extension](../../buffered_systolic_20261124/HIERARCHICAL_FLOW_EXTENSION.md). RTL evidence is reused by checked hashes; every mapped circuit is then independently simulated against all original vectors. An earlier preparation was interrupted to correct the library-loading order before integrated synthesis; its source and log are retained.','']
    lines += ['Local WSL became unresponsive during design repair; no physical result from that interrupted run is treated as completed. The exact mapped circuits, vectors, Nangate45 files and OpenROAD installer continued on a dedicated CPU-only cloud VM under a two-hour STOP deadline. See the [cloud execution extension](../../buffered_systolic_20261124/CLOUD_CONTINUATION.md) and [deployment record](../../buffered_systolic_20261124/cloud_launch.json). This hardware continuation uses no GPU.','']
    lines += ['The first routed results had hold-timing problems. Both designs then received the same explicit 0.05 ns-margin hold repair, legalization and rerouting, with no change to clock or other constraints; added cells are included in the final area above. See the [declared hold-closure extension](../../buffered_systolic_20261124/ROUTED_HOLD_EXTENSION.md). Initial results remain in each record and initial physical log. The repaired physical netlists also pass all functional vectors; these are zero-delay functional simulations, not SDF timing simulations.','',
      '| Initial design before routed hold repair | Setup slack (ns) | Hold slack (ns) | Cell area (um^2) |',
      '|---|---:|---:|---:|']
    for cc,r in enumerate(phys):
        x=r['initial_physical'];lines.append(f"| {'CC' if cc else 'Indexed dense'} | {float(x['worst_slack_ns']):.6f} | {float(x['hold_slack_ns']):.6f} | {x['cell_area_um2']:.3f} |")
    lines += ['']
    lines += ['The cell-area comparison is specific to the implemented controllers: dense schedules one skewed bank read per column, while CC shares each read address across a four-word group and delays candidates locally. Controller sharing can offset extra selector/storage cells. A dense implementation using shared bank addresses plus local skew delays is an additional optimization control, not tested here. Therefore any observed area reduction is not an intrinsic claim that adding CC selectors makes every array smaller.','']
    if timing_pass:
        lines += ['Both designs have nonnegative reported setup and hold slack at the common 10 ns target. Conditional latency estimates at that target are:', '',
          '| Tokens, II=1, no source stalls | Indexed dense estimate (us) | CC estimate (us) |', '|---:|---:|---:|']
        for v in representatives:
            if v['issue_interval']==1 and not v['source_stalls']:lines.append(f"| {v['tokens']} | {v['dense_estimated_latency_us']:.2f} | {v['cc_estimated_latency_us']:.2f} |")
    else:lines+=['At least one design has a setup or hold violation. No achieved common-clock latency is claimed. Cycle counts and break-even clock ratios remain valid.']
    lines += ['', '## What is included','',
      '- Equal 4 x 12 FP16/FP32 PE count; dense has one candidate and CC has two choices per PE.',
      '- Index registers and requests in original logical index space, one 16-bit source response per accepted clock, 32-token activation banks, synchronous bank reads, candidate-sharing delays, row/column scheduling, connected PE links, and FP32 partial-sum storage/writeback.',
      '- Dense executes 48 original input positions over four tiles. CC executes 36 retained coefficients over three tiles. Both consume exactly 48N source words, including all four members of every group. No free prepermutation or activation-word reduction is assumed.',
      '- Map installation, weight and selector installation, input stalls, pipeline startup/drain, run start/completion, initial partial sums, and final output transfer all contribute to total cycles.', '',
      'A configuration clock accepts twelve FP16 weights and twelve selector-control bits; the selector bits are unused by dense. Initial/final partial sums use four FP32 words per clock. Input filling and computation are serialized; double buffering is not implemented. These explicit interfaces are part of the macro boundary, not a modeled off-chip memory subsystem.','',
      '## Functional evidence and quality boundary','',
      'The endpoint weights and learned group maps are frozen OPT-1.3B RIA+LS one-shot results for calibration seeds 23/37 and layers 0/11/23. Four output rows and twelve learned groups are used per endpoint. Source file and tensor hashes are checked, and packing restores the full endpoint weights bit for bit before the selected submatrix is tested. Activations and nonzero initial partial sums are seeded synthetic finite values, not a full-model inference trace.', '',
      f"Each simulator stage checks {sum(r['checked_tile_outputs'] for r in phys):,} FP32 tile outputs against an independent exact integer FMA oracle and the same number of stored partial sums. Dense and CC final outputs agree bit for bit. The mapped and post-physical netlist runs repeat the full RTL test set. No SGD, retraining, or new PPL evaluation occurs in this hardware experiment.",'',
      'One-shot here means post-training compression using calibration activations and least-squares weight compensation without gradient recovery training. Grouping and LS are offline preprocessing; the array consumes their resulting weights and selectors and does not solve LS during inference. The reported inference clocks exclude that one-time preprocessing cost and the host time spent building/running the simulator.', '',
      f"The six unique weight patches exercise all four possible deleted positions. Deletion counts by position are {coverage['row_group_deletion_counts']}; {coverage['groups_with_different_row_choices']} of {coverage['unique_groups']} groups choose different inputs in different output rows. Thus the actual-weight checks exercise row-dependent selection, not just a uniform deleted channel. See [selection coverage](selection_coverage.json).",'',
      'Separate [GPU quality evidence](../gcp_replication_20261121k/summary.json) measures original dense versus compensated CC model behavior. On the held-out C4 confirmation sample, PPL changes from 13.7427243 to 13.7991057 (+0.4103%) and 13.7933897 (+0.3687%). This is a small measured degradation, not a proof of zero accuracy loss. Those evaluations use GPU arithmetic, not the complete hardware reduction order. WikiText is a reused secondary endpoint. Full-model hardware-order PPL remains untested.', '',
      'The existing [PIQA downstream screen](../gcp_downstream_20261121m/REPORT.md) evaluates the same first replication seed: original dense and CC both answer 1,317 of 1,838 items correctly (71.654% raw accuracy). Different items change correctness: 17 improve and 17 regress. The descriptive paired accuracy-difference interval is -0.598 to +0.598 percentage points; normalized accuracy decreases by 0.544 points. Equal aggregate raw accuracy on this one task is not formal equivalence or a guarantee on other tasks, seeds or deployment arithmetic.', '',
      '## Limits on the claim','',
      'This result establishes finite-workload cycle savings for this small integrated design. It does not establish end-to-end LLM speedup, equal-area superiority for every workload, performance of a 128 x 128 implementation, or performance at another technology node. The upstream source memory is modeled by a one-word service interface; an external DRAM controller, outer full-model sequencer, host, attention QK/AV, nonlinear operators and KV traffic are outside the macro. The memories here are synthesized logic/register banks, not characterized SRAM macros. Power is not measured.', '',
      'The stronger dense index control is not a no-go theorem for CC. In an FFN with elementwise activation, a permutation P can be absorbed into producer rows and consumer columns: W1_new = P W1, b1_new = P b1, W2_new = W2 P^T. This preserves the mathematical function and could place learned groups contiguously without an explicit activation-permutation kernel. A gated FFN requires permuting both producers consistently. That producer-layout implementation, its actual controller cost, and full-model floating-point behavior have not been tested here; no speed or PPL benefit from it is counted in these results. It is also a known type of channel-reordering transformation, not an algorithmic-novelty claim.', '',
      'The older [six-model shared-feeder analysis](../shared_feeder_20261123/REPORT.md) is a distinct 128 x 128 analytical schedule experiment with wider input bandwidth and an idealized memory boundary. Its dense path already charges zero index metadata, so the new small-macro index sensitivity does not alter those old records. Its 4.7–7.4% linear-workload cycle reductions cannot be combined with this 48-PE timing ratio as though they were a single implemented full accelerator. Qwen BF16 GPU evidence is not validated by this FP16 circuit.', '',
      '## Reproduction and raw records','',
      '- [Declared protocol](../../buffered_systolic_20261124/PROTOCOL.md)',
      '- [Mapping extension](../../buffered_systolic_20261124/HIERARCHICAL_FLOW_EXTENSION.md)',
      '- [Measured counters for all cases](cycles.json)',
      '- [Paired results and physical metadata](summary.json)',
      '- [Source and tool versions](launch.json)',
      '- [Endpoint weight audit](weight_audit.json)',
      '- Dense: [RTL log](cc0/rtl_sim.log), [mapped-netlist log](cc0/gate_sim.log), [physical log](cc0/openroad.log), [constraints](cc0/constraints.sdc)',
      '- CC: [RTL log](cc1/rtl_sim.log), [mapped-netlist log](cc1/gate_sim.log), [physical log](cc1/openroad.log), [constraints](cc1/constraints.sdc)', '',
      '- Post-physical functional logs: [dense](cc0/physical_sim.log), [CC](cc1/physical_sim.log)',
      '- Initial pre-repair physical logs: [dense](cc0/initial_openroad.log), [CC](cc1/initial_openroad.log)', '',
      'Run the saved vector generator with the original endpoint cache, then run the hardware driver in WSL with Yosys, Icarus Verilog, Verilator, OpenROAD and the pinned libraries installed. Choose new output directories to preserve prior attempts:', '',
      '```text',
      '.venv-validation/Scripts/python.exe -B validation/buffered_systolic_20261124/vectors.py --out validation/results/buffered_vectors_NEW',
      'wsl -d Ubuntu -- python3 /mnt/d/CS2420/Project/validation/buffered_systolic_20261124/run.py --vectors /mnt/d/CS2420/Project/validation/results/buffered_vectors_NEW --out /mnt/d/CS2420/Project/validation/results/buffered_RTL_NEW --simulator iverilog --rtl-only',
      'wsl -d Ubuntu -- python3 /mnt/d/CS2420/Project/validation/buffered_systolic_20261124/physical.py --reference /mnt/d/CS2420/Project/validation/results/buffered_RTL_NEW --out /mnt/d/CS2420/Project/validation/results/buffered_physical_NEW',
      '```','',
      'The completed execution used the archived CPU-cloud continuation after WSL failed. Its [initial runner](../../buffered_systolic_20261124/cloud_run.py) uses the frozen source tree at /opt/cc-hw/source and writes /opt/cc-hw/output/result. The [hold-closure runner](../../buffered_systolic_20261124/run_closure.py) consumes that completed directory, applies [routed_hold.tcl](../../buffered_systolic_20261124/routed_hold.tcl), and writes a new /opt/cc-hw/closure/output/result directory. On the same prepared Linux environment, reproduce the final stage with python3 validation/buffered_systolic_20261124/run_closure.py; retain the original input directories and use a fresh output location/environment. These fixed paths and archived dependencies are required; this is not yet a portable clean-machine installer. The [collection record](collection.json) verifies the downloaded cloud generations, sizes and object checksums.','']
    (out/'REPORT.md').write_text('\n'.join(lines),encoding='utf-8')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,2,figsize=(11,4.3),layout='constrained')
    for ii,color in [(1,'#0072B2'),(2,'#D55E00')]:
        for stall in (False,True):
            vals=[v for v in representatives if v['issue_interval']==ii and v['source_stalls']==stall]
            axes[0].plot([v['tokens'] for v in vals],[v['cycle_speedup'] for v in vals],marker='o',color=color,
                         linestyle='--' if stall else '-',label=f"II={ii}, {'stalled' if stall else 'unstalled'} source")
    control=[v for v in representatives if v['issue_interval']==1 and not v['source_stalls']]
    axes[0].plot([v['tokens'] for v in control],[v['speedup_vs_dense_no_index_install'] for v in control],color='#555555',marker='s',linestyle=':',label='II=1 dense free-index sensitivity')
    axes[0].axhline(1,color='0.4',linewidth=1);axes[0].set(xlabel='Tokens per buffered workload',ylabel='Dense cycles / CC cycles',title='Clocked indexed baseline + stronger control',xticks=[1,8,32])
    axes[0].legend(fontsize=8);axes[0].grid(alpha=.2)
    vals=[v for v in representatives if v['issue_interval']==1 and not v['source_stalls']]
    labels=['Cell area']+[f'Area-latency\nN={v["tokens"]}' for v in vals]
    ratios=[area_ratio]+[v['common_clock_area_latency_ratio'] for v in vals]
    bars=axes[1].bar(labels,ratios,color=['#999999']+['#009E73' if x<1 else '#D55E00' for x in ratios[1:]])
    axes[1].axhline(1,color='0.3',linewidth=1);axes[1].set(ylabel='CC / indexed dense (lower is better)',title='Implemented macros at a common clock',ylim=(0,max(ratios)*1.18))
    axes[1].bar_label(bars,fmt='%.3f',padding=3)
    fig.suptitle('48-PE buffered macro: finite source bandwidth limits packing gains',fontsize=12)
    fig.savefig(out/'buffered_tradeoff.png',dpi=180);fig.savefig(out/'buffered_tradeoff.pdf');plt.close(fig)
    print(json.dumps(dict(paired_workloads=len(pairs),timing_pass=timing_pass,area_ratio=area_ratio,
        no_stall_ii1=[v for v in representatives if v['issue_interval']==1 and not v['source_stalls']]),indent=2))

if __name__=='__main__':main()
