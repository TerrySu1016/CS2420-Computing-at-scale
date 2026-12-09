"""Independent checksums and loss replay in a fresh directory."""
import hashlib,json,math,os,subprocess,sys,tempfile,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
STEM='LC_Branch_Replication_2026-12-01'


def main():
    archive=ROOT/'output/releases'/(STEM+'.zip');receipt=json.loads(archive.with_suffix('.json').read_text())
    assert hashlib.sha256(archive.read_bytes()).hexdigest()==receipt['sha256']
    scratch=Path(tempfile.mkdtemp(prefix='lc-branch-release-',dir=os.environ['TEMP']))
    with zipfile.ZipFile(archive) as z:
        for n in z.namelist():assert not Path(n).is_absolute() and '..' not in Path(n).parts
        z.extractall(scratch)
    manifest=json.loads((scratch/'BRANCH_RELEASE_MANIFEST.json').read_text())
    for r in manifest['files']:
        p=scratch/r['path'];assert p.stat().st_size==r['bytes'] and hashlib.sha256(p.read_bytes()).hexdigest()==r['sha256']
    out=scratch/'validation/results/lc_branch_20261201';records=[];nll_checks=0
    for shard in ('small','large'):
        for p in (out/shard).glob('opt*.json'):
            r=json.loads(p.read_text());assert r['status']=='completed';records.append(r)
            for name in ('validation','c4_heldout','original_dense_validation','original_dense_c4_heldout'):
                losses=r[name]['window_nll'];value=math.exp(math.fsum(losses)/len(losses))
                assert abs(value/r[name]['ppl']-1)<1e-12;nll_checks+=1
    assert len(records)==34 and nll_checks==136
    before=json.loads((out/'summary.json').read_text())['main75']
    validations=[]
    for name in ('summarize.py','summarize_tasks.py','audit.py'):
        with (scratch/(name+'.log')).open('w') as log:
            result=subprocess.run([sys.executable,str(scratch/'validation/lc_branch_20261201'/name)],cwd=scratch,
                stdout=log,stderr=subprocess.STDOUT,timeout=180)
        assert result.returncode==0,(name,scratch)
        validations.append({'step':name,'status':'passed'})
    assert json.loads((out/'summary.json').read_text())['main75']==before
    result=dict(status='completed',archive_sha256=receipt['sha256'],verified_files=len(manifest['files']),
                independent_ppl_replays=nll_checks,headline_replay_identical=True,validations=validations,
                scope='Fresh archive extraction and raw-data replay; not new model inference or new physical synthesis.')
    (ROOT/'output/releases'/(STEM+'_verification.json')).write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))


if __name__=='__main__':main()
