"""Back up the verified deliverables and verify GCS size/content checksums."""
import base64,hashlib,json,os,subprocess
from datetime import datetime,timezone
from pathlib import Path
import google_crc32c
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'validation/results/lc_20261201'
DEST=ROOT/'output/releases'
STEM='OneShot_LC_Transformer_2026-12-01'
GCLOUD='D:/Start_Up/google-cloud-sdk/bin/gcloud.ps1'
REMOTE='gs://fcsn-report-cc-research-20261121/deliverables/lc-20261201/'

def command(*args):
    # This gcloud version conflicts with custom metadata on composite uploads.
    # Scope the ordinary resumable-upload setting to this subprocess only.
    return subprocess.run(['powershell','-NoProfile','-File',GCLOUD,*args,'--project=fcsn-report','--quiet'],
                          check=True,capture_output=True,text=True,timeout=600,
                          env={**os.environ,'CLOUDSDK_STORAGE_PARALLEL_COMPOSITE_UPLOAD_ENABLED':'false'}).stdout

def main():
    verified=json.loads((DEST/(STEM+'_verification.json')).read_text())
    assert verified['status']=='completed' and verified['headline_replay_identical']
    files=[DEST/(STEM+suffix) for suffix in ('.zip','.json','_verification.json')]
    files += [ROOT/'output/pdf/OneShot_LC_Transformer_Paper_2026-12-01.pdf',OUT/'REPORT.md',OUT/'HARDWARE_REPORT.md',OUT/'completion.json']
    records=[]
    for path in files:
        md5=hashlib.md5();sha=hashlib.sha256();crc=google_crc32c.Checksum()
        with path.open('rb') as f:
            for data in iter(lambda:f.read(4*2**20),b''):
                md5.update(data);sha.update(data);crc.update(data)
        uri=REMOTE+path.name
        command('storage','cp',str(path),uri,'--custom-metadata=sha256='+sha.hexdigest())
        obj=json.loads(command('storage','objects','describe',uri,'--format=json'))
        size=int(obj.get('size',obj.get('size_bytes',-1)))
        assert size==path.stat().st_size,(path,size)
        # gcloud JSON names vary between command versions.
        remote_crc=obj.get('crc32c_hash',obj.get('crc32c'))
        remote_md5=obj.get('md5_hash',obj.get('md5Hash'))
        assert remote_crc==base64.b64encode(crc.digest()).decode(),(path,'CRC32C')
        if remote_md5:assert remote_md5==base64.b64encode(md5.digest()).decode(),(path,'MD5')
        records.append({'path':path.relative_to(ROOT).as_posix(),'gcs_uri':uri,'generation':obj['generation'],
                        'bytes':size,'sha256':sha.hexdigest(),'crc32c':remote_crc,'remote_content_verified':True})
        print('VERIFIED BACKUP',path.name,flush=True)
    receipt={'status':'completed','verified_utc':datetime.now(timezone.utc).isoformat(),'objects':records}
    (DEST/(STEM+'_backup.json')).write_text(json.dumps(receipt,indent=2)+'\n')

if __name__=='__main__':main()
