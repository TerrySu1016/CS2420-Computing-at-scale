"""Reserve unstarted formats for a CPU shard while local controls finish."""
import json,os,signal,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'validation/results/lc_20261201/column_cost'
parent=Path('/proc/5405');assert b'validation/lc_20261201/parallel_columns.py' in (parent/'cmdline').read_bytes()
active=[]
for p in Path('/proc').iterdir():
    if not p.name.isdigit():continue
    try:command=(p/'cmdline').read_bytes()
    except (FileNotFoundError,PermissionError,ProcessLookupError):continue
    if b'openroad' in command and b'/physical.tcl' in command and b'/column_cost/' in command:
        assert b'r128_f0/' in command or b'r128_f1/' in command,command
        active.append(int(p.name))
assert set(active)=={5329,5413},active
os.kill(5405,signal.SIGSTOP)
state={'status':'reserved_for_cloud_cpu','paused_orchestrators':[5323,5405],
       'active_local_physical_children':active,'cloud_formats':[2,3],'started_unix':time.time(),
       'scope':'Execution-only handoff. Existing physical children are not interrupted; no duplicate physical flow is launched.'}
(OUT/'cloud_handoff.json').write_text(json.dumps(state,indent=2)+'\n');print(json.dumps(state))
