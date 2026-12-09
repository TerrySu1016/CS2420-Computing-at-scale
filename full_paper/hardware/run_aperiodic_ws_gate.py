"""WSL: reuse frozen connected-tile binaries with nonuniform input calendars."""
import json,time
from pathlib import Path
from run_fp_mac import ROOT,run,sha
from aperiodic_ws_vectors import write_vectors

def main():
    base=ROOT/'validation/results/aperiodic_ws_gate'
    if base.exists():raise RuntimeError('Preserve nonuniform gate attempt')
    base.mkdir();sources=[Path(__file__),ROOT/'hardware/aperiodic_ws_vectors.py',ROOT/'hardware/APERIODIC_RTL_PROTOCOL.md',
        ROOT/'hardware/ws_tile_vectors.py',ROOT/'hardware/fma_vectors.py',ROOT/'hardware/run_fp_mac.py']
    hashes={str(p.relative_to(ROOT)):sha(p) for p in sources}
    for p in sources:
        dst=ROOT/'validation/source_snapshots'/(sha(p)+p.suffix)
        if dst.exists():assert dst.read_bytes()==p.read_bytes()
        else:dst.write_bytes(p.read_bytes())
    for alpha in [1,2]:
        original=ROOT/f'validation/results/ws_tile_v3/a{alpha}';out=base/f'a{alpha}';out.mkdir()
        while not (original/'record.json').exists():time.sleep(15)
        parent=json.loads((original/'record.json').read_text())
        if parent.get('mapped_simulation')!='passed':raise RuntimeError('Inspect original circuit failure')
        record={'alpha':alpha,'source_sha256':hashes,'parent_record_sha256':sha(original/'record.json'),
            'mapped_netlist_sha256':sha(original/'mapped.v'),'started_unix':time.time()}
        try:
            record['vectors']=write_vectors(out/'vectors.txt',alpha);record['vector_sha256']=sha(out/'vectors.txt')
            v=record['vectors'];expected=f"PASS alpha={alpha} cycles={v['cycles']} outputs={v['checked_fp32_outputs']} forwarded={v['checked_forwarded_fp16_words']}"
            run(['vvp',original/'rtl.vvp','+vectors='+str(out/'vectors.txt')],out/'rtl_sim.log',timeout=1800)
            assert expected in (out/'rtl_sim.log').read_text();record['rtl_simulation']='passed'
            binary=Path(parent['build_directory'])/'Vtb';record['mapped_binary_sha256']=sha(binary)
            run([binary,'+vectors='+str(out/'vectors.txt')],out/'mapped_sim.log',timeout=600)
            assert expected in (out/'mapped_sim.log').read_text();record['mapped_simulation']='passed';record['status']='completed'
        except Exception as exc:
            record.update(status='failed',error=repr(exc));(out/'record.json').write_text(json.dumps(record,indent=2)+'\n');raise
        record['finished_unix']=time.time();(out/'record.json').write_text(json.dumps(record,indent=2)+'\n')
        print('NONUNIFORM WS PASSED',alpha,v['checked_fp32_outputs'],flush=True)

if __name__=='__main__':main()
