"""Replay saved DeiT weights through clocked links and report bounded array costs."""
import argparse
from collections import Counter
from dataclasses import asdict
from datetime import datetime, timezone
import gc
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import numpy as np
import torch
from safetensors.torch import load_file
from hardware.cc_systolic_replay import ArrayConfig, projection_cost, rtl_case
from hardware.weight_stationary_schedule import pack_matrix
from hardware.tiled_weight_stationary import execute_tile, execute_matrix

OLD = ROOT/'validation/results/vision_cc_20261122'
SLUG = 'deit_base_patch16_224'
MODEL = SLUG + '.fb_in1k'


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(2**20), b''):
            h.update(block)
    return h.hexdigest()


def utc():
    return datetime.now(timezone.utc).isoformat()


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, allow_nan=False)+'\n', encoding='utf-8')


def wslpath(path):
    path = Path(path).resolve()
    return '/mnt/' + path.drive[0].lower() + '/' + '/'.join(path.parts[1:])


def patch_replay(packed, selected, groups, x, cc):
    start = next((i for i,g in enumerate(groups) if len(g) == 2), 0) if cc else 0
    start = min(start, len(groups)-8)
    w = packed[:8, start:start+8]
    s = selected[:8, start:start+8]
    g = groups[start:start+8]
    partial = np.zeros((len(x), 8), dtype=np.float64)
    tile_records = []
    for offset in [0, 4]:
        partial, record = execute_tile(w[:,offset:offset+4], s[:,offset:offset+4],
                                      g[offset:offset+4], x, partial,
                                      input_ports=4, partial_read_ports=8, partial_write_ports=8)
        tile_records.append(record)
    expected = np.empty_like(partial)
    for r in range(8):
        indices = [group[int(s[r,c])] for c,group in enumerate(g)]
        expected[:,r] = x[:,indices].astype(np.float64) @ w[r].astype(np.float64)
    np.testing.assert_allclose(partial, expected, rtol=1e-11, atol=1e-12)
    audit = dict(start_physical_column=start, rows=8, columns=8, tokens=len(x),
                 max_absolute_error=float(np.max(np.abs(partial-expected))),
                 row_dependent_group_count=sum(len(set(s[:,c]))>1 for c in range(8)),
                 tiles=tile_records)
    return audit, (w, s, g, x)


def add_rtl_cases(trace, trace_meta, endpoint, patch, cc):
    w, selected, groups, x = patch
    alpha = 2 if cc else 1
    partial = np.zeros((len(x), 8), dtype=np.uint32)
    for offset in [0, 4]:
        lines, partial, meta = rtl_case(w[:,offset:offset+4], selected[:,offset:offset+4],
                                       groups[offset:offset+4], x, partial,
                                       interval=1 if offset == 0 else 2, alpha=alpha)
        trace[alpha].extend(lines)
        trace_meta[alpha].append(dict(endpoint=endpoint, physical_tile_offset=offset, **meta))


def cost_endpoint(record, payload, profile, config, batch):
    totals = Counter()
    fc1 = Counter(); fc2 = Counter(); intervals = Counter()
    method = record['method']
    for i in range(12):
        name = f'blocks.{i}.mlp.fc2'
        producer = f'blocks.{i}.mlp.fc1'
        p1, p2 = profile['operators'][producer], profile['operators'][name]
        assert p1['positions'] == p2['positions'] == 197
        tokens = batch*p2['positions']
        m, k = p2['shape']
        producer_rows, producer_inputs = p1['shape']
        assert producer_rows == k and producer_inputs == m
        if method == 'channel_wanda_ls':
            k = len(payload[name]['retained_channel_indices'])
            producer_rows = k
        a = projection_cost(producer_rows, producer_inputs, None, tokens, config)
        cc = method == 'cc_wanda_ls'
        b = projection_cost(m, k, payload[name]['groups'] if cc else None, tokens, config, cc)
        for target, result in [(fc1,a), (fc2,b)]:
            for key, value in result.items():
                if isinstance(value, int) and not key.startswith(('logical_', 'physical_')):
                    target[key] += value
                    totals[key] += value
            intervals.update(result['issue_interval_tile_counts'])
    return dict(endpoint=record['endpoint'], method=method, seed=record['seed'],
                target_whole_model_mac_saving=record['target_mac_saving'],
                existing_fp32_accuracy=record['accuracy'], batch=batch, config=asdict(config),
                **totals, fc1=dict(fc1), fc2=dict(fc2),
                issue_interval_tile_counts=dict(intervals))


