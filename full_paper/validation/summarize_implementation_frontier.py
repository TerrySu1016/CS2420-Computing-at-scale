"""Compare the best eligible direct and CC implementation across all K choices."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from validation.prepare_phase3 import digest
from validation.provenance import snapshot


def main():
    sources={};designs=[]
    def read(path):
        p=ROOT/path;sources[path]=digest(p);return json.loads(p.read_text())
    configurations=[('one_hop',1,a,f'validation/results/ws_tile_v3/a{a}',f'validation/results/post_route_hold/k1_a{a}') for a in [1,2]]
    configurations += [('broadcast',k,a,f'validation/results/row_broadcast/k{k}_a{a}',f'validation/results/post_route_hold/k{k}_a{a}') for k in [4,8] for a in [1,2]]
    configurations += [('predecode',k,a,f'validation/results/connected_predecode/k{k}_a{a}',f'validation/results/connected_predecode_hold/k{k}_a{a}') for k in [4,8] for a in [1,2]]
    for family,k,a,parent_dir,final_dir in configurations:
        parent=read(parent_dir+'/record.json');final=read(final_dir+'/record.json')
        assert parent['status']==final['status']=='completed'
        assert parent['rtl_simulation']==parent['mapped_simulation']=='passed'
        assert final['parent_record_sha256']==sources[parent_dir+'/record.json']
        assert digest(ROOT/final_dir/'physical.v')==final['physical_netlist_sha256']
        for name,sha in {**parent['source_sha256'],**final['source_sha256']}.items():assert digest(ROOT/name)==sha,name
        p=final['physical'];assert parent['physical']['die_side_um']==796 and p['clock_period_ns']==10.
        eligible=final['timing_closed'] and final['electrical_checks_passed']
        designs.append({'id':f'{family}_k{k}_a{a}','family':family,'cluster':k,'alpha':a,
            'mapped_area_um2':parent['synthesis']['area'],'final_area_um2':p['cell_area_um2'],
            'setup_slack_ns':p['setup_slack_ns'],'hold_slack_ns':p['hold_slack_ns'],
            'eligible':eligible,'parent':parent_dir,'final':final_dir})
    schedule=read('validation/results/strong_control_schedule_v2.json');assert schedule['status']=='completed'
    rows=schedule['workloads'];workloads=[]
    for kind,length in [('prefill',128),('prefill',2048),('decode',128),('decode',2048)]:
        for bw in [64,128,256]:
            options={1:[],2:[]}
            for design in designs:
                if not design['eligible']:continue
                for method in (['dense','graph_sensitive'] if design['alpha']==1 else ['cc_sensitive']):
                    values=[]
                    for seed in [0,1,2]:
                        selected=[r for r in rows if r['model']=='opt350' and r['method']==method and r['kind']==kind
                            and r['length']==length and r['input_words_per_cycle']==bw and r['cluster']==design['cluster']
                            and r['final_query_only'] and r.get('seed')==(0 if method=='dense' else seed)]
                        assert len(selected)==1
                        values.append(selected[0]['cycles']*design['final_area_um2'])
                    options[design['alpha']].append({'design':design['id'],'method':method,
                        'area_times_cycles':values,'worst_seed_cost':max(values)})
            assert all(options.values()),'At least one timing-closed implementation per platform is required'
            direct=min(options[1],key=lambda r:(r['worst_seed_cost'],r['design']))
            cc=min(options[2],key=lambda r:(r['worst_seed_cost'],r['design']))
            ratios=[a/b for a,b in zip(cc['area_times_cycles'],direct['area_times_cycles'])]
            workloads.append({'kind':kind,'length':length,'input_words_per_cycle':bw,'direct':direct,'cc':cc,
                'cc_to_direct_area_times_cycle_ratios':ratios,'passes_all_old_development_seeds':max(ratios)<1,
                'all_implementation_options':options})
    summary={'status':'audited','source_sha256':snapshot([Path(__file__)]),'source_records_sha256':sources,
        'designs':designs,'workloads':workloads,'quality_frontier':'Old development seeds: CC 0.90, refined FFN graph 0.935.',
        'implementation_selection':'One hardware design per platform/workload minimizing worst-seed cost; direct may choose original dense.',
        'physical_geometry':[8,4],'logical_geometry':[128,128],'confirmation_opened':False,'main_result_gate_pass':False}
    out=ROOT/'validation/results/implementation_frontier_summary.json'
    out.write_text(json.dumps(summary,indent=2)+'\n')
    text='# Connected implementation frontier with an optimized direct baseline\n\n'
    text+='All ten declared implementations completed RTL/mapped checks and physical flows. Only final timing/electrical-closed designs are eligible. Every circuit uses the same die, library, clock, load, CTS/routing and final hold-repair settings. Source and final-netlist identities were audited.\n\n'
    text+='| Family | K | Alpha | Final area (um^2) | Setup (ns) | Hold (ns) | Eligible |\n|---|---:|---:|---:|---:|---:|---|\n'
    for d in designs:
        text+=f"| {d['family']} | {d['cluster']} | {d['alpha']} | {d['final_area_um2']:.3f} | {d['setup_slack_ns']:.6f} | {d['hold_slack_ns']:.6f} | {d['eligible']} |\n"
    text+='\n## Fixed-quality development sensitivity\n\n'
    text+='For each workload, both platforms choose one design minimizing their worst cost over the three old development seeds. The direct platform may use the original dense model. Candidate and baseline choose independently; a weaker direct circuit is never retained merely to favor CC. Ratios below one favor CC in the area-times-cycles metric.\n\n'
    text+='| Workload | Input words/clock | Direct design | CC design | Paired ratio range | All three favorable |\n|---|---:|---|---|---|---|\n'
    for r in workloads:
        rr=r['cc_to_direct_area_times_cycle_ratios']
        text+=f"| {r['kind']} {r['length']} | {r['input_words_per_cycle']} | {r['direct']['design']} | {r['cc']['design']} | {min(rr):.6f} to {max(rr):.6f} | {r['passes_all_old_development_seeds']} |\n"
    text+='\n## Scope\n\n'
    text+='This joins a measured 8-by-4 physical macro to a 128-by-128 logical schedule. It is a scaling sensitivity, not a routed full array or measured whole-chip acceleration. It omits SRAM/banking, calendar control, global wiring, output buffering and energy. Timing uses a typical corner and global-route parasitics. Mapped-netlist simulation precedes CTS/repair; the final buffered netlists were not separately formally proved.\n\n'
    text+='The quality frontier still uses the older CC and FFN-only graph recipes. New survivor rules, stronger OPT-350M head/FFN controls and independent confirmation can move that frontier. A favorable row here is conditional evidence; it is not a completed paper main result. Broadcast and shared conversion are established implementation techniques.\n\n'
    text+='[Numerical audit](results/implementation_frontier_summary.json) | [Execution interpretation](EXECUTION_BOUNDARY_ANALYSIS.md) | [Corrected workload costs](STRONG_CONTROL_SCHEDULE_REPORT.md)\n'
    (ROOT/'validation/IMPLEMENTATION_FRONTIER_REPORT.md').write_text(text,encoding='utf8')
    print('IMPLEMENTATION FRONTIER AUDITED',sum(r['passes_all_old_development_seeds'] for r in workloads),flush=True)


if __name__=='__main__':main()
