"""Index durable encoded endpoints without downloading every model again."""
import base64,concurrent.futures,hashlib,json,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from validation.lc_20261201.backup_release import command
OUT=ROOT/'validation/results/lc_branch_20261201'
PREFIX='gs://fcsn-report-cc-research-20261121/runs/lc-branch-20261201-'


def check(item):
    shard,path,r=item
    uri=PREFIX+shard+'/output/'+r['endpoint_file']
    obj=json.loads(command('storage','objects','describe',uri,'--format=json'))
    size=int(obj.get('size',obj.get('size_bytes',-1)));assert size>0
    row=dict(config=r['config'],result_file=path.relative_to(ROOT).as_posix(),
             gcs_uri=uri,generation=obj['generation'],bytes=size,
             expected_sha256=r['endpoint_sha256'],crc32c=obj.get('crc32c_hash'),
             md5=obj.get('md5_hash'),local_payload_verified=False)
    local=OUT/'endpoints'/Path(r['endpoint_file']).name
    if local.exists():
        digest=hashlib.sha256();md5=hashlib.md5()
        with local.open('rb') as f:
            for b in iter(lambda:f.read(4*2**20),b''):digest.update(b);md5.update(b)
        assert digest.hexdigest()==r['endpoint_sha256']
        assert local.stat().st_size==size
        assert base64.b64encode(md5.digest()).decode()==row['md5']
        row['local_payload_verified']=True
    return row


def main():
    items=[]
    for shard in ('small','large'):
        for path in sorted((OUT/shard).glob('opt*.json')):
            r=json.loads(path.read_text())
            if r.get('status')=='completed':items.append((shard,path,r))
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(check,items))
    result=dict(status='completed' if len(rows)==34 else 'in_progress',
                endpoint_objects=len(rows),total_bytes=sum(r['bytes'] for r in rows),
                local_content_verified=sum(r['local_payload_verified'] for r in rows),
                checked_utc=datetime.now(timezone.utc).isoformat(),records=rows,
                scope='All objects were described in GCS; source SHA256 comes from fit records. '
                      'Locally retained payloads additionally match SHA256, size and remote MD5. '
                      'Other payloads were not redownloaded for an independent SHA256 check.')
    (OUT/'payload_index.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='records'}))


if __name__=='__main__':main()
