"""Collect exact scientific source versions from immutable releases and receipts."""
import hashlib,json,tarfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'validation/results/lc_20261201'

def main():
    required={};found={};destination=OUT/'sources';destination.mkdir(exist_ok=True)
    for directory in (OUT,OUT/'cloud350/research',OUT/'cloud350/followup13'):
        for p in directory.glob('opt*.json'):
            r=json.loads(p.read_text())
            if r.get('status')!='completed':continue
            for name,digest in r.get('source_sha256',{}).items():
                required.setdefault(digest,dict(paths=set(),records=set()))
                required[digest]['paths'].add(name);required[digest]['records'].add(p.relative_to(ROOT).as_posix())
    def exact(data,origin):
        digest=hashlib.sha256(data).hexdigest()
        if digest not in required:return
        suffix=Path(next(iter(required[digest]['paths']))).suffix
        target=destination/(digest+suffix)
        if target.exists():assert target.read_bytes()==data
        else:target.write_bytes(data)
        found.setdefault(digest,origin)
    def add(data,origin):
        exact(data,origin)
        # Recover a transfer's newline conversion only when its full bytes
        # match the independently recorded SHA256 exactly.
        if b'\r\n' in data:exact(data.replace(b'\r\n',b'\n'),origin+' [LF]')
        else:exact(data.replace(b'\n',b'\r\n'),origin+' [CRLF]')
        if 'PROTOCOL' in origin:
            normalized=data.replace(b'\r\n',b'\n')
            sections=normalized.split(b'\n## ')
            for i in range(1,len(sections)):
                prefix=b'\n## '.join(sections[:i]).rstrip(b'\n')
                for tail in (b'\n',b'\n\n'):
                    candidate=prefix+tail
                    exact(candidate,origin+f' [verified prefix {i}, LF]')
                    exact(candidate.replace(b'\n',b'\r\n'),origin+f' [verified prefix {i}, CRLF]')
    for item in required.values():
        for name in item['paths']:
            p=ROOT/name
            if p.is_file():add(p.read_bytes(),p.relative_to(ROOT).as_posix())
    for p in (ROOT/'.cache/lc-deploy-20261201').glob('source*.tar.gz'):
        with tarfile.open(p,'r:gz') as archive:
            for member in archive:
                if member.isfile() and Path(member.name).suffix in ('.py','.md'):
                    add(archive.extractfile(member).read(),p.name+':'+member.name)
    for directory in (destination,OUT/'cloud350'):
        for pattern in ('*.py','*.md'):
            for p in directory.rglob(pattern):
                if 'cache' in p.relative_to(directory).parts:continue
                add(p.read_bytes(),p.relative_to(ROOT).as_posix())
    records=[]
    for digest,item in sorted(required.items()):
        records.append(dict(sha256=digest,logical_paths=sorted(item['paths']),result_records=sorted(item['records']),
                            recovered_from=found.get(digest),available=digest in found))
    result=dict(status='completed' if len(found)==len(required) else 'partial',required=len(required),available=len(found),records=records)
    (destination/'index.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'required':len(required),'available':len(found),'missing':[r for r in records if not r['available']]}))

if __name__=='__main__':main()
