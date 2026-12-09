"""Verify CPU-cloud physical outputs and merge with untouched local controls."""
import hashlib,json,subprocess,tarfile,time,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'validation/results/lc_20261201/column_cost'
STAGE=Path('C:/Users/86138/AppData/Local/Temp/lc-physical-cloud-20261201')
GCLOUD='D:/Start_Up/google-cloud-sdk/bin/gcloud.ps1';BUCKET='gs://fcsn-report-cc-research-20261121/runs/lc-20261201-physical/output/'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    manifest=json.loads((STAGE/'manifest.json').read_text());toolsha=manifest['runtime']['/usr/bin/openroad']
    (OUT/'physical_runtime_manifest.json').write_bytes((STAGE/'manifest.json').read_bytes())
    state=json.loads((OUT/'result.json').read_text());assert state['status']=='running'
    previous=state.get('physical_collection_source_sha256')
    if previous and previous!=sha(Path(__file__)):
        state.setdefault('prior_collection_source_sha256',[]).append(previous)
    state['physical_collection_source_sha256']=sha(Path(__file__))
    amendment=' Pending LC physical flows moved to a finite C3 CPU VM with byte-identical OpenROAD and dynamic libraries, Tcl, netlists, Nangate45 inputs, 10 ns clock and 1742 um floorplan. Two local controls continue untouched.'
    if amendment not in state['execution_amendment']:state['execution_amendment']+=amendment
    def save():
        t=OUT/'cloud_merge.tmp';t.write_text(json.dumps(state,indent=2)+'\n');t.replace(OUT/'result.json')
    deadline=time.monotonic()+14400;save()
    try:
        pending={2,3}
        while pending:
            for fmt in sorted(pending):
                archive=STAGE/f'physical_r128_f{fmt}.tar.gz'
                r=subprocess.run(['powershell','-NoProfile','-File',GCLOUD,'storage','cp',BUCKET+f'r128_f{fmt}.tar.gz',str(archive),'--project=fcsn-report','--quiet'],capture_output=True,timeout=240)
                if r.returncode:continue
                with tarfile.open(archive) as tar:
                    for member in tar:
                        assert member.isfile() and member.name.startswith(f'r128_f{fmt}/') and '..' not in Path(member.name).parts
                        dest=OUT/member.name;data=tar.extractfile(member).read()
                        if dest.name in ('mapped.v','physical.tcl'):assert dest.read_bytes()==data
                        dest.write_bytes(data)
                receipt=json.loads((OUT/f'r128_f{fmt}/physical_receipt.json').read_text())
                assert receipt['status']=='completed' and receipt['openroad_sha256']==toolsha
                assert receipt['input_manifest_sha256']==sha(STAGE/'manifest.json')
                for name,digest in receipt['files'].items():assert sha(OUT/f'r128_f{fmt}'/name)==digest,name
                row=next(r for r in state['results'] if r['rows']==128 and r['format']==fmt)
                row.update(physical=receipt['physical'],physical_host='C3 CPU VM, exact runtime',physical_runtime_manifest_sha256=sha(STAGE/'manifest.json'))
                save();pending.remove(fmt);print('IMPORTED PHYSICAL',fmt,flush=True)
            if pending:
                if time.monotonic()>deadline:raise TimeoutError('CPU cloud physical shard')
                time.sleep(40)
        while True:
            r=subprocess.run(['wsl','-d','Ubuntu','--','python3','/mnt/d/CS2420/Project/validation/lc_20261201/local_physical_state.py'],check=True,capture_output=True,text=True)
            local=json.loads(r.stdout)
            if all(x['finished'] for x in local):break
            if time.monotonic()>deadline:raise TimeoutError('Local physical controls')
            time.sleep(20)
        for r in local:
            assert r['exit_code']==0,r
            d=OUT/f"r128_f{r['format']}";assert (d/'physical.v').exists() and (d/'placed_routed.odb').exists()
            row=next(x for x in state['results'] if x['rows']==128 and x['format']==r['format'])
            row.update(physical=json.loads((d/'physical_metrics.json').read_text()),physical_host='local CPU')
        for row in state['results']:
            assert 'physical' in row
            assert sha(OUT/f"r{row['rows']}_f{row['format']}"/'mapped.v')==row['mapped_sha256']
            if row['rows']==128:assert row['physical']['clock_period_ns']==10 and row['physical']['die_side_um']==1742
        subprocess.run(['wsl','-d','Ubuntu','--','python3','/mnt/d/CS2420/Project/validation/lc_20261201/local_physical_state.py','--finish'],check=True)
        state['status']='completed';print('ALL 12 PHYSICAL CONFIGURATIONS COMPLETED',flush=True)
    except Exception as exc:
        state.update(status='failed',error=repr(exc),traceback=traceback.format_exc());raise
    finally:save()
if __name__=='__main__':main()
