"""Check final buffer-inserted netlists against the existing deletion oracle."""
import hashlib
import json
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from hardware.run_chain_frontend import BUILD,OUT,run,testbench


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    path=OUT/'physical_check.json'
    if path.exists():
        raise RuntimeError('Never overwrite a final-netlist check')
    parent=json.loads((OUT/'result.json').read_text())
    continuation=json.loads((OUT/'continuation.json').read_text())
    entries=[r for r in parent['records'] if r['rows']==16]+continuation['records']
    if len(entries)!=6 or any(r['status']!='completed' for r in entries):
        raise RuntimeError('All six physical designs must finish first')
    evidence={str(p.relative_to(ROOT)):sha(p) for p in (
        Path(__file__),ROOT/'hardware/run_chain_frontend.py',ROOT/'hardware/CHAIN_PHYSICAL_CHECK_EXTENSION.md',
        OUT/'result.json',OUT/'continuation.json',BUILD/'cells.v')}
    record=dict(status='running',source_sha256=evidence,records=[],started_unix=time.time(),
        scope='Final connectivity; zero-delay cell models; no SDF/hold/CTS certificate')
    def save():
        path.write_text(json.dumps(record,indent=2)+'\n')
    save()
    try:
        for original in entries:
            rows,mode=original['rows'],original['mode']
            directory=BUILD/f'r{rows}_m{mode}'
            physical=directory/'physical.v'
            if sha(physical)!=original['physical_netlist_sha256']:
                raise RuntimeError('Final physical netlist changed after measurement')
            tb=directory/'tb_physical.sv'
            tb.write_text(testbench(rows,mode,True))
            entry=dict(rows=rows,mode=mode,status='running',physical_sha256=sha(physical),testbench_sha256=sha(tb))
            record['records'].append(entry)
            save()
            run(['verilator','--binary','--timing','--top-module','tb','-Wno-fatal','-j','2',
                '--output-split','2000','-CFLAGS','-O0','--Mdir',directory/'physical_obj',
                physical,BUILD/'cells.v',tb],directory/'physical_compile.log')
            log=directory/'physical_sim.log'
            run([directory/'physical_obj/Vtb'],log)
            if 'PASS 300 cycles' not in log.read_text():
                raise RuntimeError('Final-netlist simulation did not complete')
            entry.update(status='passed',cycles=300,simulation_log_sha256=sha(log))
            save()
            print('FINAL_NETLIST_PASS',rows,mode,flush=True)
        record['status']='completed'
    except BaseException as error:
        record.update(status='failed',error=repr(error))
        raise
    finally:
        record['finished_unix']=time.time()
        save()


if __name__=='__main__':
    main()
