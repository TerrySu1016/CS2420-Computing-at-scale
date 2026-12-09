"""Archive completed circuit evidence from persistent WSL builds (run in WSL)."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import tarfile

ROOT=Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--result',required=True)
    parser.add_argument('--archive',required=True)
    parser.add_argument('--verify-only',action='store_true')
    args=parser.parse_args()
    result_path=Path(args.result)
    record=json.loads(result_path.read_text())
    assert record['status']=='completed' and len(record['records'])==6
    archive_path=Path(args.archive)
    if args.verify_only:
        manifest=json.loads((result_path.parent/'archive_manifest.json').read_text())
        assert sha(archive_path)==manifest['archive_sha256']
        with tarfile.open(archive_path,'r:gz') as bundle:
            members=bundle.getmembers()
            assert {m.name for m in members}==set(manifest['files'])
            for member in members:
                assert member.isfile()
                content=bundle.extractfile(member).read()
                assert hashlib.sha256(content).hexdigest()==manifest['files'][member.name]['sha256']
        remote=json.loads((result_path.parent/'archive_gcs_object.json').read_text(encoding='utf-8-sig'))
        assert remote['md5_hash']==base64.b64encode(hashlib.md5(archive_path.read_bytes()).digest()).decode()
        assert int(remote['size'])==archive_path.stat().st_size
        verification={'passed':True,'archive_sha256':manifest['archive_sha256'],
                      'members_verified':len(members),'gcs_md5_verified':True,
                      'gcs_generation':remote['generation'],'verifier_sha256':sha(__file__)}
        (result_path.parent/'archive_verification.json').write_text(json.dumps(verification,indent=2)+'\n')
        print(json.dumps(verification))
        return
    if archive_path.exists():raise RuntimeError('Preserve the existing archive')
    files={'result.json':result_path}
    for relative,expected in record['source_sha256'].items():
        path=ROOT/relative
        assert sha(path)==expected,relative
        files['source/'+relative]=path
    for row in record['records']:
        label=f"r{row['rows']}_m{row['mode']}"
        directory=Path(row.get('artifact_directory',str(Path(record['build_directory'])/label)))
        assert row['status']=='completed' and row['rtl_passed'] and row['mapped_passed']
        for name,key in [('mapped.v','mapped_sha256'),('physical.v','physical_netlist_sha256'),
                         ('vectors.txt','vector_sha256'),('mapped_sim.log','mapped_log_sha256')]:
            assert sha(directory/name)==row[key],name
        for name in ('mapped.v','physical.v','vectors.txt','tb.sv','tb_gate.sv','stat.json',
                     'synth.ys','synth.log','rtl_compile.log','rtl_sim.log','mapped_compile.log',
                     'mapped_sim.log','physical.log','physical_metrics.json','constraints.sdc','route.guide'):
            path=directory/name
            assert path.exists(),path
            files[label+'/'+name]=path
        files[label+'/cells.v']=directory.parent/'cells.v'
        flow=directory.parent/f"flow_r{row['rows']}.tcl"
        assert sha(flow)==row['physical_flow_sha256']
        files[label+'/physical_flow.tcl']=flow
    for name in ('rtl_sim.log','mapped_sim.log'):
        for row in record['records']:
            key=f"r{row['rows']}_m{row['mode']}/{name}"
            assert 'PASS cycles=768' in files[key].read_text(),key
    manifest={key:{'sha256':sha(path),'bytes':path.stat().st_size} for key,path in sorted(files.items())}
    with tarfile.open(archive_path,'w:gz',compresslevel=6) as bundle:
        for key,path in sorted(files.items()):bundle.add(path,arcname=key,recursive=False)
    output={'result_sha256':sha(result_path),'archive_name':archive_path.name,
            'archive_sha256':sha(archive_path),'archive_bytes':archive_path.stat().st_size,
            'cases_verified':6,'cycles_per_logic_test':768,'files':manifest,
            'scope':'Source, vectors, RTL/mapped logs, mapped/final netlists and completed physical outputs; no final-netlist simulation or CTS/hold certification.'}
    (result_path.parent/'archive_manifest.json').write_text(json.dumps(output,indent=2)+'\n')
    print(json.dumps({k:v for k,v in output.items() if k!='files'}))


if __name__=='__main__':main()
