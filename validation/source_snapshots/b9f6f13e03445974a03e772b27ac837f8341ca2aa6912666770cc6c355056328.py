"""Exact deployed-weight input-service counts for completed recovery endpoints."""
import json,math,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

def main():
    out=ROOT/'validation/results/recovered_input_bound.json'
    if out.exists():raise RuntimeError('Preserve recovered service audit')
    torch.set_num_threads(2)
    ledger=ROOT/'validation/results/teacher_recovery.jsonl'
    raw=list(map(json.loads,ledger.read_text().splitlines()))
    assert len([r for r in raw if r['status']=='completed'])==4
    assert not any(r['status']=='failed' for r in raw)
    cc=[r for r in raw if r['status']=='completed' and r['config']['mode']=='cc'];assert len(cc)==2
    launchpath=ROOT/'validation/diverse_recovery_launch.json';launch=json.loads(launchpath.read_text())
    parent=launch['cc_parent'];parentpath=ROOT/parent['endpoint_path'];assert digest(parentpath)==parent['endpoint_sha256']
    packed=torch.load(parentpath,map_location='cpu',weights_only=True)
    densepath=ROOT/'.cache/proposalc/opt-125m/pytorch_model.bin';dense=torch.load(densepath,map_location='cpu',weights_only=True)
    baselinepath=ROOT/'validation/results/aperiodic_schedule.json';baseline=json.loads(baselinepath.read_text())
    assert baseline['status']=='completed'
    report={'source_sha256':snapshot([Path(__file__),ROOT/'validation/RECOVERED_INPUT_BOUND_PROTOCOL.md']),
        'ledger_sha256':digest(ledger),'group_parent_sha256':digest(parentpath),'dense_weight_sha256':digest(densepath),
        'schedule_sha256':digest(baselinepath),'new_quality_evaluations':0,'endpoints':[],'checks':[]}
    names=['self_attn.k_proj','self_attn.v_proj','self_attn.q_proj','self_attn.out_proj','fc1','fc2']
    for rec in cc:
        for endpoint in rec['endpoints']:
            p=ROOT/endpoint['endpoint_path'];assert digest(p)==endpoint['endpoint_sha256']
            state=torch.load(p,map_location='cpu',weights_only=True)['decoder_state']
            assert endpoint['mask_preserved'] and endpoint['frozen_parameters_unchanged']
            rows=[];live=values=dead=pairs=0
            for key in [f'{i}.{n}' for i in range(12) for n in names]+['lm_head']:
                fullname=f'model.decoder.layers.{key}.weight'
                w=state[fullname] if key!='lm_head' else dense['lm_head.weight'].half()
                assert w.dtype==torch.float16 and torch.isfinite(w).all()
                if key in packed:
                    groups=packed[key]['groups'];assert w.shape==packed[key]['keep'].shape
                    assert torch.all(w[~packed[key]['keep']]==0)
                else:groups=[[j] for j in range(w.shape[1])]
                assert sorted(j for group in groups for j in group)==list(range(w.shape[1]))
                pair_index=torch.tensor([g for g in groups if len(g)==2],dtype=torch.long)
                count=omitted=pair_count=0
                for r0 in range(0,len(w),128):
                    active=(w[r0:r0+128]!=0).any(0);count+=int(active.sum())
                    if len(pair_index):
                        pair_count+=len(pair_index);omitted+=int((2-active[pair_index].sum(1)).sum())
                stored=len(w)*len(groups);live+=count;values+=stored;dead+=omitted;pairs+=pair_count
                rows.append({'key':key,'live_inputs':count,'stored_weights':stored,'dead_pair_candidates':omitted})
            report['endpoints'].append({'config':rec['config'],'updates':endpoint['updates'],'endpoint_sha256':digest(p),
                'quality':endpoint['after'],'live_input_words_per_token':live,'stored_weight_values':values,
                'dead_pair_candidates':dead,'row_tile_pairs':pairs,'rows':rows})
            for tokens in [1,16,128,2048]:
                for bw in [64,128,256]:
                    options=[r for r in baseline['records'] if r['mode'] in ['graph_fine','graph_kl'] and r['tokens']==tokens and r['input_words_per_cycle']==bw]
                    graph=min(options,key=lambda r:r['cycles']);bound=math.ceil(tokens*live/bw)+math.ceil(values/128)
                    report['checks'].append({'config':rec['config'],'updates':endpoint['updates'],'tokens':tokens,
                        'input_words_per_cycle':bw,'optimistic_serial_bound':bound,'graph_mode':graph['mode'],
                        'graph_feasible_cycles':graph['cycles'],'bound_exceeds_graph_feasible':bound>graph['cycles']})
            print('RECOVERED INPUT BOUND',rec['config'],endpoint['updates'],live,values,flush=True)
    report.update(status='completed',main_result_gate=False)
    out.write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':main()
