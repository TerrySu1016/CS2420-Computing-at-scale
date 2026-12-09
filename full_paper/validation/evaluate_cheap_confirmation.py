"""Evaluate hashed score/search/finalist endpoints on untouched C4 documents."""
import gc,json,math,sys,traceback
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch
from transformers import OPTForCausalLM
from ccpack.cheap_selection import PairBasisLinear
from validation.run_opt import CACHE,digest_tensor,evaluate
from validation.prepare_phase3 import digest
launch_path=ROOT/'validation/cheap_finalist_launch.json';launch=json.loads(launch_path.read_text())
for name,sha in {**launch['source_sha256'],**launch['asset_sha256']}.items():assert digest(ROOT/name)==sha,name
builds=[json.loads(s) for s in (ROOT/launch['build_ledger']).read_text().splitlines()]
assert len([r for r in builds if r['status']=='completed'])==3
endpoints=launch['references']+[launch['selected_development']]+[r for r in builds if r['status']=='completed']
assert len(endpoints)==12
tokens=torch.load(ROOT/launch['confirmation']['token_path'],weights_only=True)
assert digest_tensor(tokens)==launch['confirmation']['token_sha256']
ledger=ROOT/launch['evaluation_ledger'];torch.set_num_threads(4);torch.backends.cuda.matmul.allow_tf32=False
torch.backends.cudnn.allow_tf32=False
for reference in endpoints:
    config=reference['config'];old=[json.loads(s) for s in ledger.read_text().splitlines()] if ledger.exists() else []
    if any(r['config']==config and r['status']=='completed' for r in old):continue
    rec={'config':config,'launch_sha256':digest(launch_path),'endpoint_sha256':reference['endpoint_sha256'],
        'confirmation_sha256':digest_tensor(tokens),'started_utc':datetime.now(timezone.utc).isoformat()}
    try:
        path=ROOT/reference['endpoint_path'];assert digest(path)==reference['endpoint_sha256']
        state=torch.load(path,weights_only=True)
        model=OPTForCausalLM.from_pretrained(CACHE/'opt-125m',local_files_only=True,torch_dtype=torch.float16,attn_implementation='eager').eval().cuda()
        model.config.use_cache=False
        with torch.no_grad():
            for key,item in state.items():
                i,name=key.split('.',1);block=model.model.decoder.layers[int(i)];layer=block.get_submodule(name)
                if item.get('rotated') is not None:
                    parent=block.get_submodule(name.rsplit('.',1)[0]) if '.' in name else block
                    setattr(parent,name.rsplit('.',1)[-1],PairBasisLinear(layer,item['weights'].cuda(),item['rotated'].cuda()))
                else:layer.weight.copy_(item['weights'].to(layer.weight.device))
        rec['confirmation']=evaluate(model,tokens.reshape(1,-1),2048)
        assert all(math.isfinite(v) for v in rec['confirmation']['window_nll'])
        rec['status']='completed';del model,state;gc.collect();torch.cuda.empty_cache()
        print('CONFIRMED',config,rec['confirmation']['ppl'],flush=True)
    except Exception as e:rec.update(status='failed',error=repr(e),traceback=traceback.format_exc());traceback.print_exc()
    finally:
        rec['finished_utc']=datetime.now(timezone.utc).isoformat()
        with ledger.open('a') as f:f.write(json.dumps(rec)+'\n')
    if rec['status']!='completed':raise RuntimeError('Failed fresh evaluation retained')
