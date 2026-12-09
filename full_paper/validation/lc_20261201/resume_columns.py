"""Finish the unchanged physical flow after verified parallel synthesis."""
import hashlib,json,math,os,subprocess,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'validation/results/lc_20261201/column_cost'
TOOLS={'yosys':'88c0a12bb814a1a8716b1ae10b482e35d3005ed558e1f5f626b3dc983ea3abd0','yosys-abc':'001a99fb8648794076dd238e42f3bd8c5112a4b8bd89660883325a7e0d006043'}

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    state=json.loads((OUT/'result.json').read_text());assert state['status']=='running'
    state['resume_execution_source_sha256']=sha(Path(__file__))
    state['execution_amendment']='128-row dense/CC synthesis local; fixed/shared LC synthesis on cloud CPUs with SHA-identical Yosys and ABC binaries. All physical flows local and identical.'
    def save():
        p=OUT/'result.tmp';p.write_text(json.dumps(state,indent=2)+'\n');p.replace(OUT/'result.json')
    try:
        for name,digest in TOOLS.items():assert sha(Path('/usr/bin')/name)==digest
        inputs=json.loads((OUT/'parallel_input_manifest.json').read_text())
        for name,digest in inputs['files'].items():assert sha(ROOT/name)==digest,name
        state['parallel_input_manifest_sha256']=sha(OUT/'parallel_input_manifest.json')
        for fmt in (0,1,2,3):
            d=OUT/f'r128_f{fmt}'
            if fmt in (2,3):
                receipt=json.loads((d/'receipt.json').read_text());assert receipt['tool_sha256']==TOOLS
                for name,digest in receipt['files'].items():assert sha(d/name)==digest,name
            if not any(r['rows']==128 and r['format']==fmt for r in state['results']):
                state['results'].append(dict(rows=128,format=fmt,synthesis=json.loads((d/'stat.json').read_text())['modules']['\\cc_lc_column'],
                    mapped_sha256=sha(d/'mapped.v'),synthesis_host='cloud CPU' if fmt in (2,3) else 'local CPU',tool_sha256=TOOLS))
        rows=[r for r in state['results'] if r['rows']==128]
        side=math.ceil(math.sqrt(max(r['synthesis']['area'] for r in rows)/.25))+10;save()
        for row in rows:
            if 'physical' in row:continue
            d=OUT/f"r128_f{row['format']}";print('PHYSICAL 128',row['format'],side,flush=True)
            flow=(ROOT/'hardware/frontend_flow.tcl').read_text().replace('set root [file normalize [file join [file dirname [info script]] ..]]',f'set root {ROOT}').replace('link_design cc_frontend','link_design cc_lc_column').replace('-period 5.0','-period 10.0').replace('clock_period_ns\\\":5.0','clock_period_ns\\\":10.0')
            (d/'physical.tcl').write_text(flow)
            with (d/'physical.log').open('w') as log:
                subprocess.run(['openroad','-exit',str(d/'physical.tcl')],env={**os.environ,'CC_HW_OUT':str(d),'CC_HW_SIDE':str(side)},stdout=log,stderr=subprocess.STDOUT,check=True,timeout=5400)
            row['physical']=json.loads((d/'physical_metrics.json').read_text());save()
        assert len(state['results'])==12 and all('physical' in r for r in state['results'])
        state['status']='completed'
    except Exception as e:state.update(status='failed',error=repr(e),traceback=traceback.format_exc());raise
    finally:save()

if __name__=='__main__':main()
