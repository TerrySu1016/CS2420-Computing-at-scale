from pathlib import Path
import subprocess
root=Path(__file__).resolve().parents[1]
base=root/'validation/results/hardware_frontend_v2';out=base/'a1_r128'
text=(out/'tb_gate.sv').read_text().replace('i<300','i<4').replace('@(negedge clk);','@(negedge clk);\n      $display("cycle %0d time %0t",i,$time);')
(out/'tb_debug.sv').write_text(text)
subprocess.run(['iverilog','-g2012','-s','tb','-Ptb.ALPHA=1','-Ptb.ROWS=128','-o',str(out/'debug.vvp'),str(out/'mapped.v'),str(base/'nangate_cells.v'),str(out/'tb_debug.sv')],check=True)
subprocess.run(['timeout','20','vvp','-v',str(out/'debug.vvp')],check=True)
