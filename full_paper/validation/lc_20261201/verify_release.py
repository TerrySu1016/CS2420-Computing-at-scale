"""Verify a standalone release by unpacking and replaying its saved evidence."""
import hashlib,json,os,subprocess,sys,tempfile,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
ARCHIVE=ROOT/'output/releases/OneShot_LC_Transformer_2026-12-01.zip'

def main():
    receipt=json.loads(ARCHIVE.with_suffix('.json').read_text())
    assert hashlib.sha256(ARCHIVE.read_bytes()).hexdigest()==receipt['sha256']
    target=Path(tempfile.mkdtemp(prefix='lc-release-replay-20261201-'))
    with zipfile.ZipFile(ARCHIVE) as z:
        assert z.testzip() is None
        manifest=json.loads(z.read('LC_RELEASE_MANIFEST.json'))
        for r in manifest['files']:
            relative=Path(r['path'])
            assert not relative.is_absolute() and '..' not in relative.parts
            data=z.read(r['path'])
            assert len(data)==r['bytes'] and hashlib.sha256(data).hexdigest()==r['sha256']
            dest=target/relative;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data)
    steps=['summarize.py','report_extras.py','summarize_axes.py','summarize_tasks.py',
           'hardware_report.py','audit.py','finalize_text.py']
    result={'status':'running','archive_sha256':receipt['sha256'],
            'verified_files':len(manifest['files']),'replay_directory':str(target),'steps':[]}
    final=ARCHIVE.with_name(ARCHIVE.stem+'_verification.json')
    try:
        for name in steps:
            r=subprocess.run([sys.executable,'-B',str(target/'validation/lc_20261201'/name)],
                cwd=target,env={**os.environ,'HF_HUB_OFFLINE':'1','HF_DATASETS_OFFLINE':'1'},
                capture_output=True,text=True,timeout=240)
            row={'script':name,'exit_code':r.returncode,'stdout':r.stdout,'stderr':r.stderr}
            result['steps'].append(row);print(name,r.returncode,flush=True)
            assert r.returncode==0,row
        audit=json.loads((target/'validation/results/lc_20261201/completion.json').read_text())
        assert audit['status']=='completed' and audit['new_quality_endpoints_completed']==72
        original=json.loads((ROOT/'validation/results/lc_20261201/headline_summary.json').read_text())
        replay=json.loads((target/'validation/results/lc_20261201/headline_summary.json').read_text())
        assert original==replay
        result.update(status='completed',headline_replay_identical=True,
            new_quality_endpoints=audit['new_quality_endpoints_completed'])
    except Exception as exc:
        result.update(status='failed',error=repr(exc));raise
    finally:final.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='steps'}))

if __name__=='__main__':main()
