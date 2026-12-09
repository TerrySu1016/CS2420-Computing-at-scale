"""Exact-runtime CPU-only physical shard with finite lifetime and GCS receipts."""
import concurrent.futures,hashlib,json,os,subprocess,tarfile,time,traceback,urllib.request
from pathlib import Path
BASE=Path('/opt/lc-physical');ENVROOT=BASE/'runtime';ROOT=ENVROOT/'mnt/d/CS2420/Project'
BUCKET='fcsn-report-cc-research-20261121';PREFIX='inputs/lc-20261201/physical-cpu/'
RESULT='runs/lc-20261201-physical/output/';OUT=BASE/'output';OUT.mkdir(parents=True,exist_ok=True)
def token():
    req=urllib.request.Request('http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token',headers={'Metadata-Flavor':'Google'})
    return json.load(urllib.request.urlopen(req,timeout=15))['access_token']
def get(name,dest):
    req=urllib.request.Request('https://storage.googleapis.com/'+BUCKET+'/'+PREFIX+name,headers={'Authorization':'Bearer '+token()})
    with urllib.request.urlopen(req,timeout=180) as src,dest.open('wb') as f:
        while b:=src.read(4*2**20):f.write(b)
def put(name,data):
    from urllib.parse import quote
    url='https://storage.googleapis.com/upload/storage/v1/b/'+BUCKET+'/o?uploadType=media&name='+quote(RESULT+name,safe='')
    req=urllib.request.Request(url,data=data,method='POST',headers={'Authorization':'Bearer '+token(),'Content-Type':'application/octet-stream'})
    with urllib.request.urlopen(req,timeout=240) as r:return json.load(r)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    state={'status':'preparing','started_unix':time.time(),'jobs':[]}
    def save():
        data=(json.dumps(state,indent=2)+'\n').encode();(OUT/'status.json').write_bytes(data);put('status.json',data)
    try:
        save();get('manifest.json',BASE/'manifest.json');manifest=json.loads((BASE/'manifest.json').read_text())
        for name,r in manifest['archives'].items():
            get(name,BASE/name);assert sha(BASE/name)==r['sha256']
            with tarfile.open(BASE/name) as tar:
                for m in tar:
                    assert m.isfile() and not Path(m.name).is_absolute() and '..' not in Path(m.name).parts
                    p=ENVROOT/m.name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(tar.extractfile(m).read());p.chmod(m.mode)
        for group in ('runtime','inputs'):
            for name,digest in manifest[group].items():assert sha(ENVROOT/name.lstrip('/'))==digest,name
        for name in ('tmp','root','proc'): (ENVROOT/name).mkdir(exist_ok=True)
        (ENVROOT/'tmp').chmod(0o1777)
        subprocess.run(['mount','-t','proc','proc',str(ENVROOT/'proc')],check=True)
        state.update(status='running',openroad_sha256=manifest['runtime']['/usr/bin/openroad'],input_manifest_sha256=sha(BASE/'manifest.json'));save()
        def job(fmt):
            d=ROOT/f'validation/results/lc_20261201/column_cost/r128_f{fmt}';start=time.time()
            relative='/mnt/d/CS2420/Project/validation/results/lc_20261201/column_cost/r128_f'+str(fmt)
            with (d/'physical.log').open('w') as log:
                subprocess.run(['chroot',str(ENVROOT),'/usr/bin/openroad','-exit',relative+'/physical.tcl'],
                    env={**os.environ,'HOME':'/root','CC_HW_OUT':relative,'CC_HW_SIDE':'1742'},
                    stdout=log,stderr=subprocess.STDOUT,check=True,timeout=6600)
            metrics=json.loads((d/'physical_metrics.json').read_text());assert metrics['clock_period_ns']==10.0 and metrics['die_side_um']==1742
            files=[p for p in d.iterdir() if p.is_file() and p.suffix in ('.v','.log','.tcl','.sdc','.json')]
            receipt={'format':fmt,'status':'completed','started_unix':start,'finished_unix':time.time(),'openroad_sha256':state['openroad_sha256'],
                'input_manifest_sha256':state['input_manifest_sha256'],'files':{p.name:sha(p) for p in files},'physical':metrics}
            (d/'physical_receipt.json').write_text(json.dumps(receipt,indent=2)+'\n');files.append(d/'physical_receipt.json')
            archive=OUT/f'r128_f{fmt}.tar.gz'
            with tarfile.open(archive,'w:gz') as tar:
                for p in files:tar.add(p,arcname=f'r128_f{fmt}/'+p.name,recursive=False)
            uploaded=put(archive.name,archive.read_bytes());receipt['archive_generation']=uploaded['generation'];return receipt
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            for receipt in pool.map(job,(2,3)):state['jobs'].append(receipt);save()
        state['status']='completed';save()
    except Exception as exc:
        state.update(status='failed',error=repr(exc),traceback=traceback.format_exc());save();raise
    finally:
        state['finished_unix']=time.time();save()
        subprocess.run(['systemctl','poweroff'])
if __name__=='__main__':main()
