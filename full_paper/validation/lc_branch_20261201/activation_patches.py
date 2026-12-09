"""Record real dense-OPT operands for imported-LC array execution checks."""
import hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import torch
from transformers import OPTForCausalLM
from validation.lc_20261201.run import sha,save
OUT=ROOT/'validation/results/lc_branch_20261201'


@torch.no_grad()
def main():
    requests={};identities={}
    for seed in (0,1):
        path=OUT/f'endpoints/opt125m_branch_r0.75_s{seed}_grid41.pt'
        meta=json.loads((OUT/'small'/(path.stem+'.json')).read_text())
        assert sha(path)==meta['endpoint_sha256'];identities[path.name]=sha(path)
        endpoints=torch.load(path,map_location='cpu',weights_only=True)
        for layer in (0,5,11):
            key,e=next((k,e) for k,e in endpoints.items() if k.startswith(str(layer)+'.') and len(e['pairs'])>=12 and len(e['singles'])>=24)
            requests[f'{seed}.{key}']=torch.cat((e['pairs'][:12].flatten(),e['singles'][:24]))
    model=OPTForCausalLM.from_pretrained(ROOT/'.cache/proposalc/opt-125m',torch_dtype=torch.float16,
        local_files_only=True,attn_implementation='eager').eval().cuda()
    torch.backends.cuda.matmul.allow_tf32=False
    tokens=torch.load(ROOT/'.cache/proposalc/tokens/c4_seed38_n64_t2048.pt',weights_only=True)
    values={};handles=[]
    for key,indices in requests.items():
        _,layer,name=key.split('.',2)
        def hook(module,args,out,key=key,indices=indices):
            values[key]=args[0].reshape(-1,args[0].shape[-1])[:128,indices.to('cuda')].detach().cpu()
        handles.append(model.model.decoder.layers[int(layer)].get_submodule(name).register_forward_hook(hook))
    try:model.model(tokens[:1].cuda(),use_cache=False)
    finally:
        for h in handles:h.remove()
    assert len(values)==6 and all(v.shape==(128,48) and torch.isfinite(v).all() for v in values.values())
    path=OUT/'activation_patches.pt';torch.save(values,path)
    save(OUT/'activation_patches.json',dict(status='completed',source_endpoint_sha256=identities,
         token_file_sha256=sha(ROOT/'.cache/proposalc/tokens/c4_seed38_n64_t2048.pt'),
         source_sha256=sha(Path(__file__)),payload_sha256=sha(path),
         scope='First 128 positions of first held-out C4 document, dense OPT-125M inputs; six actual layer/pair patches.'))


if __name__=='__main__':main()
