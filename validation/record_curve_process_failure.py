"""Record the observed empty-log process failure without inventing an exit code."""
import json,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from validation.provenance import snapshot
path=ROOT/'validation/results/phase4_curves.jsonl'
record={'config':{'recipe':'graph_sensitive','rho':.75,'seed':2,'tile_cap':3888},'status':'failed',
        'record_type':'external_process_failure','observed_utc':datetime.now(timezone.utc).isoformat(),
        'error':'Curve-suite parent observed a nonzero child exit. The child log is empty and no Python result was written. Cause unknown.',
        'exit_code':None,'exit_code_note':'The initial suite wrapper did not preserve the numeric child return code.',
        'empty_log':'validation/logs/phase4/graph_sensitive_seed2_rho0.75.log',
        'parent_source_sha256':snapshot([ROOT/'validation/run_phase4_curve_suite.py'])}
assert (ROOT/record['empty_log']).stat().st_size==0
rows=list(map(json.loads,path.read_text().splitlines()))
if not any(r.get('record_type')=='external_process_failure' and r['config']==record['config'] for r in rows):
    with path.open('a') as f:f.write(json.dumps(record)+'\n')
print('Recorded external failure; no inferred technical cause.')
