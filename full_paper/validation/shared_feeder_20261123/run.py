"""Execute shared-input RTL and retain all conditional cycle records."""
import argparse
from dataclasses import asdict
from datetime import datetime,timezone
import hashlib,json,subprocess,sys,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
import numpy as np
import torch
from hardware.cc_systolic_replay import ArrayConfig
from hardware.lm_cc_systolic import pack_three_of_four
from hardware.scale_cc_systolic import endpoint_cost,architecture
from hardware.shared_candidate_cost import shared_trace,shared_packed_cost,feeder_register_bits
from validation.systolic_replay_20261122.run import wslpath


def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(2**20),b''):h.update(b)
    return h.hexdigest()


def write(p,v):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(v,indent=2,allow_nan=False)+'\n',encoding='utf-8')


def run(command,log,timeout=600):
    with log.open('w',encoding='utf-8') as f:
        p=subprocess.run(command,stdout=f,stderr=subprocess.STDOUT,timeout=timeout)
    if p.returncode:raise RuntimeError(f'Command failed: {log}')


def rtl(out,cache,traces,details,vendor):
    ip=[vendor/n for n in ['HardFloat_primitives.v','HardFloat_rawFN.v','isSigNaNRecFN.v',
        'fNToRecFN.v','recFNToFN.v','recFNToRecFN.v','mulAddRecFN.v','RISCV/HardFloat_specialize.v']]
    sources=ip+[ROOT/'hardware/shared_candidate_feeder.sv',ROOT/'hardware/fp16_ws_tile.sv',
                ROOT/'hardware/tb_shared_candidate_feeder.sv']
    records=[]
    for q in (4,8):
        vectors=out/f'q{q}-vectors.txt';vectors.write_text('\n'.join(traces[q])+'\n',encoding='ascii')
        binary=cache/f'q{q}.vvp'
        run(['wsl','-d','Ubuntu','--','iverilog','-g2012','-s','tb',f'-Ptb.Q={q}',
            '-I',wslpath(vendor),'-I',wslpath(vendor/'RISCV'),'-o',wslpath(binary),
            *map(wslpath,sources)],out/f'q{q}-compile.log')
        run(['wsl','-d','Ubuntu','--','vvp',wslpath(binary),'+vectors='+wslpath(vectors)],out/f'q{q}-simulation.log')
        count={k:sum(d[k] for d in details[q]) for k in
            ['checked_fp32_outputs','checked_forwarded_fp16_words','checked_candidate_words','external_words']}
        expected=(f"PASS q={q} cycles={len(traces[q])} outputs={count['checked_fp32_outputs']} "
                  f"forwarded={count['checked_forwarded_fp16_words']} candidates={count['checked_candidate_words']} external={count['external_words']}")
        if expected not in (out/f'q{q}-simulation.log').read_text():raise RuntimeError('Missing RTL pass marker')
        records.append(dict(q=q,status='passed',vector_sha256=sha(vectors),cases=details[q],**count))
        print('RTL PASSED',q,count,flush=True)
    write(out/'rtl.json',records)