def simulate_rtl(cache, traces, trace_meta):
    vendor = ROOT/'.cache/proposalc/hardware/hardfloat/HardFloat-1/source'
    names = ['HardFloat_primitives.v', 'HardFloat_rawFN.v', 'isSigNaNRecFN.v',
             'fNToRecFN.v', 'recFNToFN.v', 'recFNToRecFN.v', 'mulAddRecFN.v',
             'RISCV/HardFloat_specialize.v']
    sources = [vendor/name for name in names] + [ROOT/'hardware/fp16_ws_tile.sv',
                                               ROOT/'hardware/tb_fp16_ws_tile_explicit.sv']
    records = []
    for alpha in [1,2]:
        vectors = cache/f'a{alpha}-vectors.txt'
        vectors.write_text('\n'.join(traces[alpha])+'\n', encoding='ascii')
        binary = cache/f'a{alpha}.vvp'
        command = ['wsl','-d','Ubuntu','--','iverilog','-g2012','-s','tb',f'-Ptb.ALPHA={alpha}',
                   '-I',wslpath(vendor),'-I',wslpath(vendor/'RISCV'),'-o',wslpath(binary),
                   *map(wslpath,sources)]
        print('RTL compile', alpha, flush=True)
        with (cache/f'a{alpha}-compile.log').open('w') as log:
            result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, timeout=180)
        if result.returncode:
            raise RuntimeError('Icarus compilation failed; preserved log in '+str(cache))
        print('RTL simulate', alpha, flush=True)
        with (cache/f'a{alpha}-simulation.log').open('w') as log:
            result = subprocess.run(['wsl','-d','Ubuntu','--','vvp',wslpath(binary),
                                     '+vectors='+wslpath(vectors)],
                                    stdout=log, stderr=subprocess.STDOUT, timeout=600)
        expected = (f"PASS alpha={alpha} cycles={len(traces[alpha])} "
                    f"outputs={sum(r['checked_fp32_outputs'] for r in trace_meta[alpha])} "
                    f"forwarded={sum(r['checked_forwarded_fp16_words'] for r in trace_meta[alpha])}")
        output = (cache/f'a{alpha}-simulation.log').read_text()
        if result.returncode or expected not in output:
            raise RuntimeError('RTL replay failed: '+output[-1500:])
        records.append(dict(alpha=alpha, status='passed', expected=expected, cases=trace_meta[alpha],
                            vectors=dict(path=str(vectors),sha256=sha(vectors)),
                            log=output, sources={str(p.relative_to(ROOT)):sha(p) for p in sources}))
    return records


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--artifacts', type=Path, required=True)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--out', type=Path, default=ROOT/'validation/results/systolic_replay_20261122')
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    if (args.out/'launch.json').exists():
        raise RuntimeError('Preserve completed/failed attempts; select a new --out')
    torch.set_num_threads(4)
    identity = json.loads((OLD/'identity.json').read_text())
    parent = json.loads((OLD/'summary.json').read_text())
    profile = json.loads((OLD/(SLUG+'-work.json')).read_text())
    source_names = ['validation/systolic_replay_20261122/PROTOCOL.md',
                    'validation/systolic_replay_20261122/run.py', 'hardware/cc_systolic_replay.py',
                    'hardware/weight_stationary_schedule.py', 'hardware/tiled_weight_stationary.py',
                    'hardware/fma_vectors.py', 'tests/test_cc_systolic_replay.py']
    launch = dict(started_utc=utc(), parent_identity=identity['identity_sha256'],
                  sources={n:sha(ROOT/n) for n in source_names},
                  python=platform.python_version(), numpy=np.__version__, torch=torch.__version__,
                  mode='CPU simulation only; no cloud resource creation',
                  bands=[64,128,256], batches=[1,8])
    args.out.mkdir(parents=True, exist_ok=True)
    for n in source_names:
        target=args.out/'source'/n
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT/n).read_bytes())
    write(args.out/'launch.json', launch)
    write(args.out/'status.json', dict(status='running', started_utc=utc()))
    records, functional, inputs, traces, trace_meta = [], [], {}, {1:[],2:[]}, {1:[],2:[]}
    for p in [OLD/'identity.json', OLD/'summary.json', OLD/(SLUG+'-work.json')]:
        inputs[p.name] = dict(path=str(p), sha256=sha(p))
    try:
        # Pinned original checkpoint supplies only the dense numeric control.
        assets=json.loads((ROOT/'validation/vision_assets_manifest.json').read_text())
        checkpoint=next(r for r in assets['files'] if MODEL in r['path'] and r['path'].endswith('model.safetensors'))
        dense_path=ROOT/checkpoint['path']
        assert sha(dense_path)==checkpoint['sha256']
        dense_weights=load_file(str(dense_path))
        inputs['checkpoint']=checkpoint
        dense=json.loads((OLD/(SLUG+'-sNone-00-dense.json')).read_text())
        endpoint_paths=[OLD/(SLUG+'-sNone-00-dense.json')]+[
            OLD/f'{SLUG}-s{seed}-{budget:02d}-{method}.json'
            for seed in [61,73] for budget in [5,10]
            for method in ['cc_wanda_ls','channel_wanda_ls']]
        calibration = None
        last_seed = None
        full_replay = None
        for path in endpoint_paths:
            start=time.perf_counter()
            assert sha(path)==parent['audit']['raw_endpoint_sha256'][path.name]
            record=json.loads(path.read_text())
            assert record['status']=='completed' and record['identity_sha256']==identity['identity_sha256']
            inputs[path.name]=dict(path=str(path),sha256=sha(path))
            seed=record['seed'] or 61
            if seed != last_seed:
                cal_path=args.artifacts/f'{SLUG}-s{seed}-{identity["identity_sha256"][:12]}-covariance.pt'
                inputs[cal_path.name]=dict(path=str(cal_path),sha256=sha(cal_path),
                                           provenance='Saved calibration; hash frozen at replay launch')
                calibration=torch.load(cal_path,map_location='cpu')
                assert set(calibration['counts'].values())=={32000}
                last_seed=seed
            payload=None
            if record['method']!='dense':
                artifact=Path(record['artifact']['path'])
                assert sha(artifact)==record['artifact']['sha256']
                loaded=torch.load(artifact,map_location='cpu')
                assert loaded['identity_sha256']==identity['identity_sha256'] and loaded['endpoint']==record['endpoint']
                payload=loaded['layers']
                inputs[path.name]=dict(path=str(path),sha256=sha(path),artifact=record['artifact'])
            for bandwidth in [64,128,256]:
                for batch in [1,8]:
                    records.append(cost_endpoint(record,payload,profile,
                                                  ArrayConfig(input_words=bandwidth),batch))
            layer_names=[f'blocks.{i}.mlp.fc2' for i in range(12)]
            if record['method']=='dense':
                layer_names=layer_names[:1]
            for name in layer_names:
                x=calibration['samples'][name].numpy()
                cc=record['method']=='cc_wanda_ls'
                if cc:
                    item=payload[name]
                    q=item['weights'].numpy(); keep=item['keep'].numpy(); groups=item['groups']
                    packed,selected=pack_matrix(q,groups,keep)
                else:
                    channels=(payload[name]['retained_channel_indices'].tolist() if payload else
                              list(range(dense_weights[name+'.weight'].shape[1])))
                    q=(payload[name]['weights'] if payload else dense_weights[name+'.weight']).numpy()
                    groups=[[int(j)] for j in channels]
                    packed=q[:,channels]; selected=np.zeros(packed.shape,dtype=np.int64)
                audit, patch=patch_replay(packed,selected,groups,x,cc)
                functional.append(dict(endpoint=record['endpoint'],layer=name,**audit))
                if name=='blocks.0.mlp.fc2':
                    add_rtl_cases(traces,trace_meta,record['endpoint'],patch,cc)
                    if cc and seed==61 and record['target_mac_saving']==.1:
                        print('Full FC2 clocked matrix replay', flush=True)
                        actual, tile_log=execute_matrix(q,keep,groups,x,row_tile=128,column_tile=128,
                                                       input_ports=128,partial_ports=128)
                        expected=x.astype(np.float64) @ q.astype(np.float64).T
                        np.testing.assert_allclose(actual,expected,rtol=1e-10,atol=1e-11)
                        np.savez_compressed(args.cache/'full-fc2-output.npz',actual=actual,expected=expected)
                        write(args.cache/'full-fc2-tiles.json',tile_log)
                        full_replay=dict(endpoint=record['endpoint'],layer=name,shape=list(q.shape),tokens=len(x),
                                         tiles=len(tile_log),outputs=actual.size,
                                         max_absolute_error=float(np.abs(actual-expected).max()),
                                         output_path=str(args.cache/'full-fc2-output.npz'),
                                         output_sha256=sha(args.cache/'full-fc2-output.npz'),
                                         scope='FP64 mapping verification; active edge tiles, not the padded performance model')
                del packed, selected
            print('Replayed',record['endpoint'],round(time.perf_counter()-start,2),'host seconds',flush=True)
            write(args.out/'status.json',dict(status='running',endpoints_done=len(records)//6,
                                             last_endpoint=record['endpoint'],updated_utc=utc()))
            if payload is not None:
                del loaded,payload
            gc.collect()
        for row in records:
            reference=next(r for r in records if r['method']=='dense' and r['batch']==row['batch'] and
                           r['config']==row['config'])
            row['cold_cycle_speedup_vs_dense']=reference['cold_cycles']/row['cold_cycles']
            row['compute_cycle_speedup_vs_dense']=reference['compute_cycles']/row['compute_cycles']
            row['ffn_static_mac_saving']=1-row['useful_macs']/reference['useful_macs']
            # Match the original whole-model budget after restricting to FFN work.
            if row['method']!='dense':
                source=next(json.loads(p.read_text()) for p in endpoint_paths if p.stem==row['endpoint'])
                expected_saved=source['compression']['saved_macs']*row['batch']
                assert reference['useful_macs']-row['useful_macs']==expected_saved
        write(args.out/'cycle_results.json',records)
        write(args.out/'functional.json',dict(patches=functional,full_projection=full_replay))
        write(args.out/'inputs.json',inputs)
        rtl=simulate_rtl(args.cache,traces,trace_meta)
        write(args.out/'rtl.json',rtl)
        tools=subprocess.run(['wsl','-d','Ubuntu','--','iverilog','-V'],capture_output=True,text=True)
        write(args.out/'environment.json',dict(iverilog=tools.stdout.splitlines()[0],
                                               python=platform.python_version(),numpy=np.__version__,torch=torch.__version__))
        write(args.out/'status.json',dict(status='completed',finished_utc=utc(),
                                         endpoint_configurations=len(records),clocked_patches=len(functional),
                                         full_projection_outputs=full_replay['outputs'],rtl_status='passed'))
        print('COMPLETED',args.out,flush=True)
    except Exception as error:
        write(args.out/'status.json',dict(status='failed',error=repr(error),traceback=traceback.format_exc(),utc=utc()))
        raise


if __name__=='__main__':
    main()
