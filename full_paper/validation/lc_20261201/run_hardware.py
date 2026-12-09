"""CPU-only RTL, mapped-netlist replay and Nangate45 frontend measurement."""
import hashlib,json,math,os,random,subprocess,sys,time,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from hardware.fma_vectors import decode,rshift_rne
from hardware.collision_vectors import add16
VENDOR=ROOT/'.cache/proposalc/hardware/hardfloat/HardFloat-1/source'
LIB=ROOT/'.cache/proposalc/hardware/nangate45/lib/NangateOpenCellLibrary_typical.lib'
IP=[VENDOR/n for n in ['HardFloat_primitives.v','HardFloat_rawFN.v','isSigNaNRecFN.v','fNToRecFN.v','recFNToFN.v','addRecFN.v','mulRecFN.v','RISCV/HardFloat_specialize.v']]
OUT=ROOT/'validation/results/lc_20261201/hardware_final'
RTL=ROOT/'hardware/lc_shared_frontend.sv'

def mul16(a_bits,b_bits):
    a,b=decode(a_bits,5,10),decode(b_bits,5,10);sign=a[1]^b[1]
    if a[0]=='nan' or b[0]=='nan':return 0x7e00
    if a[0]=='inf' or b[0]=='inf':
        if (a[0]=='finite' and a[2]==0) or (b[0]=='finite' and b[2]==0):return 0x7e00
        return (sign<<15)|0x7c00
    magnitude=a[2]*b[2];exponent=a[3]+b[3]
    if not magnitude:return sign<<15
    leading=magnitude.bit_length()-1+exponent
    if leading < -14:return (sign<<15)|rshift_rne(magnitude,-24-exponent)
    mantissa=rshift_rne(magnitude,magnitude.bit_length()-11)
    if mantissa==2048:mantissa>>=1;leading+=1
    if leading>15:return (sign<<15)|0x7c00
    return (sign<<15)|((leading+15)<<10)|(mantissa-1024)

