"""WSL: isolate the failed mapped row-zero valid cone without changing the DUT."""
import hashlib,json,re,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'validation/results/ws_tile_gate_diagnostic'
MAPPED=ROOT/'validation/results/ws_tile_v2/a1/mapped.v'
CELLS=ROOT/'validation/results/hardware_frontend_v2/nangate_cells.v'
TB=ROOT/'validation/results/ws_tile_v2/a1/tb_gate.sv'
VECTORS=ROOT/'validation/results/ws_tile_v2/a1/vectors.txt'

def main():
    BASE.mkdir(exist_ok=False)
    src=MAPPED.read_text()
    blocks=[]
    for name in ['_125529_','_148529_','_242980_']:
        block=re.search(r'^  \w+ '+name+r' \(.*?^  \);',src,re.M|re.S)
        assert block,name
        blocks.append(block.group())
    cone='''module fp16_ws_tile(input clk,rst,config_en,
      input [63:0] config_weights,input [3:0] config_selectors,bottom_valid,
      input [63:0] bottom_words,input [255:0] left_sums,
      output [7:0] right_valid,output [255:0] right_sums,
      output [3:0] top_valid,output [63:0] top_words);
      wire _105887_,_001487_,_122160_;
      wire \\columns[3].rows[0].valid_q ;
      assign right_valid={7'b0,\\columns[3].rows[0].valid_q };
      assign right_sums=0;assign top_valid=0;assign top_words=0;
    '''+'\n'.join(blocks)+'\nendmodule\n'
    (BASE/'valid_cone.v').write_text(cone)
    tb=TB.read_text()
    start=tb.index('        if(right_valid!==')
    end=tb.index('        n=n+1;',start)
    tb=tb[:start]+'''        $display("cycle=%0d rst=%b cfg=%b bv=%h got=%b exp=%b",n,rst,config_en,bottom_valid,right_valid[0],expected_rv[0]);
        if(right_valid[0]!==expected_rv[0]) $fatal(1,"Cone mismatch");
'''+tb[end:]
    (BASE/'tb_cone.sv').write_text(tb)
    commands=[('iverilog_compile',['iverilog','-g2012','-s','tb','-Ptb.ALPHA=1','-o',BASE/'cone.vvp',BASE/'valid_cone.v',CELLS,BASE/'tb_cone.sv']),
              ('iverilog_sim',['vvp',BASE/'cone.vvp','+vectors='+str(VECTORS)]),
              ('verilator_compile',['verilator','--binary','--timing','--top-module','tb','-Wno-fatal','-j','2','-GALPHA=1','--Mdir',BASE/'verilator_obj',BASE/'valid_cone.v',CELLS,BASE/'tb_cone.sv']),
              ('verilator_sim',[BASE/'verilator_obj/Vtb','+vectors='+str(VECTORS)])]
    records=[]
    for name,cmd in commands:
        with (BASE/(name+'.log')).open('w') as f:
            p=subprocess.run(list(map(str,cmd)),stdout=f,stderr=subprocess.STDOUT)
        records.append({'name':name,'exit_code':p.returncode})
        print(name,p.returncode,flush=True)
    paths=[Path(__file__),MAPPED,CELLS,TB,VECTORS,BASE/'valid_cone.v',BASE/'tb_cone.sv']
    (BASE/'record.json').write_text(json.dumps({'time_unix':time.time(),'commands':records,
        'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}},indent=2)+'\n')

if __name__=='__main__':main()
