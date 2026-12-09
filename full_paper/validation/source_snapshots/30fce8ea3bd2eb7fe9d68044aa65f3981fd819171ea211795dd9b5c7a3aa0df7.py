"""Report corrected execution costs without assigning unearned quality wins."""
import json, math, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from validation.prepare_phase3 import digest
from validation.provenance import snapshot


def main():
    path=ROOT/'validation/results/strong_control_schedule_v2.json'
    raw=json.loads(path.read_text());assert raw['status']=='completed'
    assert raw['supersedes_inconsistent_matrix_names'] and raw['new_quality_evaluations']==0
    for p,sha in {**raw['source_sha256'],**raw['source_records_sha256']}.items():
        assert digest(ROOT/p)==sha,p
    rows=raw['workloads'];assert len(rows)==936
    def get(model,method,kind,length,bw,cluster,seed=None):
        rr=[r for r in rows if r['model']==model and r['method']==method
            and r['kind']==kind and r['length']==length and r['input_words_per_cycle']==bw
            and r['cluster']==cluster and r['final_query_only'] and r.get('seed')==seed]
        assert len(rr)==1
        return rr[0]
    frontier=[]
    for cluster in [1,4,8]:
        for kind,length in [('prefill',128),('prefill',2048),('decode',128),('decode',2048)]:
            for bw in [64,128,256]:
                dense=get('opt350','dense',kind,length,bw,cluster,0)['cycles']
                pairs=[]
                for seed in [0,1,2]:
                    cc=get('opt350','cc_sensitive',kind,length,bw,cluster,seed)
                    graph=get('opt350','graph_sensitive',kind,length,bw,cluster,seed)
                    assert cc['rho']==.9 and graph['rho']==.935
                    baseline=min(dense,graph['cycles'])
                    pairs.append({'seed':seed,'cc_cycles':cc['cycles'],'graph_cycles':graph['cycles'],
                        'baseline_with_dense_fallback_cycles':baseline,'allowable_area_premium':baseline/cc['cycles']-1})
                frontier.append({'cluster':cluster,'kind':kind,'length':length,'input_words_per_cycle':bw,
                    'seed_pairs':pairs,'minimum_allowable_area_premium':min(p['allowable_area_premium'] for p in pairs),
                    'maximum_allowable_area_premium':max(p['allowable_area_premium'] for p in pairs)})
    first=[]
    for kind,length in [('prefill',128),('prefill',2048),('decode',128),('decode',2048)]:
        first.append({'kind':kind,'length':length,'input_words_per_cycle':128,'cluster':1,
            'method_cycles':{m:get('opt125',m,kind,length,128,1)['cycles'] for m in
                ['dense','cc','graph_fine','graph_kl','graph_heads','slice512']},
            'quality_matched':False})
    physical={}
    for alpha in [1,2]:
        p=ROOT/f'validation/results/post_route_hold/k1_a{alpha}/record.json'
        physical[str(alpha)]={'record_sha256':digest(p),'record':json.loads(p.read_text())}
    # The connected-tile auditor owns the metric extraction and timing tests.
    connected_path=ROOT/'validation/results/connected_tile_summary.json'
    connected=json.loads(connected_path.read_text());assert connected['status']=='audited'
    # Explicitly use the final repaired areas, rather than historical frontend costs.
    for entry in physical.values():
        rec=entry['record'];assert rec['status']=='completed' and rec['timing_closed'] and rec['electrical_checks_passed']
    direct=physical['1']['record']['physical']['cell_area_um2']
    ccarea=physical['2']['record']['physical']['cell_area_um2']
    premium=ccarea/direct-1
    summary={'status':'audited','source_records_sha256':{str(path.relative_to(ROOT)):digest(path),
        str(connected_path.relative_to(ROOT)):digest(connected_path)},'analysis_source_sha256':snapshot([Path(__file__)]),
        'physical_records':physical,'linear_records':162,'workload_records':936,'opt125_fixed_layout_costs':first,
        'opt350_development_frontier':frontier,'k1_repaired_area_premium':premium,
        'k1_cross_scale_sensitivity_passes':sum(premium<r['minimum_allowable_area_premium'] for r in frontier if r['cluster']==1),
        'confirmation_opened':False,'main_result_gate_pass':False}
    text='# Corrected costs for stronger structural controls and generation\n\n'
    text+='The corrected run contains 162 linear cost records and 936 generation records. It reproduces all 36 previous OPT-350M workload summaries under their old convention and leaves every OPT-125M workload unchanged. Source and input hashes were rechecked. No new model-quality score was obtained.\n\n'
    text+='## Correction and execution convention\n\n'
    text+='The first extension applied final-block query pruning to short CC operator names but missed fully qualified graph names. Its OPT-350M final-query comparison is invalid. The preserved [erratum](STRONG_CONTROL_SCHEDULE_EXTENSION.md) and a naming-invariance test document the correction. Only [v2 raw results](results/strong_control_schedule_v2.json) support the new comparison.\n\n'
    text+='For generation prefill, retain all final-block keys and values, but compute its query, attention output, output projection, FFN and SliceGPT shortcuts only for the last token. Compute the vocabulary projection and OPT-350M project-out only for that token. Apply this ordinary optimization to every method. Four functional tests verify last-token logits, the full cache and next-token decode, including pruned heads and SliceGPT. It is not a new compression method.\n\n'
    text+='## OPT-125M: fixed-layout costs, not matched-quality winners\n\n'
    text+='128 input words/clock, 128-by-128 logical tiles, one-hop row forwarding:\n\n'
    text+='| Workload | Dense | CC | FFN fine | FFN KL allocation | Heads + FFN | SliceGPT 512 |\n|---|---:|---:|---:|---:|---:|---:|\n'
    for r in first:
        text+=f"| {r['kind']} {r['length']} | "+' | '.join(f'{n:,}' for n in r['method_cycles'].values())+' |\n'
    text+='\nHead pruning reduces QK/AV work and KV storage as well as projection dimensions. SliceGPT includes both shortcut transforms and its restored 768-wide final output/vocabulary projection. These initializers have different quality; this table cannot identify a quality-matched winner. The equal-recovery study must supply that comparison.\n\n'
    text+='## OPT-350M: allowable additional area\n\n'
    text+='These are the existing development frontiers: CC at 90% nominal columns and the refined graph at 93.5%, with three previously used seeds. Each cell is the minimum allowable area premium across paired seeds, with the original dense model as a baseline fallback. It is a deterministic sensitivity range, not a confidence interval or fresh seed confirmation.\n\n'
    text+='| Row broadcast K | Workload | 64 words/clock | 128 words/clock | 256 words/clock |\n|---:|---|---:|---:|---:|\n'
    for cluster in [1,4,8]:
        for kind,length in [('prefill',128),('prefill',2048),('decode',128),('decode',2048)]:
            rr=[r for r in frontier if r['cluster']==cluster and r['kind']==kind and r['length']==length]
            text+=f'| {cluster} | {kind} {length} | '+' | '.join(f"{r['minimum_allowable_area_premium']:.3%}" for r in rr)+' |\n'
    text+=f'\nThe repaired K=1 connected 8-by-4 macro has an area premium of **{premium:.4%}** at the same 10 ns constraint. It exceeds all twelve K=1 workload allowances. Thus this cross-scale sensitivity comparison supplies no net area-times-cycle win. K=4/8 physical comparisons are pending; both CC and direct baselines receive the same architecture choices.\n\n'
    text+='## Limits\n\nThe cost uses serial weight/input phases, full input candidate delivery, nonuniform issue calendars and explicit dynamic attention. It does not price SRAM banking, global-array wiring, calendar control, nonlinear operations, output burst ports or energy. The physical macro is 8-by-4; the execution model is 128-by-128. A ratio between them is a sensitivity study, not measured whole-chip acceleration. A final comparison must allow the strongest eligible baseline to choose its own hardware setting.\n\n'
    text+='- [Protocol](STRONG_CONTROL_SCHEDULE_PROTOCOL.md)\n- [Audited summary](results/strong_control_schedule_summary.json)\n- [Connected hardware](CONNECTED_TILE_REPORT.md)\n'
    (ROOT/'validation/results/strong_control_schedule_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    (ROOT/'validation/STRONG_CONTROL_SCHEDULE_REPORT.md').write_text(text,encoding='utf8')
    print('STRONG COST AUDITED',summary['k1_cross_scale_sensitivity_passes'])


if __name__=='__main__':main()
