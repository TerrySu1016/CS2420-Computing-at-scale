"""An optimistic service lower bound, independent of the periodic scheduler."""
import json, math, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

out=ROOT/'validation/results/input_service_bound.json'
if out.exists():raise RuntimeError('Preserve service-bound diagnostic')
torch.set_num_threads(2)
launch=json.loads((ROOT/'validation/diverse_recovery_launch.json').read_text())
parent=launch['cc_parent'];assert digest(ROOT/parent['endpoint_path'])==parent['endpoint_sha256']
packed=torch.load(ROOT/parent['endpoint_path'],map_location='cpu',weights_only=True)
dense_path=ROOT/'.cache/proposalc/opt-125m/pytorch_model.bin'
dense=torch.load(dense_path,map_location='cpu',weights_only=True)
rows=[];live_inputs=weight_values=dead_candidates=paired_groups=0
names=['self_attn.k_proj','self_attn.v_proj','self_attn.q_proj','self_attn.out_proj','fc1','fc2']
for key in [f'{i}.{n}' for i in range(12) for n in names]+['lm_head']:
    full_key=f'model.decoder.layers.{key}.weight' if key!='lm_head' else 'lm_head.weight'
    w=packed[key]['weights'] if key in packed else dense[full_key].half()
    groups=packed[key]['groups'] if key in packed else [[j] for j in range(w.shape[1])]
    used=0;elided=0;pair_count=0
    for r0 in range(0,len(w),128):
        active=(w[r0:r0+128]!=0).any(0)
        used+=int(active.sum())
        for group in groups:
            if len(group)==2:
                pair_count+=1;elided+=2-int(active[group].sum())
    values=len(w)*len(groups)
    live_inputs+=used;weight_values+=values;dead_candidates+=elided;paired_groups+=pair_count
    rows.append({'key':key,'shape':list(w.shape),'physical_columns':len(groups),
                 'minimum_live_input_words_per_token':used,'stored_weight_values':values,
                 'dead_candidate_loads_per_token':elided,'paired_groups_over_row_tiles':pair_count})
raw=json.loads((ROOT/'validation/results/array_schedule.json').read_text())
checks=[]
for tokens in [1,16,128,2048]:
    for bw in [64,128,256]:
        graph=next(r for r in raw['records'] if r['mode']=='graph_kl' and r['tokens']==tokens and r['input_words_per_cycle']==bw)
        # Drop ALL metadata, all fill/drain, and all per-tile rounding. Any
        # valid serial-weight/input schedule is at least this expensive.
        input_bound=math.ceil(tokens*live_inputs/bw)
        weights_bound=math.ceil(weight_values/128)
        total=input_bound+weights_bound
        checks.append({'tokens':tokens,'input_words_per_cycle':bw,
                       'input_service_lower_bound':input_bound,'weight_service_lower_bound':weights_bound,
                       'optimistic_serial_lower_bound':total,
                       'graph_feasible_serial_cycles':graph['serial_preload_linear_cycles'],
                       'bound_exceeds_graph_feasible':total>graph['serial_preload_linear_cycles']})
report={'parent_endpoint_sha256':parent['endpoint_sha256'],'dense_weight_file_sha256':digest(dense_path),
        'scope':'Original frozen initializer weights; serial weight/input phases, same 128x128 array and ports; no cross-tile multicast.',
        'minimum_live_input_words_per_token':live_inputs,'stored_weight_values':weight_values,
        'dead_candidate_loads_per_token':dead_candidates,'paired_groups_over_row_tiles':paired_groups,
        'rows':rows,'checks':checks,'source_sha256':snapshot([Path(__file__)])}
out.write_text(json.dumps(report,indent=2)+'\n')
print('LIVE INPUTS',live_inputs,'WEIGHT VALUES',weight_values,'DEAD CANDIDATES',dead_candidates,'PAIRS',paired_groups)
for check in checks:
    if check['bound_exceeds_graph_feasible']:print('BOUND EXCLUDES SPEED WIN',check,flush=True)
