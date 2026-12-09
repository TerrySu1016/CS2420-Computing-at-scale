"""Preserve compact code, traces and results; pretrained tensors remain external."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import zipfile

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'validation/results/systolic_replay_20261122'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--cache',type=Path,required=True)
    args=parser.parse_args()
    files={str(p.relative_to(ROOT)).replace('\\','/'):p for p in OUT.rglob('*')
           if p.is_file() and p.name!='backup-receipt.json'}
    for p in (ROOT/'validation/systolic_replay_20261122').glob('*'):
        if p.is_file():files[p.relative_to(ROOT).as_posix()]=p
    files['hardware/cc_systolic_replay.py']=ROOT/'hardware/cc_systolic_replay.py'
    files['tests/test_cc_systolic_replay.py']=ROOT/'tests/test_cc_systolic_replay.py'
    for name in ['fp16_ws_tile.sv','tb_fp16_ws_tile_explicit.sv']:
        files['hardware/'+name]=ROOT/'hardware'/name
    vendor=ROOT/'.cache/proposalc/hardware/hardfloat/HardFloat-1/source'
    for p in vendor.rglob('*'):
        if p.is_file():files['vendor/hardfloat/'+p.relative_to(vendor).as_posix()]=p
    for p in args.cache.iterdir():
        if p.is_file() and p.suffix in ['.txt','.log','.npz','.json']:
            files['replay/'+p.name]=p
    old=ROOT/'validation/results/vision_cc_20261122'
    for p in old.glob('deit_base_patch16_224-*.json'):
        if p.name.endswith('-work.json') or p.stem.endswith(('cc_wanda_ls','channel_wanda_ls','dense')):
            files['parent/'+p.name]=p
    manifest=dict(created_utc=datetime.now(timezone.utc).isoformat(),
                  scope='Code, raw timing/functional records, actual RTL inputs and expected outputs, logs and full-projection numeric output. Excludes full pretrained checkpoints, calibration covariance tensors and compressed model tensor payloads; see inputs.json for identities and external locations.',
                  members={name:dict(sha256=sha(path.read_bytes()),bytes=path.stat().st_size)
                           for name,path in sorted(files.items())})
    dest=args.cache/'ordinary-cc-systolic-evidence-20261122.zip'
    with zipfile.ZipFile(dest,'w',compression=zipfile.ZIP_DEFLATED) as archive:
        for name,path in sorted(files.items()):archive.write(path,name)
        archive.writestr('EVIDENCE_MANIFEST.json',json.dumps(manifest,indent=2)+'\n')
    with zipfile.ZipFile(dest) as archive:
        assert archive.testzip() is None
        assert set(archive.namelist())==set(files)|{'EVIDENCE_MANIFEST.json'}
        for name,value in manifest['members'].items():
            assert sha(archive.read(name))==value['sha256']
    receipt=dict(status='local_archive_verified',path=str(dest),sha256=sha(dest.read_bytes()),
                 bytes=dest.stat().st_size,members=len(files),
                 destination='gs://fcsn-report-cc-research-20261121/runs/ordinary-cc-systolic-20261122a/compact-evidence.zip')
    (OUT/'backup-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps(receipt,indent=2))


if __name__=='__main__':main()
