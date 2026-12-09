"""Archive final evidence and verify the private GCS object's checksum."""
import base64,hashlib,json,subprocess,sys,zipfile
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'validation/results/buffered_systolic_final_20261124'
GCLOUD='D:/Start_Up/google-cloud-sdk/bin/gcloud.cmd'

def digest(p,alg):
    h=hashlib.new(alg)
    with p.open('rb') as f:
        for b in iter(lambda:f.read(2**20),b''):h.update(b)
    return h.digest()

def verify_cloud(receipt,uri):
    archive=Path(receipt['local_archive'])
    assert archive.stat().st_size==receipt['bytes'] and digest(archive,'sha256').hex()==receipt['sha256']
    r=subprocess.run([GCLOUD,'storage','objects','describe',uri,'--project=fcsn-report','--format=json'],capture_output=True,text=True,check=True)
    remote=json.loads(r.stdout);(OUT/'cloud_object.json').write_text(json.dumps(remote,indent=2)+'\n')
    assert int(remote['size'])==receipt['bytes']
    remote_md5=remote.get('md5_hash',remote.get('md5Hash'))
    if remote_md5 is not None:
        assert remote_md5==receipt['md5']
        receipt.update(cloud_md5_verified=True,cloud_checksum_algorithm='MD5')
    else:
        # GCS composite uploads expose CRC32C instead of MD5.
        r=subprocess.run([GCLOUD,'storage','hash',str(archive),'--project=fcsn-report','--format=json'],capture_output=True,text=True,check=True)
        hashes=json.loads(r.stdout);assert len(hashes)==1
        (OUT/'local_storage_hashes.json').write_text(json.dumps(hashes,indent=2)+'\n')
        assert hashes[0]['md5_hash']==receipt['md5']
        crc=hashes[0]['crc32c_hash'];assert crc==remote.get('crc32c_hash',remote.get('crc32c'))
        receipt.update(cloud_md5_verified=False,cloud_crc32c_verified=True,cloud_checksum_algorithm='CRC32C',crc32c=crc,
            verification_note='Composite GCS object has no MD5; independently calculated local CRC32C matches GCS metadata.')
    with zipfile.ZipFile(archive) as z:
        receipt['archived_backup_script_sha256']=json.loads(z.read('archive_manifest.json'))['validation/buffered_systolic_20261124/backup.py']
    receipt.update(gcs_uri=uri,gcs_generation=remote['generation'],cloud_checksum_verified=True,
        verification_script_sha256=digest(Path(__file__),'sha256').hex(),verified_utc=datetime.now(timezone.utc).isoformat())
    (OUT/'backup_receipt.json').write_text(json.dumps(receipt,indent=2)+'\n');print('BACKUP VERIFIED',uri,flush=True)

def main():
    if json.loads((OUT/'status.json').read_text())['status']!='completed':raise RuntimeError('Only archive completed results')
    uri='gs://fcsn-report-cc-research-20261121/runs/buffered-systolic-20261124/evidence.zip'
    if sys.argv[1:]==['--verify-existing']:
        verify_cloud(json.loads((OUT/'local_archive.json').read_text()),uri)
        return
    assert not sys.argv[1:],sys.argv[1:]
    cache=Path('C:/Users/86138/AppData/Local/cc-research-cache/buffered-systolic-20261124');cache.mkdir(parents=True,exist_ok=True)
    archive=cache/'evidence.zip'
    if archive.exists():raise RuntimeError('Preserve existing archive; do not overwrite')
    paths=[p for p in OUT.rglob('*') if p.is_file()]
    for name in ['buffered_systolic_smoke_20261124','buffered_systolic_smoke_run_20261124','buffered_systolic_smoke_run2_20261124','buffered_systolic_20261124','buffered_systolic_physical_20261124','buffered_systolic_physical2_20261124']:
        paths.extend(p for p in (ROOT/'validation/results'/name).rglob('*') if p.is_file() and p.suffix in ('.json','.log','.txt','.sv','.v','.py','.tcl','.md','.ys'))
    paths.extend(p for p in (ROOT/'validation/buffered_systolic_20261124').iterdir() if p.is_file())
    manifest={p.relative_to(ROOT).as_posix():digest(p,'sha256').hex() for p in sorted(set(paths))}
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name in manifest:z.write(ROOT/name,name)
        z.writestr('archive_manifest.json',json.dumps(manifest,indent=2)+'\n')
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for name,h in manifest.items():assert hashlib.sha256(z.read(name)).hexdigest()==h
    receipt=dict(created_utc=datetime.now(timezone.utc).isoformat(),members=len(manifest),local_archive=str(archive),
                 bytes=archive.stat().st_size,sha256=digest(archive,'sha256').hex(),md5=base64.b64encode(digest(archive,'md5')).decode())
    (OUT/'local_archive.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print('ARCHIVE',receipt,flush=True)
    subprocess.run([GCLOUD,'storage','cp',str(archive),uri,'--project=fcsn-report','--quiet'],check=True)
    verify_cloud(receipt,uri)

if __name__=='__main__':main()
