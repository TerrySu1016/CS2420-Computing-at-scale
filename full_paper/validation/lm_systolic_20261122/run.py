"""Join frozen LM PPL with verified packing and conditional array-cycle costs."""
import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import sys
import traceback

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
import numpy as np
import torch
from hardware.cc_systolic_replay import ArrayConfig, rtl_case
from hardware.lm_cc_systolic import model_cost, pack_three_of_four
from hardware.tiled_weight_stationary import execute_tile
from validation.systolic_replay_20261122.run import simulate_rtl

PARENT = ROOT/'validation/results/gcp_replication_20261121k'


def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for b in iter(lambda:stream.read(2**20),b''):
            h.update(b)
    return h.hexdigest()


def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n',encoding='utf-8')


def digest(value):
    return hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--cache',type=Path,required=True)
    parser.add_argument('--out',type=Path,default=ROOT/'validation/results/lm_systolic_20261122')
    args=parser.parse_args()
    if (args.out/'launch.json').exists():
        raise RuntimeError('Preserve previous attempts; use another --out')
    torch.set_num_threads(4)
    sources=['validation/lm_systolic_20261122/PROTOCOL.md',
             'validation/lm_systolic_20261122/run.py','hardware/lm_cc_systolic.py',
             'hardware/cc_systolic_replay.py','hardware/tiled_weight_stationary.py',
             'hardware/weight_stationary_schedule.py','hardware/fma_vectors.py',
             'validation/systolic_replay_20261122/run.py','tests/test_lm_cc_systolic.py']
    launch=dict(started_utc=datetime.now(timezone.utc).isoformat(),
                source_sha256={name:sha(ROOT/name) for name in sources},
                parent_summary_sha256=sha(PARENT/'summary.json'),
                python=platform.python_version(),torch=torch.__version__,numpy=np.__version__,
                gpu_jobs_started=0,gradient_updates=0)
    write(args.out/'launch.json',launch)
    for name in sources:
        p=args.out/'source'/name
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes((ROOT/name).read_bytes())
    status=dict(status='running',stage='parent verification')
    write(args.out/'status.json',status)
    try:
        summary=json.loads((PARENT/'summary.json').read_text())
        records={}
        for seed in (23,37):
            path=PARENT/f'seed-{seed}.json'
            expected=summary['evidence_sha256'][str(path.relative_to(ROOT)).replace('\\','/')]
            if sha(path)!=expected:
                raise RuntimeError('PPL evidence hash changed')
            record=json.loads(path.read_text())
            if record['status']!='completed' or record['gradient_updates']!=0:
                raise RuntimeError('Parent endpoint not completed one-shot compression')
            records[seed]=record
        cycles=[]
        for seed,record in records.items():
            for tokens in (1,128,2048):
                for ports in (64,128,256):
                    cfg=ArrayConfig(input_words=ports,value_bits=16)
                    costs={method:model_cost(record,method,tokens,cfg)
                           for method in ('dense','nm_ria_lsa_ls','channel_obs_w8_ls','channel_obs_w16_ls')}
                    for method,cost in costs.items():
                        measured=record['dense'] if method=='dense' else record['methods'][method]['compressed']
                        quality={d:dict(ppl=v['ppl'],relative_to_dense=v['ppl']/record['dense'][d]['ppl'],
                                        passed_5_percent=v['ppl']/record['dense'][d]['ppl']<=1.05)
                                 for d,v in measured.items()}
                        cycles.append(dict(seed=seed,method=method,tokens=tokens,config=asdict(cfg),
                                           **cost,measured_gpu_ppl=quality,
                                           cold_cycle_ratio_to_dense=cost['cold_cycles']/costs['dense']['cold_cycles'],
                                           cold_cycle_ratio_to_matched_channel=cost['cold_cycles']/costs['channel_obs_w8_ls']['cold_cycles'],
                                           cold_cycle_ratio_to_wider_channel=cost['cold_cycles']/costs['channel_obs_w16_ls']['cold_cycles']))
        write(args.out/'cycles.json',cycles)
        audits=[]
        traces={1:[],2:[]}; trace_meta={1:[],2:[]}
        # One alpha-1 control checks the existing direct path in this run too.
        control=np.arange(1,33,dtype=np.float16).reshape(8,4)/32
        xcontrol=np.arange(16,dtype=np.float16).reshape(4,4)/8
        lines,_,meta=rtl_case(control,np.zeros((8,4),dtype=int),[[i] for i in range(4)],
                              xcontrol,np.zeros((4,8),dtype=np.uint32),alpha=1)
        traces[1].extend(lines);trace_meta[1].append(dict(endpoint='synthetic_direct_control',**meta))
        for seed,record in records.items():
            for detail in record['methods']['nm_ria_lsa_ls']['layers']:
                index=detail['index']
                path=args.cache/f'seed-{seed}'/f'layer-{index}.pt'
                if sha(path)!=detail['endpoint_sha256']:
                    raise RuntimeError(f'Endpoint file changed: {path}')
                entry=torch.load(path,map_location='cpu',weights_only=True)
                w=entry['weight'].numpy();keep=entry['keep'].numpy()
                if digest(w)!=detail['weight_sha256'] or digest(keep)!=detail['mask_sha256']:
                    raise RuntimeError('Saved tensor changed')
                packed,selected,pairs=pack_three_of_four(w,keep,detail['candidate_blocks'])
                rng=np.random.default_rng(242140+100*seed+index)
                x=(rng.standard_normal((4,w.shape[1]))/4).astype(np.float16)
                pw,ps,pg=packed[:8,:12],selected[:8,:12],pairs[:12]
                partial=np.zeros((4,8),dtype=np.float64)
                exact=np.zeros((4,8),dtype=np.uint32)
                patch_tiles=[]
                for first in (0,4,8):
                    partial,timing=execute_tile(pw[:,first:first+4],ps[:,first:first+4],pg[first:first+4],
                        x,partial,input_ports=4,partial_read_ports=8,partial_write_ports=8)
                    patch_tiles.append(timing)
                    lines,exact,meta=rtl_case(pw[:,first:first+4],ps[:,first:first+4],pg[first:first+4],
                        x,exact,interval=1 if first==0 else 2,alpha=2)
                    traces[2].extend(lines)
                    trace_meta[2].append(dict(seed=seed,layer=index,physical_column_offset=first,**meta))
                original=np.asarray(detail['candidate_blocks'][:4]).ravel()
                expected=x[:,original].astype(np.float64)@w[:8,original].astype(np.float64).T
                np.testing.assert_allclose(partial,expected,rtol=1e-11,atol=1e-12)
                audit=dict(seed=seed,layer=index,path=str(path),endpoint_sha256=sha(path),
                    weight_sha256=digest(w),mask_sha256=digest(keep),shape=list(w.shape),
                    groups=len(pairs)//3,bit_exact_weight_roundtrip=True,
                    patch_max_absolute_error=float(np.max(np.abs(partial-expected))),
                    synthetic_input_sha256=digest(x),patch_tiles=patch_tiles,
                    patch_final_rtl_oracle_max_abs_difference_from_fp64=float(np.max(np.abs(exact.view(np.float32)-expected))))
                if index==0:
                    full_expected=x[:2].astype(np.float64)@w.astype(np.float64).T
                    full_actual=np.empty_like(full_expected)
                    candidates=np.asarray(pairs)
                    for row in range(0,len(w),32):
                        ids=np.take_along_axis(np.broadcast_to(candidates,(len(selected[row:row+32]),*candidates.shape)),
                                               selected[row:row+32,:,None],axis=-1)[...,0]
                        full_actual[:,row:row+32]=np.einsum('trc,rc->tr',x[:2,ids].astype(np.float64),
                                                            packed[row:row+32].astype(np.float64))
                    np.testing.assert_allclose(full_actual,full_expected,rtol=1e-11,atol=1e-12)
                    audit['full_fc2_math_max_absolute_error']=float(np.max(np.abs(full_actual-full_expected)))
                    audit['full_fc2_math_checked_outputs']=int(full_actual.size)
                audits.append(audit)
                write(args.out/'functional.json',audits)
                print('AUDITED',seed,index,flush=True)
                del entry,w,keep,packed,selected
        write(args.out/'rtl.json',simulate_rtl(args.cache,traces,trace_meta))
        if any(sha(ROOT/name)!=value for name,value in launch['source_sha256'].items()):
            raise RuntimeError('Source changed during execution')
        status.update(status='completed',stage='all checks completed',layers_audited=len(audits),
                      cost_records=len(cycles),finished_utc=datetime.now(timezone.utc).isoformat(),
                      full_model_hardware_arithmetic_ppl_measured=False,physical_speedup_measured=False)
    except BaseException as error:
        status.update(status='failed',error=repr(error),traceback=traceback.format_exc())
        raise
    finally:
        write(args.out/'status.json',status)


if __name__=='__main__':
    main()