def collect(out):
    parent=ROOT/'validation/results/gcp_scale_20261121/summary.json';manifest=json.loads(parent.read_text())
    results=[]
    for name,h in manifest['evidence_sha256'].items():
        if sha(ROOT/name)!=h:raise RuntimeError('Changed quality source')
        record=json.loads((ROOT/name).read_text());a=architecture(record)
        for size in (64,128,256):
            for bw in (size//2,size,3*size//2,2*size):
                cfg=ArrayConfig(rows=size,columns=size,input_words=bw,partial_words=size,value_bits=16)
                for tokens in (1,128,2048):
                    dense=endpoint_cost(record,'dense',tokens,cfg)
                    for method in ('dense','nm_ria_lsa_ls','nm_wanda_lsa_ls'):
                        old=dense if method=='dense' else endpoint_cost(record,method,tokens,cfg)
                        for layout in (('dense',) if method=='dense' else ('independent','shared')):
                            cost={k:v for k,v in old.items() if isinstance(v,int)}
                            if layout=='shared':
                                new=shared_packed_cost(a['hidden'],a['intermediate'],4,tokens,cfg)
                                for key,value in new.items():cost[key]+=a['layers']*value-old['components']['ffn_output'][key]
                            quality=record['dense'] if method=='dense' else record['methods'][method]['compressed']
                            results.append(dict(model=record['model']['model_id'],parent_sha256=h,method=method,
                                layout=layout,config=asdict(cfg),tokens=tokens,**cost,
                                cycle_change_percent=100*(cost['cold_cycles']/dense['cold_cycles']-1),
                                max_clock_period_increase_percent=100*(dense['cold_cycles']/cost['cold_cycles']-1),
                                frontend_register_bits_before_logic_sharing=feeder_register_bits(size,4) if layout=='shared' else 0,
                                measured_gpu_ppl={d:dict(ppl=v['ppl'],relative_change_percent=100*(v['ppl']/record['dense'][d]['ppl']-1)) for d,v in quality.items()}))
        print('COST',record['model']['model_id'],flush=True)
    assert len(results)==1080
    write(out/'cycles.json',results)
    return results


def synthesis(out,lib):
    results=[]
    for q in (4,8):
        folder=out/f'synth-q{q}';folder.mkdir()
        script=folder/'synth.ys'
        script.write_text(f'''read_verilog -sv {wslpath(ROOT/'hardware/shared_candidate_feeder.sv')}
chparam -set Q {q} -set COLS 128 shared_candidate_feeder
hierarchy -check -top shared_candidate_feeder
synth -top shared_candidate_feeder -flatten
dfflibmap -liberty {wslpath(lib)}
abc -liberty {wslpath(lib)}
read_liberty -lib {wslpath(lib)}
clean
check -assert
tee -o {wslpath(folder/'stat.json')} stat -json -liberty {wslpath(lib)}
write_verilog -noattr -noexpr {wslpath(folder/'mapped.v')}
''',encoding='ascii')
        run(['wsl','-d','Ubuntu','--','yosys','-s',wslpath(script)],folder/'synth.log')
        stat=json.loads((folder/'stat.json').read_text())['modules']['\\shared_candidate_feeder']
        results.append(dict(q=q,columns=128,status='synthesized',cell_area_um2=stat['area'],
            cell_count=stat['num_cells'],cell_types=stat['num_cells_by_type'],mapped_sha256=sha(folder/'mapped.v'),
            dff_bits=sum(n for k,n in stat['num_cells_by_type'].items() if k.startswith('DFF')),
            declared_register_bits_before_logic_sharing=feeder_register_bits(128,q),
            full_array_area_measured=False,physical_clock_measured=False))
        print('SYNTHESIZED',q,stat['area'],flush=True)
    write(out/'synthesis.json',results)
    return results


def main():
    p=argparse.ArgumentParser();p.add_argument('--cache',type=Path,required=True)
    p.add_argument('--out',type=Path,default=ROOT/'validation/results/shared_feeder_20261123')
    p.add_argument('--endpoints',type=Path,default=Path('C:/Users/86138/AppData/Local/cc-research-cache/lm-systolic-20261122'))
    args=p.parse_args();out=args.out;out.mkdir(parents=True,exist_ok=False);args.cache.mkdir(parents=True,exist_ok=True)
    torch.set_num_threads(4)
    vendor=ROOT/'.cache/proposalc/hardware/hardfloat/HardFloat-1/source'
    lib=ROOT/'.cache/proposalc/hardware/nangate45/lib/NangateOpenCellLibrary_typical.lib'
    files=[Path(__file__),Path(__file__).with_name('PROTOCOL.md'),ROOT/'hardware/shared_candidate_cost.py',
        ROOT/'hardware/shared_candidate_feeder.sv',ROOT/'hardware/tb_shared_candidate_feeder.sv',
        ROOT/'hardware/fp16_ws_tile.sv',ROOT/'hardware/fma_vectors.py',ROOT/'hardware/cc_systolic_replay.py',
        ROOT/'hardware/lm_cc_systolic.py',ROOT/'hardware/scale_cc_systolic.py',ROOT/'hardware/weight_stationary_schedule.py']
    launch=dict(started_utc=datetime.now(timezone.utc).isoformat(),source_sha256={f.relative_to(ROOT).as_posix():sha(f) for f in files},
        liberty_sha256=sha(lib),hardfloat_sha256={f.relative_to(vendor).as_posix():sha(f) for f in sorted(vendor.rglob('*.v'))},
        new_quality_evaluations=0,new_training_updates=0)
    write(out/'launch.json',launch)
    for f in files:
        dest=out/'source'/f.relative_to(ROOT);dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(f.read_bytes())
    status=dict(status='running');write(out/'status.json',status)
    try:
        parent=ROOT/'validation/results/gcp_replication_20261121k';meta=json.loads((parent/'summary.json').read_text())
        traces={4:[],8:[]};details={4:[],8:[]};audit=[]
        for seed in (23,37):
            path=parent/f'seed-{seed}.json';key=path.relative_to(ROOT).as_posix()
            assert sha(path)==meta['evidence_sha256'][key]
            record=json.loads(path.read_text())
            for d in record['methods']['nm_ria_lsa_ls']['layers']:
                endpoint=args.endpoints/f'seed-{seed}'/f"layer-{d['index']}.pt"
                assert sha(endpoint)==d['endpoint_sha256']
                saved=torch.load(endpoint,map_location='cpu',weights_only=True)
                w=saved['weight'].numpy();keep=saved['keep'].numpy()
                assert hashlib.sha256(w.tobytes()).hexdigest()==d['weight_sha256']
                assert hashlib.sha256(keep.tobytes()).hexdigest()==d['mask_sha256']
                packed,selected,_=pack_three_of_four(w,keep,d['candidate_blocks'])
                wp=np.zeros((8,8),dtype=np.float16);sp=np.zeros((8,8),dtype=np.int64)
                wp[:,:6]=packed[:8,:6];sp[:,:6]=selected[:8,:6]
                rng=np.random.default_rng(20261123+100*seed+d['index'])
                inputs=(rng.standard_normal((8,w.shape[1]))/4).astype(np.float16)
                initial=(rng.standard_normal((8,8))/100).astype(np.float32).view(np.uint32)
                interval=1+d['index']%3
                lines,_,detail=shared_trace(wp,sp,d['candidate_blocks'][:2],inputs,initial,4,interval)
                detail.update(seed=seed,layer=d['index'],interval=interval,endpoint_sha256=sha(endpoint))
                traces[4].extend(lines);details[4].append(detail);audit.append(detail)
                del saved,w,keep,packed,selected
        for interval in (1,2,3):
            rng=np.random.default_rng(20262000+interval)
            full=(rng.standard_normal((8,8))/5).astype(np.float16)
            wp=np.zeros_like(full);sp=np.zeros((8,8),dtype=np.int64)
            for r in range(8):
                indices=[c for c in range(8) if c!=r]
                wp[r,:7]=full[r,indices];sp[r,:7]=np.arange(7)>=r
            x=(rng.standard_normal((8,8))/4).astype(np.float16)
            initial=(rng.standard_normal((8,8))/100).astype(np.float32).view(np.uint32)
            lines,_,detail=shared_trace(wp,sp,[list(range(8))],x,initial,8,interval)
            detail.update(synthetic=True,all_deletion_positions_covered=True,interval=interval)
            traces[8].extend(lines);details[8].append(detail)
        write(out/'weight_audit.json',audit)
        rtl(out,args.cache,traces,details,vendor)
        results=collect(out);synth=synthesis(out,lib)
        assert all(sha(ROOT/n)==h for n,h in launch['source_sha256'].items())
        status.update(status='completed',records=len(results),actual_weight_cases=len(audit),
                      rtl_fp32_outputs=sum(d['checked_fp32_outputs'] for rows in details.values() for d in rows),
                      completed_utc=datetime.now(timezone.utc).isoformat(),cycles_sha256=sha(out/'cycles.json'))
    except BaseException as error:
        status.update(status='failed',error=repr(error),traceback=traceback.format_exc());raise
    finally:write(out/'status.json',status)


if __name__=='__main__':main()
