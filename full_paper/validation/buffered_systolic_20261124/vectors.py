"""Freeze actual compensated weights and independent integer-FMA expectations."""
import argparse,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
import numpy as np
import torch
from hardware.fma_vectors import fma_bits
from hardware.lm_cc_systolic import pack_three_of_four

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def packed(values,bits):return sum(int(v)<<(bits*i) for i,v in enumerate(values))
def write(p,x):p.write_text(json.dumps(x,indent=2,allow_nan=False)+'\n',encoding='utf-8')

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True)
    p.add_argument('--smoke',action='store_true');args=p.parse_args()
    out=args.out;out.mkdir(parents=True,exist_ok=False);torch.set_num_threads(4)
    cache=Path('C:/Users/86138/AppData/Local/cc-research-cache/lm-systolic-20261122')
    parent=ROOT/'validation/results/gcp_replication_20261121k';manifest=json.loads((parent/'summary.json').read_text())
    traces={0:[],1:[]};records=[];audit=[]
    for seed in ((23,) if args.smoke else (23,37)):
        path=parent/f'seed-{seed}.json';assert sha(path)==manifest['evidence_sha256'][path.relative_to(ROOT).as_posix()]
        record=json.loads(path.read_text())
        for layer in ((0,) if args.smoke else (0,11,23)):
            d=record['methods']['nm_ria_lsa_ls']['layers'][layer]
            ep=cache/f'seed-{seed}'/f'layer-{layer}.pt';assert sha(ep)==d['endpoint_sha256']
            saved=torch.load(ep,map_location='cpu',weights_only=True)
            full=saved['weight'].numpy();keep=saved['keep'].numpy()
            assert hashlib.sha256(full.tobytes()).hexdigest()==d['weight_sha256']
            assert hashlib.sha256(keep.tobytes()).hexdigest()==d['mask_sha256']
            ccw,flags,_=pack_three_of_four(full,keep,d['candidate_blocks'])
            groups=np.asarray(d['candidate_blocks'][:12],dtype=int)
            dense=full[:4,groups.ravel()].view(np.uint16)
            ccw=ccw[:4,:36].view(np.uint16);flags=flags[:4,:36]
            audit.append(dict(seed=seed,layer=layer,endpoint_sha256=sha(ep),weight_sha256=d['weight_sha256'],mask_sha256=d['mask_sha256'],groups=groups.tolist(),rows=list(range(4))))
            rng=np.random.default_rng(20261124+100*seed+layer)
            x=(rng.standard_normal((32,full.shape[1]))/4).astype(np.float16).view(np.uint16)
            initial=(rng.standard_normal((32,4))/100).astype(np.float32).view(np.uint32)
            for n in ((1,8) if args.smoke else (1,8,32)):
                for ii in (1,2):
                    for stall in (0,1):
                        cid=len(records);final={}
                        for cc in (0,1):
                            lines=traces[cc];tiles=3 if cc else 4;used=16 if cc else 12
                            lines.append(f'{cid} {n} {ii} {stall} {tiles}')
                            lines.extend(f'{packed(v,32):x}' for v in initial[:n])
                            sums=initial[:n].copy()
                            for tile in range(tiles):
                                inds=groups.ravel()[tile*used:(tile+1)*used]
                                w=(ccw if cc else dense)[:,tile*12:(tile+1)*12]
                                sel=flags[:,tile*12:(tile+1)*12] if cc else np.zeros((4,12),dtype=int)
                                lines.extend(f'{v:x}' for v in inds)
                                lines.extend(f'{packed(w[r],16):x} {packed(sel[r],1):x}' for r in range(4))
                                lines.extend(f'{v:x}' for v in x[:n,inds].ravel())
                                for t in range(n):
                                    for r in range(4):
                                        for c in range(12):
                                            b=(c//3)*4+c%3+sel[r,c] if cc else c
                                            sums[t,r]=fma_bits(int(x[t,inds[b]]),int(w[r,c]),int(sums[t,r]))
                                lines.extend(f'{packed(v,32):x}' for v in sums)
                            final[cc]=sums.copy()
                        assert np.array_equal(final[0],final[1]),'Layouts changed the finite reduction result'
                        records.append(dict(id=cid,seed=seed,layer=layer,tokens=n,issue_interval=ii,source_stalls=bool(stall),final_output_sha256=hashlib.sha256(final[0].tobytes()).hexdigest()))
            del saved,full,keep,ccw,flags
    for cc,lines in traces.items():(out/f'cc{cc}.txt').write_text('\n'.join(lines)+'\n',encoding='ascii')
    write(out/'cases.json',records);write(out/'weight_audit.json',audit)
    write(out/'vectors.json',dict(cases=len(records),files={f'cc{cc}.txt':sha(out/f'cc{cc}.txt') for cc in (0,1)},new_training_updates=0))
    print('VECTORS',len(records),'paired workloads',flush=True)

if __name__=='__main__':main()
