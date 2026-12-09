"""Verilator replay of shared FP16 arithmetic connected to a 48-PE array."""
import hashlib,json,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'validation/results/lc_20261201/array'
VENDOR=ROOT/'.cache/proposalc/hardware/hardfloat/HardFloat-1/source'
IP=[VENDOR/n for n in ['HardFloat_primitives.v','HardFloat_rawFN.v','isSigNaNRecFN.v','fNToRecFN.v','recFNToFN.v','recFNToRecFN.v','addRecFN.v','mulRecFN.v','mulAddRecFN.v','RISCV/HardFloat_specialize.v']]
RTL=[ROOT/'hardware'/n for n in ['fp16_ws_tile.sv','lc_shared_frontend.sv','lc_systolic_tile.sv']]

def testbench(lc):
    return f'''module tb;
reg clk=0,rst=1,config_en=0;
reg [191:0] config_weights=0;reg [23:0] config_selectors=0;
reg [11:0] raw_valid=0;reg [383:0] raw_words=0;reg [191:0] slopes=0;
reg [127:0] input_sums=0;wire [3:0] right_valid;wire [127:0] right_sums;
reg [3:0] expected_rv;reg [127:0] expected_sums;
reg next_rst,next_config;reg [191:0] next_weights,next_slopes;
reg [23:0] next_selectors;reg [11:0] next_valid;reg [383:0] next_words;
reg [127:0] next_sums;
integer fd,rc,cycles=0,outputs=0,j;reg [2047:0] path;
lc_systolic_tile #(.LC({lc})) dut(.*);
initial begin
if(!$value$plusargs("vectors=%s",path))$fatal(1,"vectors");fd=$fopen(path,"r");if(!fd)$fatal(1,"open");
while(!$feof(fd))begin
rc=$fscanf(fd,"%h %h %h %h %h %h %h %h %h %h\\n",next_rst,next_config,next_weights,next_selectors,next_valid,next_words,next_slopes,next_sums,expected_rv,expected_sums);
if(rc==10)begin
rst=next_rst;config_en=next_config;config_weights=next_weights;config_selectors=next_selectors;
raw_valid=next_valid;raw_words=next_words;slopes=next_slopes;input_sums=next_sums;
#5;clk=1;#1;
if(right_valid!==expected_rv)$fatal(1,"valid cycle=%0d got=%h expected=%h",cycles,right_valid,expected_rv);
for(j=0;j<4;j=j+1)if(expected_rv[j])begin
if(right_sums[j*32+:32]!==expected_sums[j*32+:32])$fatal(1,"FMA cycle=%0d row=%0d got=%h expected=%h",cycles,j,right_sums[j*32+:32],expected_sums[j*32+:32]);
outputs=outputs+1;end
#4;clk=0;cycles=cycles+1;
end end
$display("PASS lc={lc} cycles=%0d outputs=%0d",cycles,outputs);$finish;
end endmodule
'''

def run(cmd,log):
    with log.open('w') as f:r=subprocess.run(list(map(str,cmd)),stdout=f,stderr=subprocess.STDOUT,timeout=1800)
    if r.returncode:raise RuntimeError(f'Failed command; inspect {log}')

def main():
    manifest=json.loads((OUT/'manifest.json').read_text());result=dict(status='running',results=[],source_sha256={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),*IP,*RTL]})
    for lc in (0,1,2):
        d=OUT/f'lc{lc}';d.mkdir(exist_ok=True);tb=d/'tb.sv';tb.write_text(testbench(lc))
        build=Path('/tmp/lc_array_build')/f'lc{lc}';build.parent.mkdir(exist_ok=True)
        print('COMPILE ARRAY',lc,flush=True)
        run(['verilator','--binary','--timing','--top-module','tb','-Wno-fatal','-j','4','--output-split','20000',f'-I{VENDOR}',f'-I{VENDOR}/RISCV','--Mdir',build,*IP,*RTL,tb],d/'compile.log')
        run([build/'Vtb','+vectors='+str(OUT/f'lc{lc}.txt')],d/'sim.log')
        name='lc_fixed' if lc==2 else 'lc' if lc else 'dense';outputs=sum(c[name]['checked_fp32_outputs'] for c in manifest['cases'])
        expected=f"PASS lc={lc} cycles={manifest['trace_cycles'][str(lc)]} outputs={outputs}"
        assert expected in (d/'sim.log').read_text(),expected
        result['results'].append(dict(lc=lc,status='passed',checked_outputs=outputs,trace_cycles=manifest['trace_cycles'][str(lc)]))
        (OUT/'result.json').write_text(json.dumps(result,indent=2)+'\n');print(expected,flush=True)
    result['status']='completed';(OUT/'result.json').write_text(json.dumps(result,indent=2)+'\n')

if __name__=='__main__':main()
