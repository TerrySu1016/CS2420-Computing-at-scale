"""Freeze the narrowly scoped post-route hold-closure continuation."""
import hashlib,json,tarfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
OUT=Path('C:/Users/86138/AppData/Local/cc-research-cache/buffered-systolic-cloud-20261124')
archive=OUT/'closure.tar.gz'
files=[HERE/n for n in ['run_closure.py','routed_hold.tcl','ROUTED_HOLD_EXTENSION.md','closure_startup.sh']]
manifest={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
with tarfile.open(archive,'x:gz') as t:
    for p in files:t.add(p,arcname=p.name,recursive=False)
receipt=dict(sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),bytes=archive.stat().st_size,source_sha256=manifest)
(OUT/'closure-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps(receipt,indent=2))
