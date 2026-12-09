"""Reuse the verified array binaries for the matched-bandwidth vectors."""
import hashlib,json,subprocess,time,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'validation/results/lc_20261201/bandwidth'

def main():
    deadline=time.monotonic()+3600
    while json.loads((OUT.parent/'array_mapped/result.json').read_text())['status']!='completed':
        if time.monotonic()>deadline:raise TimeoutError('Prior array build incomplete')
        time.sleep(10)
    manifest=json.loads((OUT/'manifest.json').read_text());state=dict(status='running',results=[],manifest_sha256=hashlib.sha256((OUT/'manifest.json').read_bytes()).hexdigest())
    def save():(OUT/'result.json').write_text(json.dumps(state,indent=2)+'\n')
    save()
    try:
        for stage,build in [('rtl','/tmp/lc_array_build'),('mapped','/tmp/lc_array_mapped')]:
            for lc in (0,1,2):
                binary=Path(build)/f'lc{lc}/Vtb';name='lc_fixed' if lc==2 else 'lc' if lc else 'dense'
                outputs=sum(c[name]['checked_fp32_outputs'] for c in manifest['cases'])
                expected=f"PASS lc={lc} cycles={manifest['trace_cycles'][str(lc)]} outputs={outputs}"
                with (OUT/f'{stage}_{lc}.log').open('w') as f:
                    subprocess.run([str(binary),'+vectors='+str(OUT/f'lc{lc}.txt')],stdout=f,stderr=subprocess.STDOUT,check=True,timeout=1800)
                assert expected in (OUT/f'{stage}_{lc}.log').read_text()
                state['results'].append(dict(stage=stage,lc=lc,status='passed',checked_outputs=outputs,binary_sha256=hashlib.sha256(binary.read_bytes()).hexdigest()));save();print(stage,expected,flush=True)
        state['status']='completed'
    except Exception as e:state.update(status='failed',error=repr(e),traceback=traceback.format_exc());raise
    finally:save()

if __name__=='__main__':main()
