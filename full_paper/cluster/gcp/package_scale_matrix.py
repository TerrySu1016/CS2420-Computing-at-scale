"""Prepare immutable new-model source without starting or billing a GPU."""
import argparse,hashlib,json,tarfile
from pathlib import Path


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=False)
    root=Path(__file__).resolve().parents[2]
    files=set()
    for folder,patterns in [('ccpack',('*.py',)),('validation/cluster_scale',('*.py','*.json'))]:
        for pattern in patterns:files.update((root/folder).glob(pattern))
    files.update(root/n for n in ['cluster/gcp/scale_matrix.py','cluster/gcp/scale_matrix_methods.py',
        'cluster/gcp/scale_matrix_startup.sh','tests/test_scale_matrix_methods.py',
        'validation/scale_systolic_20261123/PROTOCOL.md','validation/assets_manifest.json','requirements-validation.txt'])
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    manifest=dict(stage='prepared, not executed',files={p.relative_to(root).as_posix():sha(p) for p in sorted(files)},
                  planned_models=[3,7],gradient_updates=0,maximum_concurrent_gpus=2,
                  max_instance_hours=8,preflight_required=True)
    meta=a.output/'deployment_source.json';meta.write_text(json.dumps(manifest,indent=2)+'\n')
    archive=a.output/'source.tar.gz'
    with tarfile.open(archive,'w:gz') as t:
        for path in sorted(files):t.add(path,arcname=path.relative_to(root).as_posix(),recursive=False)
        t.add(meta,arcname='deployment_source.json',recursive=False)
    with tarfile.open(archive) as t:
        for name,h in manifest['files'].items():assert hashlib.sha256(t.extractfile(name).read()).hexdigest()==h
    result=dict(status='prepared_not_launched',source_sha256=sha(archive),source_files=len(files),
                source_bytes=archive.stat().st_size,authentication_required=True)
    (a.output/'release.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
