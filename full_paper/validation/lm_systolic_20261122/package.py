"""Archive compact replay evidence; large endpoints remain in their source run."""
import hashlib
import json
from pathlib import Path
import zipfile

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'validation/results/lm_systolic_20261122'
CACHE=Path('C:/Users/86138/AppData/Local/cc-research-cache/lm-systolic-20261122')


def main():
    assert json.loads((OUT/'status.json').read_text())['status']=='completed'
    archive=CACHE/'opt13b-systolic-evidence-20261122b.zip'
    if archive.exists():
        raise RuntimeError('Never replace an evidence archive')
    files={str(p.relative_to(ROOT)).replace('\\','/'):p for p in OUT.rglob('*') if p.is_file()}
    launch=json.loads((OUT/'launch.json').read_text())
    for name in launch['source_sha256']:
        files[name]=ROOT/name
    for name in ('summarize.py','package.py'):
        files['validation/lm_systolic_20261122/'+name]=Path(__file__).parent/name
    parent=ROOT/'validation/results/gcp_replication_20261121k'
    for name in ('seed-23.json','seed-37.json','summary.json','REPORT.md'):
        files[str((parent/name).relative_to(ROOT)).replace('\\','/')]=parent/name
    rtl=json.loads((OUT/'rtl.json').read_text())
    for record in rtl:
        for name in record['sources']:
            files[name.replace('\\','/')]=ROOT/name
    vendor=ROOT/'.cache/proposalc/hardware/hardfloat/HardFloat-1/source'
    for p in vendor.rglob('*.vi'):
        files[str(p.relative_to(ROOT)).replace('\\','/')]=p
    for pattern in ('a*-vectors.txt','a*-compile.log','a*-simulation.log'):
        for p in CACHE.glob(pattern):
            files['execution/'+p.name]=p
    members={}
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name,path in sorted(files.items()):
            b=path.read_bytes()
            members[name]=dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
            z.writestr(name,b)
        manifest=dict(members=members,
            excluded='Large endpoint tensors; SHA-256 and original private GCS paths are retained.',
            endpoint_source='gs://fcsn-report-cc-research-20261121/runs/cc-replication-20261121k/output/seed-{23,37}/nm_ria_lsa_ls/layer-{0..23}.pt')
        z.writestr('archive-manifest.json',json.dumps(manifest,indent=2)+'\n')
    with zipfile.ZipFile(archive) as z:
        for name,entry in members.items():
            assert hashlib.sha256(z.read(name)).hexdigest()==entry['sha256']
    data=archive.read_bytes()
    receipt=dict(path=str(archive),members=len(members),bytes=len(data),
                 sha256=hashlib.sha256(data).hexdigest(),md5=hashlib.md5(data).hexdigest(),
                 local_verification='all members match manifest')
    (CACHE/'archive-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(receipt,indent=2))


if __name__=='__main__':
    main()
