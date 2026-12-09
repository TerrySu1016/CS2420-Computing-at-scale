"""Atomic SSH result snapshot, avoiding races with mutable GCS generations."""
import hashlib,io,json,subprocess,sys,zipfile
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'validation/results/lc_20261201'
remote=r'''
import hashlib,io,json,sys,zipfile
from pathlib import Path
root=Path('/opt/cc-research/lc-20261201-opt350/output')
buf=io.BytesIO();index={}
with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
 for p in sorted(root.rglob('*')):
  if not p.is_file() or 'cache' in p.relative_to(root).parts or 'endpoints' in p.relative_to(root).parts:continue
  if p.suffix not in ('.json','.md','.py','.txt','.log'):continue
  try:data=p.read_bytes()
  except FileNotFoundError:continue
  name=p.relative_to(root).as_posix();index[name]=hashlib.sha256(data).hexdigest();z.writestr(name,data)
 z.writestr('transport_manifest.json',json.dumps(index,indent=2))
sys.stdout.buffer.write(buf.getvalue())
'''
cmd=['C:/Windows/System32/OpenSSH/ssh.exe','-i',str(ROOT/'.cache/lc-deploy-20261201/ssh/worker_ed25519'),
     '-o','StrictHostKeyChecking=accept-new','-o','BatchMode=yes','-o','ConnectTimeout=15',
     'cclc@136.71.3.211','sudo python3 -']
r=subprocess.run(cmd,input=remote.encode(),stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=90)
if r.returncode:raise RuntimeError(r.stderr.decode(errors='replace'))
snapshot=OUT/'transport';snapshot.mkdir(exist_ok=True)
stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
archive=snapshot/f'{stamp}.zip';archive.write_bytes(r.stdout)
dest=OUT/'cloud350';dest.mkdir(exist_ok=True)
with zipfile.ZipFile(io.BytesIO(r.stdout)) as z:
    assert z.testzip() is None
    index=json.loads(z.read('transport_manifest.json'))
    for name,digest in index.items():
        assert not Path(name).is_absolute() and '..' not in Path(name).parts
        data=z.read(name);assert hashlib.sha256(data).hexdigest()==digest
        target=dest/name;target.parent.mkdir(parents=True,exist_ok=True)
        temp=target.with_suffix(target.suffix+'.download');temp.write_bytes(data);temp.replace(target)
    (dest/'transport_manifest.json').write_text(json.dumps(index,indent=2))
print(json.dumps(dict(files=len(index),archive=archive.name,bytes=len(r.stdout),sha256=hashlib.sha256(r.stdout).hexdigest())))
