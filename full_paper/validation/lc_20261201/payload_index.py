"""Link encoded payloads to local/GCS copies with byte-level integrity checks."""
import base64,hashlib,json
import google_crc32c
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'validation/results/lc_20261201'
BUCKET='gs://fcsn-report-cc-research-20261121/runs/'

def read(p):
    data=p.read_bytes()
    return json.loads(data.decode('utf-16' if data[:2] in (b'\xff\xfe',b'\xfe\xff') else 'utf-8-sig'))

def main():
    objects={}
    for p in OUT.glob('*gcs_objects.json'):
        for item in read(p):
            if item.get('type')=='cloud_object':objects[item['url'].split('#')[0]]=item['metadata']
    remote=read(OUT/'cloud350/payload_manifest.json')['payloads'] if (OUT/'cloud350/payload_manifest.json').exists() else {}
    rows=[];seen=set();cache={}
    for directory in (OUT,OUT/'cloud350/research',OUT/'cloud350/followup13'):
        for path in sorted(directory.glob('opt*.json')):
            r=read(path)
            if r.get('status')!='completed' or 'endpoint_sha256' not in r:continue
            digest=r['endpoint_sha256'];key=(path.name,digest)
            if key in seen:continue
            seen.add(key)
            filename=Path(r['endpoint_file']).name;local=OUT/'endpoints'/filename
            item=dict(record=path.relative_to(ROOT).as_posix(),endpoint=filename,sha256=digest,local=None,copies=[])
            expected_md5=None;expected_bytes=None;expected_crc=None
            if local.exists():
                sha=hashlib.sha256();md5=hashlib.md5();crc=google_crc32c.Checksum()
                with local.open('rb') as f:
                    for part in iter(lambda:f.read(4*2**20),b''):sha.update(part);md5.update(part);crc.update(part)
                assert sha.hexdigest()==digest,filename
                expected_md5=base64.b64encode(md5.digest()).decode();expected_bytes=local.stat().st_size
                expected_crc=base64.b64encode(crc.digest()).decode()
                item['local']=local.relative_to(ROOT).as_posix();item['local_sha_verified']=True
            for folder in ('research','followup13'):
                remote_name=folder+'/endpoints/'+filename
                if remote_name in remote:
                    identity=remote[remote_name];assert identity['sha256']==digest
                    if expected_md5:assert expected_md5==identity['md5_base64']
                    expected_md5=identity['md5_base64'];expected_bytes=identity['bytes']
                    expected_crc=identity.get('crc32c_base64',expected_crc)
            for suffix in ('lc-20261201-local/endpoints/','lc-20261201-opt350/output/research/endpoints/','lc-20261201-opt350/output/followup13/endpoints/'):
                uri=BUCKET+suffix+filename
                if uri not in objects:continue
                meta=objects[uri]
                algorithm='md5' if meta.get('md5Hash') else 'crc32c'
                match=meta['md5Hash']==expected_md5 if algorithm=='md5' else bool(expected_crc and meta.get('crc32c')==expected_crc)
                verified=bool(match and int(meta['size'])==expected_bytes)
                if expected_md5 and (algorithm=='md5' or expected_crc):assert verified,uri
                item['copies'].append(dict(uri=uri,generation=meta['generation'],bytes=int(meta['size']),md5_base64=meta.get('md5Hash'),crc32c_base64=meta.get('crc32c'),verification_checksum=algorithm,verified_against_payload=verified))
            item['backed_up']=any(c['verified_against_payload'] for c in item['copies']);rows.append(item)
    payload=dict(status='completed' if rows and all(r['backed_up'] for r in rows) else 'partial',payloads=len(rows),
                 verified_backups=sum(r['backed_up'] for r in rows),records=rows,
                 scope='SHA256 verified locally or by the VM manifest; GCS MD5 (CRC32C for composite objects) and object size must match those exact bytes. Credentials are not included.')
    (OUT/'payload_index.json').write_text(json.dumps(payload,indent=2)+'\n')
    print(json.dumps({k:payload[k] for k in ('status','payloads','verified_backups')}))

if __name__=='__main__':main()
