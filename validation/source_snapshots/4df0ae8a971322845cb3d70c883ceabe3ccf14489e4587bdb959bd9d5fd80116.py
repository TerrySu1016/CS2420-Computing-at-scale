"""WSL: validate and physically estimate two connected 32-PE tiles."""
import json,math,os,shutil,subprocess,time
from pathlib import Path
from run_fp_mac import ROOT,IP,VENDOR,LIB,run,sha
from ws_tile_vectors import write_vectors

BASE=ROOT/'validation/results/ws_tile_v3'
BUILD=Path('/mnt/c/Users/86138/.cache/proposalc/ws_tile_v3')
RTL=ROOT/'hardware/fp16_ws_tile.sv';TB=ROOT/'hardware/tb_fp16_ws_tile_explicit.sv'
FLOW=ROOT/'hardware/ws_tile_flow.tcl'


def main():
    if BASE.exists():raise RuntimeError('Preserve circuit attempt; use an explicit extension to retry')
    BASE.mkdir()
    paths=[Path(__file__),RTL,TB,FLOW,ROOT/'hardware/ws_tile_vectors.py',ROOT/'hardware/fma_vectors.py',
           ROOT/'hardware/WS_TILE_PROTOCOL.md',ROOT/'hardware/WS_TILE_FLOW_EXTENSION.md',ROOT/'hardware/WS_TILE_SIMULATION_EXTENSION.md',ROOT/'hardware/run_fp_mac.py',*IP]
    sources={str(p.relative_to(ROOT)):sha(p) for p in paths}
    for p in paths:
        dest=ROOT/'validation/source_snapshots'/(sha(p)+p.suffix)
        if dest.exists():assert dest.read_bytes()==p.read_bytes()
        else:dest.write_bytes(p.read_bytes())
    versions={name:subprocess.run(args,capture_output=True,text=True).stdout.strip() for name,args in
              [('yosys',['yosys','-V']),('openroad',['openroad','-version']),('verilator',['verilator','--version'])]}
    launch={'created_unix':time.time(),'source_sha256':sources,'versions':versions,'rows':8,'columns':4,
            'alphas':[1,2],'liberty_sha256':sha(LIB),'clock_target_ns':10.,'physical_flow_sha256':sha(FLOW)}
    launch['reused_alpha1_mapped_sha256']=sha(ROOT/'validation/results/ws_tile_v2/a1/mapped.v')
    (BASE/'launch.json').write_text(json.dumps(launch,indent=2)+'\n')
    cells=ROOT/'validation/results/hardware_frontend_v2/nangate_cells.v'
    records=[]
    for alpha in [1,2]:
        out=BASE/f'a{alpha}';out.mkdir();rec={'alpha':alpha,'started_unix':time.time(),
                 'source_sha256':sources,'launch_sha256':sha(BASE/'launch.json')}
        try:
            rec['vectors']=write_vectors(out/'vectors.txt',alpha)
            rec['vector_sha256']=sha(out/'vectors.txt')
            expected=f"PASS alpha={alpha} cycles={rec['vectors']['cycles']} outputs={rec['vectors']['checked_fp32_outputs']} forwarded={rec['vectors']['checked_forwarded_fp16_words']}"
            print('WS RTL',alpha,flush=True)
            run(['iverilog','-g2012','-s','tb',f'-Ptb.ALPHA={alpha}','-I',VENDOR,'-I',VENDOR/'RISCV',
                 '-o',out/'rtl.vvp',*IP,RTL,TB],out/'rtl_compile.log')
            run(['vvp',out/'rtl.vvp','+vectors='+str(out/'vectors.txt')],out/'rtl_sim.log',timeout=1200)
            assert expected in (out/'rtl_sim.log').read_text()
            rec['rtl_simulation']='passed'
            script=f'''read_verilog -sv -I{VENDOR} -I{VENDOR}/RISCV {' '.join(map(str,IP))} {RTL}
chparam -set ALPHA {alpha} -set ROWS 8 -set COLS 4 fp16_ws_tile
hierarchy -check -top fp16_ws_tile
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
            print('WS SYNTH',alpha,flush=True)
            if alpha==1:
                old=ROOT/'validation/results/ws_tile_v2/a1'
                assert sha(old/'mapped.v')==launch['reused_alpha1_mapped_sha256']
                for name in ['mapped.v','synth_stat.json','synth.log']:shutil.copy2(old/name,out/name)
                rec['synthesis_reused_from']='validation/results/ws_tile_v2/a1'
            else:
                run(['yosys','-s',out/'synth.ys'],out/'synth.log',timeout=3600)
            rec['synthesis']=json.loads((out/'synth_stat.json').read_text())['modules']['\\fp16_ws_tile']
            gate=TB.read_text().replace('fp16_ws_tile #(.ALPHA(ALPHA),.ROWS(ROWS),.COLS(COLS)) dut(.*);','fp16_ws_tile dut(.*);')
            (out/'tb_gate.sv').write_text(gate)
            build=BUILD/f'a{alpha}'/'verilator_obj';build.parent.mkdir(parents=True,exist_ok=True)
            rec['build_directory']=str(build)
            print('WS GATE',alpha,flush=True)
            run(['verilator','--binary','--timing','--top-module','tb','-Wno-fatal','-j','2',f'-GALPHA={alpha}',
                 '--Mdir',build,out/'mapped.v',cells,out/'tb_gate.sv'],out/'gate_compile.log',timeout=3600)
            run([build/'Vtb','+vectors='+str(out/'vectors.txt')],out/'gate_sim.log',timeout=600)
            assert expected in (out/'gate_sim.log').read_text()
            rec.update(status='logic_completed',mapped_simulation='passed')
        except Exception as error:
            rec.update(status='failed',error=repr(error));(out/'record.json').write_text(json.dumps(rec,indent=2)+'\n');raise
        (out/'record.json').write_text(json.dumps(rec,indent=2)+'\n');records.append(rec)
    side=math.ceil(math.sqrt(max(r['synthesis']['area'] for r in records)/.25))+8
    for rec in records:
        out=BASE/f"a{rec['alpha']}"
        try:
            print('WS PHYSICAL',rec['alpha'],'side',side,flush=True)
            env={**os.environ,'CC_HW_ROOT':str(ROOT),'CC_HW_OUT':str(out),'CC_HW_SIDE':str(side)}
            run(['openroad','-exit',FLOW],out/'openroad.log',env=env,timeout=3600)
            rec['physical']=json.loads((out/'physical_metrics.json').read_text())
            rec.update(status='completed',finished_unix=time.time())
        except Exception as error:
            rec.update(status='physical_failed',error=repr(error));(out/'record.json').write_text(json.dumps(rec,indent=2)+'\n');raise
        (out/'record.json').write_text(json.dumps(rec,indent=2)+'\n')
        print('WS DONE',rec['alpha'],rec['physical'],flush=True)


if __name__=='__main__':main()
