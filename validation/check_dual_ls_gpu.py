"""Required real-covariance numerical/memory benchmark before larger-model use."""
import json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch
from transformers import OPTForCausalLM
from validation.run_opt import CACHE
from validation.prepare_phase3 import digest
from ccpack.torch_methods import row_ls
from ccpack.dual_ls import row_ls_dual
torch.set_num_threads(4);torch.backends.cuda.matmul.allow_tf32=False
model=OPTForCausalLM.from_pretrained(CACHE/'opt-125m',local_files_only=True,torch_dtype=torch.float16).eval()
moments=torch.load(CACHE/'phase3/moments_seed0.pt',weights_only=True)['h'];cases=[]
for layer in [0,6,11]:
    w=model.model.decoder.layers[layer].fc2.weight[:16].detach().to('cuda')
    h=moments[f'{layer}.fc2'].to('cuda');score=w.float().abs()*h.diag().sqrt()
    for rho in [.95,.875,.75,.5]:
        keep=torch.zeros_like(w,dtype=torch.bool);keep.scatter_(1,score.argsort(dim=1,descending=True)[:,:int(w.shape[1]*rho)],True)
        outputs={};record={'layer':layer,'rho':rho,'shape':list(w.shape)}
        for name,fn in [('primal',row_ls),('dual',row_ls_dual)]:
            torch.cuda.empty_cache();torch.cuda.reset_peak_memory_stats();torch.cuda.synchronize();start=time.perf_counter()
            out=fn(w,h,keep,return_diagnostics=True) if name=='dual' else fn(w,h,keep)
            if name=='dual':out,record['diagnostics']=out
            torch.cuda.synchronize();record[name+'_seconds']=time.perf_counter()-start
            record[name+'_peak_MiB']=torch.cuda.max_memory_allocated()/2**20;outputs[name]=out
        a,b=outputs['primal'].float(),outputs['dual'].float()
        record['relative_weight_l2']=float((a-b).norm()/a.norm());record['max_abs_error']=float((a-b).abs().max())
        assert record['relative_weight_l2']<1e-3
        assert record['diagnostics']['kept_kkt_relative_residual']<1e-4
        for name,v in outputs.items():
            d=v.float()-w.float();record[name+'_objective']=float(((d@h)*d).sum()+.01*h.diag().mean()*d.square().sum())
        assert abs(record['dual_objective']/record['primal_objective']-1)<1e-4
        cases.append(record);print(layer,rho,record['relative_weight_l2'],flush=True)
out={'passed':True,'cases':cases,'moment_sha256':digest(CACHE/'phase3/moments_seed0.pt'),
     'source_sha256':{str(p.relative_to(ROOT)):digest(p) for p in [Path(__file__),ROOT/'ccpack/dual_ls.py']}}
(ROOT/'validation/results/dual_ls_gpu.json').write_text(json.dumps(out,indent=2))
