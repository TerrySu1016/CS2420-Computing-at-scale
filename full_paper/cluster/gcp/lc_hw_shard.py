"""Two CPU-only 128-row synthesis jobs using identical Ubuntu tool binaries."""
import concurrent.futures,hashlib,json,subprocess,tarfile,time,traceback
from pathlib import Path
BASE=Path('/opt/cc-research/lc-20261201-seed2')
CHROOT=BASE/'hwroot';ROOT=CHROOT/'mnt/d/CS2420/Project'
DATA=ROOT/'validation/results/lc_20261201/column_cost'
OUT=BASE/'output/hardware128';OUT.mkdir(parents=True,exist_ok=True)
TOOLS={'yosys':'88c0a12bb814a1a8716b1ae10b482e35d3005ed558e1f5f626b3dc983ea3abd0',
       'yosys-abc':'001a99fb8648794076dd238e42f3bd8c5112a4b8bd89660883325a7e0d006043'}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def job(fmt):
    d=DATA/f'r128_f{fmt}';start=time.time()
    with (d/'synth.log').open('w') as log:
        subprocess.run(['chroot',str(CHROOT),'/usr/bin/yosys','-s',f'/mnt/d/CS2420/Project/validation/results/lc_20261201/column_cost/r128_f{fmt}/synth.ys'],
                       stdout=log,stderr=subprocess.STDOUT,check=True,timeout=5400)
    receipt=dict(format=fmt,rows=128,status='completed',started_unix=start,finished_unix=time.time(),tool_sha256=TOOLS,
        files={p.name:sha(p) for p in d.iterdir() if p.is_file()})
    (d/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    archive=OUT/f'r128_f{fmt}.tar.gz'
    with tarfile.open(archive,'w:gz') as tar:
        for p in d.iterdir():tar.add(p,arcname=f'r128_f{fmt}/'+p.name,recursive=False)
    subprocess.run(['gcloud','storage','cp',str(archive),'gs://fcsn-report-cc-research-20261121/runs/lc-20261201-seed2/output/hardware128/'+archive.name,'--quiet'],check=True,timeout=300)
    return receipt

def main():
    state={'status':'running','jobs':[],'tool_sha256':TOOLS};(OUT/'status.json').write_text(json.dumps(state,indent=2))
    try:
        for name,digest in TOOLS.items():assert sha(CHROOT/'usr/bin'/name)==digest,name
        manifest=json.loads((ROOT/'hardware_input_manifest.json').read_text())
        for name,digest in manifest['files'].items():assert sha(ROOT/name)==digest,name
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            for result in pool.map(job,(2,3)):
                state['jobs'].append(result);(OUT/'status.json').write_text(json.dumps(state,indent=2))
        state['status']='completed'
    except Exception as e:state.update(status='failed',error=repr(e),traceback=traceback.format_exc());raise
    finally:(OUT/'status.json').write_text(json.dumps(state,indent=2)+'\n')

if __name__=='__main__':main()
