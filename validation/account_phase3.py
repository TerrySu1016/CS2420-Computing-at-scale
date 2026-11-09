"""Explicit tile/encoding bounds and an unvalidated mux interface sensitivity."""
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from ccpack.moderate import allocation,work_record

records=[]
for rho in [.875,.75]:
    for recipe in ['uniform_cc','uniform_channel','tile_family_cc']:
        h=work_record(allocation(recipe,rho),'channel' if recipe=='uniform_channel' else 'cc')
        records.append({'recipe':recipe,'rho':rho,**{k:v for k,v in h.items() if k!='layers'}})
mux=[]
for alpha in [2,4,8]:
    selector=alpha.bit_length()-1
    mux.append({'alpha':alpha,'data_width_bits':16,'input_bits_at_one_cell_if_all_streams_parallel':16*alpha,
                'selector_bits_per_full_group_cell':selector,
                'two_input_one_bit_mux_equivalents_per_16bit_cell':16*(alpha-1),
                'balanced_mux_logic_levels':selector})
penalties=[]
decode_margins=[]
for r in records:
    if r['recipe']!='tile_family_cc':continue
    dense_work=r['dense_tiles']+r['head_tiles']
    compressed_work=r['tiles']+r['head_tiles']
    # Work units have meaning only under the declared equal-time-per-tile model.
    # With unchanged other work A and incremental routing time R, speed is
    # (dense_work+A)/(compressed_work+A+R).
    target=1.2
    margin=dense_work/target-compressed_work
    decode_margins.append({'rho':r['rho'],'dense_linear_tiles_with_head':dense_work,
                          'compressed_linear_tiles_with_head':compressed_work,
                          'incremental_overhead_fraction_for_any_speedup_if_other_work_zero':dense_work/compressed_work-1,
                          'target_speedup':target,
                          'routing_allowance_tile_time_units_if_other_work_zero':margin,
                          'routing_allowance_fraction_of_compressed_linear_time':margin/compressed_work,
                          'max_unchanged_other_work_tile_time_units_at_target_with_zero_routing':margin/(1-1/target),
                          'formula':'R <= D/target - C - A*(1-1/target), where D/C include the head; negative allowance means impossible in this model.'})
    for area in [0,.05,.10,.20]:
        for clock in [1.,.95,.90]:
            penalties.append({'rho':r['rho'],'extra_area_per_mac_fraction_assumed':area,'clock_ratio_assumed':clock,
                              'ideal_block_ratio':r['ideal_block_ratio'],
                              'continuous_equal_area_throughput_proxy':r['ideal_block_ratio']*clock/(1+area)})
out={'scope':'Analytical interface and work accounting, not RTL synthesis or measured latency/area.',
     'records':records,'mux_interface':mux,'hypothetical_area_clock_sensitivity':penalties,
     'decode_target_overhead_margins':decode_margins,
     'limits':[
       'The mux equivalents describe a binary selection tree only, excluding MACs, registers, buffers and wiring.',
       'Maximum fan-in provisions physical mux/routing resources even when a runtime group is a singleton. Compressed metadata bytes do not measure fabricated mux area.',
       'Per-cell parallel input width does not imply alpha times DRAM traffic. Broadcast, forwarding and temporal serialization change the schedule.',
       'The continuous equal-area proxy ignores integer array geometry and non-MAC area. Assumed area/clock penalties are not estimates from a technology library.',
       'Alpha 4 and 8 have not been validated for model quality in phase 3. The 2019 bit-serial interface is not a parallel FP16 implementation.',
       'Quality comparisons at the same ideal tile count require additional area, clock, bandwidth and schedule evidence before claiming the same hardware.'
     ]}
(ROOT/'validation/results/phase3_hardware_bounds.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
print(json.dumps({'bounds':[{k:r[k] for k in ['recipe','rho','tiles','ideal_block_ratio','ideal_decode_with_head_ratio']} for r in records],'mux_interface':mux},indent=2))
