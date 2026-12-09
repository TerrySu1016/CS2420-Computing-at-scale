"""Snapshot second-worker execution receipts, without payloads or caches."""
import hashlib,io,json,subprocess,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'validation/results/lc_20261201/cloud_seed2'
remote=r'''
import io,sys,zipfile
from pathlib import Path
root=Path('/opt/cc-research/lc-20261201-seed2/output')
buf=io.BytesIO()
with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
 for p in root.rglob('*'):
  if not p.is_file() or {'cache','endpoints'}&set(p.relative_to(root).parts):continue
  if p.suffix in ('.json','.log','.py','.txt'):z.writestr(p.relative_to(root).as_posix(),p.read_bytes())
sys.stdout.buffer.write(buf.getvalue())
'''
r=subprocess.run(['C:/Windows/System32/OpenSSH/ssh.exe','-i',str(ROOT/'.cache/lc-deploy-20261201/ssh/worker_ed25519'),
    '-o','BatchMode=yes','-o','ConnectTimeout=10','cclc@34.56.41.226','sudo python3 -'],input=remote.encode(),capture_output=True,timeout=60)
assert r.returncode==0,r.stderr.decode(errors='replace')
OUT.mkdir(exist_ok=True)
with zipfile.ZipFile(io.BytesIO(r.stdout)) as z:
    assert z.testzip() is None;manifest={}
    for name in z.namelist():
        assert not Path(name).is_absolute() and '..' not in Path(name).parts
        data=z.read(name);manifest[name]=hashlib.sha256(data).hexdigest()
        p=OUT/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
(OUT/'snapshot_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({'files':len(manifest),'snapshot_sha256':hashlib.sha256(r.stdout).hexdigest()}))
