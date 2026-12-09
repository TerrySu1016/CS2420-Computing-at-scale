"""Equal-work FFN-only redistribution with the frozen OBS-parallel solver.

Reuse the original evaluation entry point by explicit build injection, matching
the existing conditional-packing harness without editing any frozen sources.
"""
import sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch
from ccpack.conditional_packing import conditional_packing
from ccpack.moderate import work_record
from validation.run_phase3 import load_cache
from validation.run_opt import CACHE,digest_tensor
import validation.run_cheap_selection as runner


@torch.no_grad()
def build(model,config,launch):
    meta,moments=load_cache(config['seed']);counts=launch['allocations'][config['method']]
    assert config['method'] in ('ffn_balanced', 'ffn_input_heavy')
    assert all(count == (3072 if key.endswith('fc2') else 768)
               for key,count in counts.items() if 'self_attn' in key)
    details=[];saved={}
    for key,count in counts.items():
        i,name=key.split('.',1);layer=model.model.decoder.layers[int(i)].get_submodule(name)
        if count==layer.in_features:continue
        w=layer.weight.detach().clone();h=moments[key].cuda()
        torch.cuda.synchronize();start=time.perf_counter()
        updated,keep,groups,initial,audit=conditional_packing(w,h,meta['pairs'][key],count,'obs_parallel')
        torch.cuda.synchronize();seconds=time.perf_counter()-start
        assert torch.all(keep.sum(1)==count) and torch.all(updated[~keep]==0)
        delta=updated.float()-w.float();error=float(((delta@h)*delta).sum());energy=float(((w.float()@h)*w.float()).sum())
        layer.weight.copy_(updated)
        saved[key]={'weights':updated.cpu(),'keep':keep.cpu(),'groups':groups,'rotated':None}
        details.append({'key':key,'seconds':seconds,'nmse':error/energy,'error':error,'energy':energy,'audit':audit,
            'initial_mask_sha256':digest_tensor(initial),'mask_sha256':digest_tensor(keep),
            'groups_sha256':digest_tensor(torch.tensor([j for g in groups for j in g])),
            'weight_sha256':digest_tensor(updated),'retained_per_row':count})
        print('EXTENSION LAYER',config['method'],key,seconds,error/energy,flush=True)
    endpoint=CACHE/'cheap_selection'/f"{config['method']}_rho{config['rho']}_seed{config['seed']}.pt"
    if endpoint.exists():raise RuntimeError('Preserve extension endpoint')
    torch.save(saved,endpoint);hw=work_record(counts,'cc')
    assert hw['tiles'] == 3888 and hw['head_tiles'] == 2358
    hw.update(producer_compaction=False,physical_cost_measured=False,extra_additions_per_token=0,extra_basis_bits=0)
    return details,hw,endpoint,meta['calibration_sha256']


if __name__=='__main__':
    runner.build=build
    runner.main()