def vectors(path,rows,mode,cycles=2048):
    rng=random.Random(24201201)
    edge=[0,0x8000,1,0x8001,0x3ff,0x400,0x3c00,0xbc00,0x3555,0x7bff,0xfbff,0x7c00,0xfc00,0x7e00]
    pack=lambda vals,bits:sum(int(v)<<(i*bits) for i,v in enumerate(vals))
    history=[];lines=[];s=1 if mode==0 else 2
    for cycle in range(cycles):
        rst=cycle in (0,1,1001,1002)
        a,b,c=[rng.randrange(65536) for _ in range(3)]
        if cycle<256:a,b,c=edge[cycle%len(edge)],edge[(cycle//len(edge))%len(edge)],[0x3400,0x3c00,0x4400][cycle%3]
        codes=[(cycle+r)%(2 if mode==0 else 4) for r in range(rows)]
        scaled=mul16(b,c) if mode==2 else b
        choices=[a,b,add16(a,scaled),add16(a,scaled,True)]
        result=[choices[k] for k in codes]
        if rst:history=[];expected=[0]*rows
        else:expected=history[-(mode+1)] if len(history)>=mode+1 else [0]*rows
        lines.append(f'{int(rst):x} {a|(b<<16):08x} {c:04x} {pack(codes,s):x} {pack(expected,16):x}')
        history.append([0]*rows if rst else result)
    path.write_text('\n'.join(lines)+'\n');return cycles

def tb(rows,mode,mapped=False):
    s=1 if mode==0 else 2
    inst='lc_shared_frontend dut(.*);' if mapped else f'lc_shared_frontend #(.ROWS({rows}),.MODE({mode})) dut(.*);'
    return f'''module tb;
reg clk=0,rst=0;reg [31:0] input_words=0;reg [15:0] slope=0;
reg [{rows*s-1}:0] selectors=0;wire [{rows*16-1}:0] output_words;
reg [{rows*16-1}:0] expected;integer fd,count=0,rc;reg [2047:0] path;
{inst}
initial begin
if(!$value$plusargs("vectors=%s",path))$fatal(1,"vectors");
fd=$fopen(path,"r");if(!fd)$fatal(1,"open");
while(!$feof(fd))begin
rc=$fscanf(fd,"%h %h %h %h %h\\n",rst,input_words,slope,selectors,expected);
if(rc==5)begin
#5;clk=1;#1;if(output_words!==expected)$fatal(1,"mismatch cycle %d observed=%h expected=%h",count,output_words,expected);
#4;clk=0;count=count+1;
end end
$display("PASS cycles=%0d outputs=%0d",count,count*{rows});$finish;
end endmodule
'''

def run(cmd,log,env=None,timeout=1800):
    with log.open('w') as f:r=subprocess.run(list(map(str,cmd)),stdout=f,stderr=subprocess.STDOUT,env=env,timeout=timeout)
    if r.returncode:raise RuntimeError(f'Failed {cmd[0]}: {log}')

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,o):p.write_text(json.dumps(o,indent=2)+'\n')

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    record=dict(status='running',started_unix=time.time(),scope='Shared edge scale/preadd and row selection only; no MACs/SRAM/full array',
                source_sha256={p.relative_to(ROOT).as_posix():sha(p) for p in [Path(__file__),RTL,*IP]},liberty_sha256=sha(LIB),results=[])
    save(OUT/'summary.json',record)
    cells=ROOT/'validation/results/hardware_frontend_v2/nangate_cells.v'
    try:
        for rows in (16,128):
            for mode in (0,1,2):
                d=OUT/f'r{rows}_m{mode}';d.mkdir(exist_ok=True);print('FRONTEND',rows,mode,flush=True)
                count=vectors(d/'vectors.txt',rows,mode);(d/'tb.sv').write_text(tb(rows,mode))
                run(['iverilog','-g2012','-s','tb','-I',VENDOR,'-I',VENDOR/'RISCV','-o',d/'rtl.vvp',*IP,RTL,d/'tb.sv'],d/'compile.log')
                run(['vvp',d/'rtl.vvp','+vectors='+str(d/'vectors.txt')],d/'rtl.log')
                assert f'PASS cycles={count}' in (d/'rtl.log').read_text()
                script=f'''read_verilog -sv -I{VENDOR} -I{VENDOR}/RISCV {' '.join(map(str,IP))} {RTL}
chparam -set ROWS {rows} -set MODE {mode} lc_shared_frontend
hierarchy -check -top lc_shared_frontend
synth -top lc_shared_frontend -flatten
dfflibmap -liberty {LIB}
abc -liberty {LIB} -D 10000
read_liberty -lib {LIB}
clean
check -assert
tee -o {d}/stat.json stat -json -liberty {LIB}
write_verilog -noattr -noexpr {d}/mapped.v
'''
                (d/'synth.ys').write_text(script);run(['yosys','-s',d/'synth.ys'],d/'synth.log')
                stat=json.loads((d/'stat.json').read_text())['modules']['\\lc_shared_frontend']
                (d/'tb_gate.sv').write_text(tb(rows,mode,True))
                if rows==128:
                    build=Path('/tmp/lc_frontend_build')/f'r{rows}_m{mode}';build.parent.mkdir(parents=True,exist_ok=True)
                    run(['verilator','--binary','--timing','--top-module','tb','-Wno-fatal','-j','2','--Mdir',build,cells,d/'mapped.v',d/'tb_gate.sv'],d/'gate_compile.log')
                    run([build/'Vtb','+vectors='+str(d/'vectors.txt')],d/'gate.log')
                else:
                    run(['iverilog','-g2012','-s','tb','-o',d/'gate.vvp',cells,d/'mapped.v',d/'tb_gate.sv'],d/'gate_compile.log')
                    run(['vvp',d/'gate.vvp','+vectors='+str(d/'vectors.txt')],d/'gate.log')
                assert f'PASS cycles={count}' in (d/'gate.log').read_text()
                row=dict(rows=rows,mode=mode,pipeline_stages=mode+2,initiation_interval=1,rtl='passed',mapped='passed',checked_outputs=count*rows,
                         synthesis=stat,vectors_sha256=sha(d/'vectors.txt'),mapped_sha256=sha(d/'mapped.v'))
                record['results'].append(row);save(OUT/'summary.json',record)
        # Same die per row-count; different modes receive the same clock/load.
        for row in record['results']:
            d=OUT/f"r{row['rows']}_m{row['mode']}"
            side=math.ceil(math.sqrt(max(x['synthesis']['area'] for x in record['results'] if x['rows']==row['rows'])/.25))+10
            flow=(ROOT/'hardware/frontend_flow.tcl').read_text().replace('set root [file normalize [file join [file dirname [info script]] ..]]',f'set root {ROOT}').replace('link_design cc_frontend','link_design lc_shared_frontend').replace('-period 5.0','-period 10.0').replace('clock_period_ns\\\":5.0','clock_period_ns\\\":10.0')
            (d/'physical.tcl').write_text(flow)
            run(['openroad','-exit',d/'physical.tcl'],d/'physical.log',env={**os.environ,'CC_HW_OUT':str(d),'CC_HW_SIDE':str(side)})
            row['physical']=json.loads((d/'physical_metrics.json').read_text());save(OUT/'summary.json',record)
        record['status']='completed'
    except Exception as e:record.update(status='failed',error=repr(e),traceback=traceback.format_exc());raise
    finally:record['finished_unix']=time.time();save(OUT/'summary.json',record)

if __name__=='__main__':main()
