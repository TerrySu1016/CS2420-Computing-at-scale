"""Hash each immutable completed payload once before the finite VM shutdown."""
import base64,hashlib,json,time
import google_crc32c
from pathlib import Path
ROOT=Path('/opt/cc-research/lc-20261201-opt350/output')
DEST=ROOT/'payload_manifest.json'
state=json.loads(DEST.read_text()) if DEST.exists() else {'payloads':{}}
while True:
    for folder in ('research','followup13'):
        for p in (ROOT/folder).glob('opt*.json'):
            r=json.loads(p.read_text())
            if 'endpoint_sha256' not in r:continue
            endpoint=ROOT/folder/r['endpoint_file'];key=endpoint.relative_to(ROOT).as_posix()
            if not endpoint.exists():continue
            prior=state['payloads'].get(key,{})
            if prior.get('sha256')==r['endpoint_sha256'] and 'crc32c_base64' in prior:continue
            sha=hashlib.sha256();md5=hashlib.md5();crc=google_crc32c.Checksum()
            with endpoint.open('rb') as f:
                for part in iter(lambda:f.read(4*2**20),b''):sha.update(part);md5.update(part);crc.update(part)
            assert sha.hexdigest()==r['endpoint_sha256'],key
            state['payloads'][key]=dict(sha256=sha.hexdigest(),md5_base64=base64.b64encode(md5.digest()).decode(),crc32c_base64=base64.b64encode(crc.digest()).decode(),bytes=endpoint.stat().st_size,
                record=p.relative_to(ROOT).as_posix())
            print('VERIFIED',key,flush=True)
    state['updated_unix']=time.time()
    tmp=DEST.with_suffix('.tmp');tmp.write_text(json.dumps(state,indent=2)+'\n');tmp.replace(DEST)
    campaign=ROOT/'followup13/campaign.json'
    if campaign.exists() and json.loads(campaign.read_text()).get('status')=='completed':break
    time.sleep(20)
