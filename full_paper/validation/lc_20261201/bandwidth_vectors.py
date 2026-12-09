"""Matched activation word-rate caps, with exact per-cycle demand checks."""
import hashlib,json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import numpy as np
import torch
from validation.lc_20261201.array_vectors import bits,sha
from validation.lc_20261201.run_hardware import mul16
from hardware.collision_vectors import add16
from hardware.fma_vectors import fma_bits
OUT=ROOT/'validation/results/lc_20261201/bandwidth'

def main():
    OUT.mkdir(exist_ok=True);original=torch.load(ROOT/'.cache/proposalc/opt-125m/pytorch_model.bin',weights_only=True,map_location='cpu')
    original=original.get('state_dict',original);lines={0:[],1:[],2:[]};cases=[];identities={}
    for seed in (0,1):
        epdir=ROOT/'validation/results/lc_20261201/endpoints'
        file=epdir/f'opt125m_lc_r0.75_s{seed}_g41.pt';fixed=epdir/f'opt125m_lc_r0.75_s{seed}_g1.pt'
        identities[str(file.relative_to(ROOT))]=sha(file);identities[str(fixed.relative_to(ROOT))]=sha(fixed)
        endpoints=torch.load(file,weights_only=True,map_location='cpu');fixedpoints=torch.load(fixed,weights_only=True,map_location='cpu')
        for layer in (0,5,11):
            key,e=next((k,e) for k,e in endpoints.items() if k.startswith(str(layer)+'.') and len(e['pairs'])>=12 and len(e['singles'])>=24)
            indices=torch.cat((e['pairs'][:12].flatten(),e['singles'][:24]))
            dense=original['model.decoder.layers.'+key+'.weight'][:4,indices].half().numpy().view(np.uint16)
            for tokens in (1,8,32,128):
                inputs=np.random.default_rng(24201201+seed*100+layer+tokens).normal(size=(tokens,48)).astype(np.float16).view(np.uint16)
                for budget in (6,12,24):
                    case=dict(seed=seed,key=key,tokens=tokens,activation_words_per_cycle=budget)
                    for lc in (0,1,2):
                        current=fixedpoints[key] if lc==2 else e
                        w=torch.cat((current['coefficients'][:4,:12],current['singleton_weights'][:4,:24]),1).numpy().view(np.uint16) if lc else dense
                        code=torch.cat((current['codes'][:4,:12],torch.zeros((4,24),dtype=torch.uint8)),1).numpy() if lc else np.zeros((4,48),dtype=int)
                        slopes=np.concatenate((current['slopes'][:12].numpy().view(np.uint16),np.zeros(24,dtype=np.uint16)))
                        candidate=[]
                        for x in inputs:
                            raw=[(int(x[2*j]),int(x[2*j+1])) for j in range(12)]+[(int(x[j]),0) for j in range(24,48)] if lc else [(int(v),0) for v in x]
                            directions=[]
                            for j,(a,b) in enumerate(raw):
                                if lc:
                                    scaled=b if lc==2 else mul16(b,int(slopes[j]));directions.append([a,b,add16(a,scaled),add16(a,scaled,True)])
                                else:directions.append([a])
                            candidate.append((raw,directions))
                        state=np.zeros((tokens,4),dtype=np.uint32);front=4 if lc==1 else 3 if lc==2 else 0
                        run_cycles=0;peak_words=0;total_words=0;intervals=[];tiles=w.shape[1]//12
                        for start in range(0,w.shape[1],12):
                            width=2 if lc and start==0 else 1
                            interval=math.ceil(12*width/budget);intervals.append(interval)
                            part=w[:,start:start+12];sel=code[:,start:start+12];incoming=state.copy()
                            for n in range(tokens):
                                for r in range(4):
                                    for c in range(12):state[n,r]=fma_bits(candidate[n][1][start+c][sel[r,c]],int(part[r,c]),int(state[n,r]))
                            def emit(*v):lines[lc].append(' '.join(format(int(x),'x') for x in v))
                            emit(1,0,0,0,0,0,0,0,0,0)
                            for r in reversed(range(4)):emit(0,1,bits(part[r],16),bits(sel[r],2),0,0,0,0,0,0)
                            cycles=(tokens-1)*interval+15+front;run_cycles+=cycles
                            for cycle in range(cycles):
                                def token(age):return age//interval if age>=0 and age%interval==0 and age//interval<tokens else None
                                raw=[];valid=[];cs=[];left=[];rv=[];right=[]
                                for c in range(12):
                                    n=token(cycle-c);valid.append(n is not None);raw.extend(candidate[n][0][start+c] if n is not None else [0,0])
                                    cs.append(int(slopes[start+c]) if lc else 0)
                                demand=sum(valid)*width;assert demand<=budget
                                peak_words=max(peak_words,demand);total_words+=demand
                                for r in range(4):
                                    n=token(cycle-r);left.append(int(incoming[n,r]) if n is not None else 0)
                                    n=token(cycle-r-11-front);rv.append(n is not None);right.append(int(state[n,r]) if n is not None else 0)
                                emit(0,0,0,0,bits(valid,1),bits(raw,16),bits(cs,16),bits(left,32),bits(rv,1),bits(right,32))
                        assert total_words==tokens*48
                        case['lc_fixed' if lc==2 else 'lc' if lc else 'dense']=dict(array_run_cycles=run_cycles,
                            tile_issue_intervals=intervals,peak_activation_words_per_cycle=peak_words,total_activation_words=total_words,
                            trace_cycles=run_cycles+tiles*5,checked_fp32_outputs=tiles*tokens*4,final_output_sha256=hashlib.sha256(state.tobytes()).hexdigest())
                    cases.append(case)
    for lc in (0,1,2):(OUT/f'lc{lc}.txt').write_text('\n'.join(lines[lc])+'\n')
    result=dict(status='vectors_prepared',source_endpoints=identities,generator_sha256=sha(Path(__file__)),cases=cases,
        vector_sha256={str(lc):sha(OUT/f'lc{lc}.txt') for lc in (0,1,2)},trace_cycles={str(lc):len(lines[lc]) for lc in (0,1,2)},
        scope='Ideal conflict-free feeder under an identical original-activation word budget. Explicit demands checked every cycle; no DRAM service or bank-conflict model.')
    (OUT/'manifest.json').write_text(json.dumps(result,indent=2)+'\n');print(len(cases),'bandwidth-matched cases')

if __name__=='__main__':main()
