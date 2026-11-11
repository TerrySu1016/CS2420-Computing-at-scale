"""Audit actual OPT-350M grouping before applying the fixed cycle contract."""
import json,math,sys,traceback
from collections import Counter
from datetime import datetime,timezone
from functools import lru_cache
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch
from transformers import OPTForCausalLM
from ccpack.moderate import partial_pairs
from hardware.weight_stationary_schedule import schedule_cost,preload_cycles
from validation.prepare_phase3 import digest
from validation.run_opt import CACHE,digest_tensor
from validation.provenance import snapshot


@lru_cache(maxsize=None)
def tile(arities,rows,n,tokens,bw,mapped):
    a=schedule_cost(arities,rows,tokens,bw)
    p=preload_cycles(rows,arities,n,128,mapped=mapped)
    return a['compute_cycles']+p['preload_cycles'],a['activation_words'],p['weight_words']+p['metadata_words']


def cost(specs,tokens,bw):
    cycles=loads=weights=tiles=0
    for key,m,n,groups in specs:
        row_sizes=Counter(min(128,m-r) for r in range(0,m,128))
        for start in range(0,len(groups),128):
            chunk=groups[start:start+128];arities=tuple(map(len,chunk))
            mapped=chunk!=[[j] for j in range(start,start+len(chunk))]
            for rows,count in row_sizes.items():
                c,a,p=tile(arities,rows,n,tokens,bw,mapped)
                cycles+=count*c;loads+=count*a;weights+=count*p;tiles+=count
    return {'cycles':cycles,'activation_words':loads,'weight_metadata_words':weights,'tiles':tiles}


def unchanged():
    return [('lm_head',50272,512,[[j] for j in range(512)]),
            ('project_in',1024,512,[[j] for j in range(512)]),
            ('project_out',512,1024,[[j] for j in range(1024)])]


@torch.no_grad()
def main():
    destination=ROOT/'validation/results/second_model_schedule_v2.json'
    if destination.exists():raise RuntimeError('Preserve second-model schedule attempt')
    torch.set_num_threads(2)
    source=['validation/run_second_model_schedule_v2.py','validation/SECOND_MODEL_SCHEDULE_PROTOCOL.md',
            'hardware/weight_stationary_schedule.py','ccpack/moderate.py','validation/SECOND_MODEL_SCHEDULE_EXTENSION.md']
    report={'started_utc':datetime.now(timezone.utc).isoformat(),'source_sha256':snapshot([ROOT/p for p in source]),
            'development_only':True,'records':[],'mask_checks':[],'quality_ledger_sha256':{}}
    try:
        rows=[]
        for stem in ['opt350_phase4','opt350_refined','followup350_mild','followup350_bracket']:
            p=ROOT/f'validation/results/{stem}.jsonl';report['quality_ledger_sha256'][str(p.relative_to(ROOT))]=digest(p)
            rows.extend(r for r in map(json.loads,p.read_text().splitlines()) if r['status']=='completed')
        dense=next(r for r in rows if r['config']['recipe']=='dense')
        report['dense_quality']={k:dense[k]['ppl'] for k in ['validation','c4_heldout']}
        selected={}
        for r in rows:
            c=r['config'];key=(c['recipe'],c['rho'],c['seed'])
            if c['recipe'] in ['cc_sensitive','graph_sensitive'] and c['seed'] in [0,1,2]:
                if c['recipe']=='cc_sensitive' and c['rho'] not in [.85,.875,.9]:continue
                if c['recipe']=='graph_sensitive' and c['rho'] not in [.85,.875,.9,.91,.925,.93,.935,.94,.95]:continue
                if key in selected:
                    assert all(selected[key][k]['ppl']==r[k]['ppl'] for k in ['validation','c4_heldout'])
                else:selected[key]=r
        assert len(selected)==36,len(selected)
        specs={};names=['self_attn.k_proj','self_attn.v_proj','self_attn.q_proj','self_attn.out_proj','fc1','fc2']
        model=OPTForCausalLM.from_pretrained(CACHE/'opt-350m',local_files_only=True,torch_dtype=torch.float16).eval()
        dense_specs=[(f'{i}.{n}',b.get_submodule(n).out_features,b.get_submodule(n).in_features,
                      [[j] for j in range(b.get_submodule(n).in_features)])
                     for i,b in enumerate(model.model.decoder.layers) for n in names]+unchanged()
        specs[('dense',1.,0)]=dense_specs
        for seed in [0,1,2]:
            meta_path=CACHE/f'phase4_opt350/seed{seed}/manifest.json';meta=json.loads(meta_path.read_text())
            report.setdefault('calibration_manifest_sha256',{})[str(seed)]=digest(meta_path)
            for rho in [.85,.875,.9]:specs[('cc_sensitive',rho,seed)]=[]
            for i,b in enumerate(model.model.decoder.layers):
                info=meta['layers'][i];p=ROOT/info['moment_path'];assert digest(p)==info['moment_sha256']
                moments=torch.load(p,weights_only=True)['h']
                for rho in [.85,.875,.9]:
                    key=('cc_sensitive',rho,seed);parent=selected[key]
                    expected={r['key']:r['mask_sha256'] for r in parent['layers']}
                    for name in names:
                        module=b.get_submodule(name);m,n=module.weight.shape;op=f'{i}.{name}';count=parent['allocation'][op]
                        if count<n:
                            score=module.weight.float().abs()*moments[name].diag().clamp_min(0).sqrt()
                            groups,keep=partial_pairs(score,info['pairs'][name],count)
                            actual=digest_tensor(keep)
                            assert actual==expected[op],(key,op,'CPU support differs')
                            report['mask_checks'].append({'config':key,'key':op,'mask_sha256':actual})
                        else:groups=[[j] for j in range(n)]
                        specs[key].append((op,m,n,groups))
                print('GROUP AUDIT',seed,i,flush=True)
            for rho in [.85,.875,.9]:specs[('cc_sensitive',rho,seed)]+=unchanged()
        del model
        for key,r in selected.items():
            if key[0]!='graph_sensitive':continue
            specs[key]=[(name,m,n,[[j] for j in range(n)]) for name,(m,n) in r['hardware']['block_shapes'].items()]+unchanged()
        for key,operators in specs.items():
            quality=report['dense_quality'] if key[0]=='dense' else {k:selected[key][k]['ppl'] for k in report['dense_quality']}
            for tokens in [1,128,2048]:
                for bw in [64,128,256]:
                    result=cost(operators,tokens,bw)
                    expected=20068 if key[0]=='dense' else selected[key]['hardware']['tiles']+1636
                    assert result['tiles']==expected,(key,result['tiles'],expected)
                    report['records'].append({'recipe':key[0],'rho':key[1],'seed':key[2],
                        'tokens':tokens,'input_words_per_cycle':bw,'quality':quality,**result})
            print('MODEL SCHEDULE',key,flush=True)
        report['status']='completed'
    except Exception as exc:
        report.update(status='failed',error=repr(exc),traceback=traceback.format_exc());traceback.print_exc()
    finally:
        report['finished_utc']=datetime.now(timezone.utc).isoformat()
        destination.write_text(json.dumps(report,indent=2)+'\n')
    if report['status']!='completed':raise RuntimeError('Second-model schedule failure retained')
    print('SECOND MODEL SCHEDULE COMPLETE',len(report['records']),len(report['mask_checks']),flush=True)


if __name__=='__main__':main()
