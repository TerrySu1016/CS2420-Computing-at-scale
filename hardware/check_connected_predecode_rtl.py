"""WSL RTL checks, including unmodified old vectors at CLUSTER=1."""
import json,time
from pathlib import Path
from run_fp_mac import ROOT,VENDOR,IP,run,sha
from row_broadcast_vectors import write_vectors

base=ROOT/'validation/results/connected_predecode_rtl'
if base.exists():raise RuntimeError('Preserve RTL preflight')
base.mkdir()
rtl=ROOT/'hardware/fp16_predecoded_tile.sv';tb=ROOT/'hardware/tb_fp16_predecoded_tile.sv'
paths=[Path(__file__),rtl,tb,ROOT/'hardware/row_broadcast_vectors.py',ROOT/'hardware/aperiodic_ws_vectors.py',
    ROOT/'hardware/ws_tile_vectors.py',ROOT/'hardware/fma_vectors.py',ROOT/'hardware/CONNECTED_PREDECODE_PROTOCOL.md',*IP]
hashes={str(p.relative_to(ROOT)):sha(p) for p in paths}
for p in paths:
    dst=ROOT/'validation/source_snapshots'/(sha(p)+p.suffix)
    if dst.exists():assert dst.read_bytes()==p.read_bytes()
    else:dst.write_bytes(p.read_bytes())
result={'source_sha256':hashes,'records':[],'started_unix':time.time()}
try:
    for alpha in [1,2]:
        for cluster in [1,3,4,8]:
            out=base/f'a{alpha}_k{cluster}';out.mkdir()
            vec=write_vectors(out/'vectors.txt',alpha,cluster)
            run(['iverilog','-g2012','-s','tb',f'-Ptb.ALPHA={alpha}',f'-Ptb.CLUSTER={cluster}',
                '-I',VENDOR,'-I',VENDOR/'RISCV','-o',out/'rtl.vvp',*IP,rtl,tb],out/'compile.log')
            run(['vvp',out/'rtl.vvp','+vectors='+str(out/'vectors.txt')],out/'simulate.log',timeout=1200)
            expected=f"PASS alpha={alpha} cycles={vec['cycles']} outputs={vec['checked_fp32_outputs']} forwarded={vec['checked_forwarded_fp16_words']}"
            assert expected in (out/'simulate.log').read_text()
            rec={'alpha':alpha,'cluster':cluster,'vectors':vec,'vector_sha256':sha(out/'vectors.txt'),'rtl_simulation':'passed'}
            if cluster==1:
                for parent,label in [('ws_tile_v3','periodic'),('aperiodic_ws_gate','nonuniform')]:
                    old=ROOT/f'validation/results/{parent}/a{alpha}'
                    p=json.loads((old/'record.json').read_text());v=p['vectors']
                    run(['vvp',out/'rtl.vvp','+vectors='+str(old/'vectors.txt')],out/f'old_{label}.log',timeout=1200)
                    expected=f"PASS alpha={alpha} cycles={v['cycles']} outputs={v['checked_fp32_outputs']} forwarded={v['checked_forwarded_fp16_words']}"
                    assert expected in (out/f'old_{label}.log').read_text()
                    rec[f'old_{label}_vectors_sha256']=sha(old/'vectors.txt')
            result['records'].append(rec);print('CONNECTED PREDECODE RTL',alpha,cluster,'passed',flush=True)
    result['status']='completed'
except Exception as exc:
    result.update(status='failed',error=repr(exc));raise
finally:
    result['finished_unix']=time.time();(base/'record.json').write_text(json.dumps(result,indent=2)+'\n')
