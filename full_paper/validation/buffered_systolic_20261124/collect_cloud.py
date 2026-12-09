"""Collect only a completed, finally backed-up cloud hardware result."""
import base64,hashlib,json,subprocess
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
GCLOUD='D:/Start_Up/google-cloud-sdk/bin/gcloud.cmd'
URI='gs://fcsn-report-cc-research-20261121/runs/buffered-systolic-cloud-20261124/closure/output'
OUT=ROOT/'validation/results/buffered_systolic_final_20261124'

def call(*args):
    return subprocess.run([GCLOUD,*args,'--project=fcsn-report'],capture_output=True,text=True,check=True).stdout
def digest(p,alg):
    h=hashlib.new(alg)
    with p.open('rb') as f:
        for b in iter(lambda:f.read(2**20),b''):h.update(b)
    return h.digest()

def main():
    backup=json.loads(call('storage','cat',URI+'/backup-status.json'))
    status=json.loads(call('storage','cat',URI+'/result/status.json'))
    assert backup['final_backup_exit_code']==0 and status['status']=='completed',(backup,status)
    OUT.mkdir(parents=True,exist_ok=False)
    subprocess.run([GCLOUD,'storage','rsync',URI+'/result',str(OUT),'--recursive','--project=fcsn-report','--quiet'],check=True)
    for name in ['backup-status.json','bootstrap-status.json','research.log','bootstrap.log']:
        (OUT/name).write_text(call('storage','cat',URI+'/'+name),encoding='utf-8')
    listing=json.loads(call('storage','ls','--json',URI+'/result/**'))
    prefix='runs/buffered-systolic-cloud-20261124/closure/output/result/';verified=[]
    for obj in listing:
        if obj.get('type')!='cloud_object':continue
        m=obj['metadata'];name=m['name'];assert name.startswith(prefix)
        rel=name[len(prefix):];p=OUT/rel
        assert p.is_file() and p.stat().st_size==int(m['size']),rel
        if 'md5Hash' in m:assert base64.b64encode(digest(p,'md5')).decode()==m['md5Hash'],rel
        verified.append(dict(path=rel,bytes=p.stat().st_size,sha256=digest(p,'sha256').hex(),gcs_generation=m['generation'],
                             gcs_md5=m.get('md5Hash'),gcs_crc32c=m.get('crc32c'),md5_independently_verified='md5Hash' in m))
    for cc in (0,1):
        rec=json.loads((OUT/f'cc{cc}/record.json').read_text())
        assert rec['mapped_simulation']=='passed'
        assert rec['post_physical_simulation']=='passed'
        assert digest(OUT/f'cc{cc}/mapped.v','sha256').hex()==rec['mapped_sha256']
        assert digest(OUT/f'cc{cc}/physical.v','sha256').hex()==rec['physical_netlist_sha256']
        for name in ['placed_routed.odb','physical.v','constraints.sdc','route.guide','physical_metrics.json','gate_sim.log']:
            assert (OUT/f'cc{cc}'/name).is_file(),(cc,name)
    assert digest(OUT/'cycles.json','sha256').hex()==status['cycles_sha256']
    receipt=dict(collected_utc=datetime.now(timezone.utc).isoformat(),source_gcs=URI,final_backup_verified=True,objects=verified)
    (OUT/'collection.json').write_text(json.dumps(receipt,indent=2)+'\n')
    (OUT/'cloud_inventory.json').write_text(json.dumps(listing,indent=2)+'\n')
    print(json.dumps(dict(objects=len(verified),md5_checked=sum(x['md5_independently_verified'] for x in verified),
                         bytes=sum(x['bytes'] for x in verified)),indent=2))

if __name__=='__main__':main()
