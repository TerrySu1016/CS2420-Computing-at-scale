"""Back up verified branch deliverables with content-checksum receipts."""
import base64,hashlib,json,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import google_crc32c
from validation.lc_20261201.backup_release import command
OUT=ROOT/'validation/results/lc_branch_20261201';RELEASE=ROOT/'output/releases'
STEM='LC_Branch_Replication_2026-12-01'
REMOTE='gs://fcsn-report-cc-research-20261121/deliverables/lc-branch-20261201/'


def main():
    verified=json.loads((RELEASE/(STEM+'_verification.json')).read_text());assert verified['status']=='completed'
    assert json.loads((OUT/'payload_index.json').read_text())['status']=='completed'
    paths=[RELEASE/(STEM+s) for s in ('.zip','.json','_verification.json')]
    paths += [ROOT/'output/pdf/OneShot_LC_Transformer_Paper_Branch_2026-12-01.pdf']
    paths += [OUT/n for n in ('REPORT.md','endpoints.csv','summary.json','completion.json','payload_index.json')]
    records=[]
    for p in paths:
        h=hashlib.sha256();md5=hashlib.md5();crc=google_crc32c.Checksum()
        with p.open('rb') as f:
            for b in iter(lambda:f.read(4*2**20),b''):h.update(b);md5.update(b);crc.update(b)
        uri=REMOTE+p.name
        command('storage','cp',str(p),uri,'--custom-metadata=sha256='+h.hexdigest())
        obj=json.loads(command('storage','objects','describe',uri,'--format=json'))
        assert int(obj.get('size',obj.get('size_bytes',-1)))==p.stat().st_size
        assert obj.get('crc32c_hash',obj.get('crc32c'))==base64.b64encode(crc.digest()).decode()
        remote_md5=obj.get('md5_hash',obj.get('md5Hash'))
        if remote_md5:assert remote_md5==base64.b64encode(md5.digest()).decode()
        records.append(dict(path=p.relative_to(ROOT).as_posix(),gcs_uri=uri,sha256=h.hexdigest(),
                            bytes=p.stat().st_size,generation=obj['generation'],remote_content_verified=True))
        print('BACKUP VERIFIED',p.name,flush=True)
    (RELEASE/(STEM+'_backup.json')).write_text(json.dumps(dict(status='completed',objects=records,
        verified_utc=datetime.now(timezone.utc).isoformat()),indent=2)+'\n')


if __name__=='__main__':main()
