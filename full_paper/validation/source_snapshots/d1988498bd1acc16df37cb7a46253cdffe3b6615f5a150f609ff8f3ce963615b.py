"""WSL: map and route matched alpha=1/2 row-broadcast connected tiles."""
import json,math,os,shutil,subprocess,time
from pathlib import Path
from run_fp_mac import ROOT,VENDOR,IP,LIB,run,sha


def main():
    base=ROOT/'validation/results/connected_predecode'
    if base.exists():raise RuntimeError('Preserve implementation attempt')
    prepath=ROOT/'validation/results/connected_predecode_rtl/record.json'
    while not prepath.exists():time.sleep(15)
    pre=json.loads(prepath.read_text());assert pre['status']=='completed'
    # Serialize memory-intensive hardware jobs and require the original flow.
    old=[]
    for alpha in [1,2]:
        p=ROOT/f'validation/results/ws_tile_v3/a{alpha}/record.json'
        while True:
            r=json.loads(p.read_text())
            if r['status']!='logic_completed':break
            time.sleep(15)
        assert r['status']=='completed', 'Inspect original physical-flow failure'
        old.append(r)
    # All previous connected variants must finish before this expensive stage.
    for cluster in [4,8]:
        for alpha in [1,2]:
            path=ROOT/f'validation/results/post_route_hold/k{cluster}_a{alpha}/record.json'
            while not path.exists():time.sleep(20)
            previous=json.loads(path.read_text())
            assert previous['status']=='completed','Inspect previous physical failure'
    base.mkdir()
    rtl=ROOT/'hardware/fp16_predecoded_tile.sv';tb=ROOT/'hardware/tb_fp16_predecoded_tile.sv'
    flow=ROOT/'hardware/ws_tile_flow.tcl'
    paths=[Path(__file__),rtl,tb,flow,ROOT/'hardware/CONNECTED_PREDECODE_PROTOCOL.md',
        ROOT/'hardware/run_fp_mac.py',ROOT/'hardware/check_connected_predecode_rtl.py',
        ROOT/'hardware/row_broadcast_vectors.py',ROOT/'hardware/aperiodic_ws_vectors.py',
        ROOT/'hardware/ws_tile_vectors.py',ROOT/'hardware/fma_vectors.py',*IP]
    sources={str(p.relative_to(ROOT)):sha(p) for p in paths}
    for p in paths:
        if str(p.relative_to(ROOT)) in pre['source_sha256']:
            assert sha(p)==pre['source_sha256'][str(p.relative_to(ROOT))]
        dst=ROOT/'validation/source_snapshots'/(sha(p)+p.suffix)
        if dst.exists():assert dst.read_bytes()==p.read_bytes()
        else:dst.write_bytes(p.read_bytes())
    versions={name:subprocess.run(args,capture_output=True,text=True).stdout.strip() for name,args in
        [('yosys',['yosys','-V']),('openroad',['openroad','-version']),('verilator',['verilator','--version'])]}
    launch={'source_sha256':sources,'preflight_sha256':sha(prepath),'created_unix':time.time(),
        'alphas':[1,2],'clusters':[4,8],'rows':8,'columns':4,'liberty_sha256':sha(LIB),'versions':versions,
        'old_record_sha256':{str(a):sha(ROOT/f'validation/results/ws_tile_v3/a{a}/record.json') for a in [1,2]}}
    (base/'launch.json').write_text(json.dumps(launch,indent=2)+'\n')
    records=[];cells=ROOT/'validation/results/hardware_frontend_v2/nangate_cells.v'
    for cluster in [4,8]:
        for alpha in [1,2]:
            out=base/f'k{cluster}_a{alpha}';out.mkdir()
            rec={'alpha':alpha,'cluster':cluster,'source_sha256':sources,'launch_sha256':sha(base/'launch.json'),
                'started_unix':time.time()}
            try:
                prior=ROOT/f'validation/results/connected_predecode_rtl/a{alpha}_k{cluster}'
                vector=next(r for r in pre['records'] if r['alpha']==alpha and r['cluster']==cluster)
                assert sha(prior/'vectors.txt')==vector['vector_sha256']
                for name in ['vectors.txt','simulate.log']:shutil.copy2(prior/name,out/name)
                rec.update(vectors=vector['vectors'],vector_sha256=vector['vector_sha256'],rtl_simulation='passed')
                script=f'''read_verilog -sv -I{VENDOR} -I{VENDOR}/RISCV {' '.join(map(str,IP))} {rtl}
chparam -set ALPHA {alpha} -set CLUSTER {cluster} -set ROWS 8 -set COLS 4 fp16_predecoded_tile
hierarchy -check -top fp16_predecoded_tile
rename -top fp16_ws_tile
synth -top fp16_ws_tile -flatten
dfflibmap -liberty {LIB}
abc -liberty {LIB} -D 10000
read_liberty -lib {LIB}
clean
check -assert
tee -o {out}/synth_stat.json stat -json -liberty {LIB}
write_verilog -noattr -noexpr {out}/mapped.v
'''
                (out/'synth.ys').write_text(script)
                print('CONNECTED PREDECODE SYNTH',cluster,alpha,flush=True)
                run(['yosys','-s',out/'synth.ys'],out/'synth.log',timeout=3600)
                rec['synthesis']=json.loads((out/'synth_stat.json').read_text())['modules']['\\fp16_ws_tile']
                gate=tb.read_text().replace('fp16_predecoded_tile #(.ALPHA(ALPHA),.ROWS(ROWS),.COLS(COLS),.CLUSTER(CLUSTER)) dut(.*);','fp16_ws_tile dut(.*);')
                (out/'tb_gate.sv').write_text(gate)
                build=Path(f'/mnt/c/Users/86138/.cache/proposalc/connected_predecode/k{cluster}_a{alpha}/verilator_obj')
                build.parent.mkdir(parents=True,exist_ok=True);rec['build_directory']=str(build)
                print('CONNECTED PREDECODE GATE',cluster,alpha,flush=True)
                run(['verilator','--binary','--timing','--top-module','tb','-Wno-fatal','-j','2',f'-GALPHA={alpha}',
                    f'-GCLUSTER={cluster}','--Mdir',build,out/'mapped.v',cells,out/'tb_gate.sv'],out/'gate_compile.log',timeout=3600)
                run([build/'Vtb','+vectors='+str(out/'vectors.txt')],out/'gate_sim.log',timeout=600)
                v=rec['vectors'];expected=f"PASS alpha={alpha} cycles={v['cycles']} outputs={v['checked_fp32_outputs']} forwarded={v['checked_forwarded_fp16_words']}"
                assert expected in (out/'gate_sim.log').read_text()
                rec.update(status='logic_completed',mapped_simulation='passed')
            except Exception as exc:
                rec.update(status='failed',error=repr(exc));(out/'record.json').write_text(json.dumps(rec,indent=2)+'\n');raise
            (out/'record.json').write_text(json.dumps(rec,indent=2)+'\n');records.append(rec)
    side=math.ceil(math.sqrt(max(r['synthesis']['area'] for r in old+records)/.25))+8
    assert all(r['physical']['die_side_um']==side for r in old),'Matched-die extension required'
    for rec in records:
        out=base/f"k{rec['cluster']}_a{rec['alpha']}"
        try:
            print('CONNECTED PREDECODE PHYSICAL',rec['cluster'],rec['alpha'],side,flush=True)
            env={**os.environ,'CC_HW_ROOT':str(ROOT),'CC_HW_OUT':str(out),'CC_HW_SIDE':str(side)}
            run(['openroad','-exit',flow],out/'openroad.log',env=env,timeout=3600)
            rec.update(physical=json.loads((out/'physical_metrics.json').read_text()),status='completed',finished_unix=time.time())
        except Exception as exc:
            rec.update(status='physical_failed',error=repr(exc));(out/'record.json').write_text(json.dumps(rec,indent=2)+'\n');raise
        (out/'record.json').write_text(json.dumps(rec,indent=2)+'\n')
        print('CONNECTED PREDECODE DONE',rec['cluster'],rec['alpha'],rec['physical'],flush=True)

if __name__=='__main__':main()
