"""Real LC endpoint patches; independent integer scale/pre-add/FMA oracle."""
import hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import numpy as np
import torch
from hardware.fma_vectors import fma_bits
from hardware.collision_vectors import add16
from validation.lc_20261201.run_hardware import mul16
OUT=ROOT/'validation/results/lc_20261201/array'

def bits(values,width):return sum(int(v)<<(i*width) for i,v in enumerate(values))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    weights=torch.load(ROOT/'.cache/proposalc/opt-125m/pytorch_model.bin',map_location='cpu',weights_only=True)
    original=weights.get('state_dict',weights)
    lines={0:[],1:[],2:[]};cases=[];identities={}
    for seed in (0,1):
        file=ROOT/f'validation/results/lc_20261201/endpoints/opt125m_lc_r0.75_s{seed}_g41.pt'
        identities[str(file.relative_to(ROOT))]=sha(file)
        endpoints=torch.load(file,map_location='cpu',weights_only=True)
        fixedfile=file.with_name(file.name.replace('_g41.pt','_g1.pt'))
        identities[str(fixedfile.relative_to(ROOT))]=sha(fixedfile)
        fixedpoints=torch.load(fixedfile,map_location='cpu',weights_only=True)
        for layer in (0,5,11):
            choices=[(k,e) for k,e in endpoints.items() if k.startswith(str(layer)+'.') and len(e['pairs'])>=12 and len(e['singles'])>=24]
            key,e=choices[0];indices=torch.cat((e['pairs'][:12].flatten(),e['singles'][:24]))
            dense=original['model.decoder.layers.'+key+'.weight'][:4,indices].half().numpy().view(np.uint16)
            compact=torch.cat((e['coefficients'][:4,:12],e['singleton_weights'][:4,:24]),1).numpy().view(np.uint16)
            codes=torch.cat((e['codes'][:4,:12],torch.zeros((4,24),dtype=torch.uint8)),1).numpy()
            slope=np.concatenate((e['slopes'][:12].numpy().view(np.uint16),np.zeros(24,dtype=np.uint16)))
            for tokens in (1,8,32,128):
                rng=np.random.default_rng(24201201+seed*100+layer+tokens)
                inputs=rng.normal(size=(tokens,48)).astype(np.float16).view(np.uint16)
                for interval in (1,2):
                    case=dict(seed=seed,key=key,tokens=tokens,interval=interval)
                    for lc in (0,1,2):
                        current=fixedpoints[key] if lc==2 else e
                        w=(torch.cat((current['coefficients'][:4,:12],current['singleton_weights'][:4,:24]),1).numpy().view(np.uint16)) if lc else dense
                        code=(torch.cat((current['codes'][:4,:12],torch.zeros((4,24),dtype=torch.uint8)),1).numpy()) if lc else np.zeros((4,48),dtype=int)
                        slope=np.concatenate((current['slopes'][:12].numpy().view(np.uint16),np.zeros(24,dtype=np.uint16)))
                        candidate=[]
                        for x in inputs:
                            if lc:
                                raw=[(int(x[2*j]),int(x[2*j+1])) for j in range(12)]+[(int(x[j]),0) for j in range(24,48)]
                                dirs=[]
                                for j,(a,b) in enumerate(raw):
                                    scaled=b if lc==2 else mul16(b,int(slope[j]));dirs.append([a,b,add16(a,scaled),add16(a,scaled,True)])
                            else:raw=[(int(v),0) for v in x];dirs=[[int(v)] for v in x]
                            candidate.append((raw,dirs))
                        state=np.zeros((tokens,4),dtype=np.uint32)
                        front=4 if lc==1 else 3 if lc==2 else 0;tiles=w.shape[1]//12
                        for start in range(0,w.shape[1],12):
                            part=w[:,start:start+12];sel=code[:,start:start+12]
                            incoming=state.copy()
                            for n in range(tokens):
                                for r in range(4):
                                    for c in range(12):state[n,r]=fma_bits(candidate[n][1][start+c][sel[r,c]],int(part[r,c]),int(state[n,r]))
                            emit=lambda *v:lines[lc].append(' '.join(format(int(x),'x') for x in v))
                            emit(1,0,0,0,0,0,0,0,0,0)
                            for r in reversed(range(4)):emit(0,1,bits(part[r],16),bits(sel[r],2),0,0,0,0,0,0)
                            cycles=(tokens-1)*interval+4+12-1+front
                            for cycle in range(cycles):
                                def token(age):return age//interval if age>=0 and age%interval==0 and age//interval<tokens else None
                                raw=[];valid=[];cs=[];left=[];rv=[];right=[]
                                for c in range(12):
                                    n=token(cycle-c);valid.append(n is not None)
                                    raw.extend(candidate[n][0][start+c] if n is not None else [0,0]);cs.append(int(slope[start+c]) if lc else 0)
                                for r in range(4):
                                    n=token(cycle-r);left.append(int(incoming[n,r]) if n is not None else 0)
                                    n=token(cycle-r-12+1-front);rv.append(n is not None);right.append(int(state[n,r]) if n is not None else 0)
                                emit(0,0,0,0,bits(valid,1),bits(raw,16),bits(cs,16),bits(left,32),bits(rv,1),bits(right,32))
                        case['lc_fixed' if lc==2 else 'lc' if lc else 'dense']=dict(tiles=tiles,array_run_cycles=tiles*cycles,weight_config_cycles=tiles*4,
                            explicit_reset_cycles=tiles,original_input_words=tokens*48,checked_fp32_outputs=tiles*tokens*4,
                            final_output_sha256=hashlib.sha256(state.tobytes()).hexdigest())
                    cases.append(case)
    for lc in (0,1,2):(OUT/f'lc{lc}.txt').write_text('\n'.join(lines[lc])+'\n')
    record=dict(status='vectors_prepared',source_endpoints=identities,cases=cases,
                vector_sha256={f'lc{lc}.txt':sha(OUT/f'lc{lc}.txt') for lc in (0,1,2)},
                trace_cycles={str(lc):len(lines[lc]) for lc in (0,1,2)},
                scope='Actual endpoint weights/codes/slopes and synthetic finite inputs; array compute plus configuration traces, no external memory timing.')
    (OUT/'manifest.json').write_text(json.dumps(record,indent=2)+'\n');print(len(cases),'paired cases')

if __name__=='__main__':main()
