"""WSL-only scratch I/O probe; no circuit, placement or synthesis changes."""
import json,time
from pathlib import Path
root=Path(__file__).resolve().parents[1]
roots=[Path('/tmp/proposalc_io_probe'),Path('/mnt/c/Users/86138/.cache/proposalc/io_probe_20261110')]
rows=[];data=b'x'*16384
for folder in roots:
    folder.mkdir(exist_ok=False)
    start=time.perf_counter()
    for i in range(256):
        p=folder/(str(i)+'.bin');p.write_bytes(data)
        assert p.read_bytes()==data and p.stat().st_size==len(data)
    rows.append({'directory':str(folder),'files':256,'file_bytes':len(data),'seconds':time.perf_counter()-start})
out=root/'validation/results/build_storage_probe.json'
assert not out.exists()
out.write_text(json.dumps({'created_unix':time.time(),'records':rows,'model_or_hardware_results':False},indent=2)+'\n')
print(json.dumps(rows),flush=True)
