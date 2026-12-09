"""Inspect/reap only the known, replaced physical-flow orchestrators."""
import argparse,json,os,signal
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--finish',action='store_true');a=p.parse_args()
parents={5323:b'validation/lc_20261201/resume_columns.py',5405:b'validation/lc_20261201/parallel_columns.py'}
for pid,expected in parents.items():
    d=Path('/proc')/str(pid);assert expected in (d/'cmdline').read_bytes()
    assert (d/'stat').read_text().split(') ',1)[1].split()[0] in ('T','t')
states=[]
for fmt,pid in [(0,5329),(1,5413)]:
    d=Path('/proc')/str(pid);parts=(d/'stat').read_text().split(') ',1)[1].split()
    if parts[0]!='Z':assert f'r128_f{fmt}/physical.tcl'.encode() in (d/'cmdline').read_bytes()
    states.append({'format':fmt,'pid':pid,'finished':parts[0]=='Z','exit_code':int(parts[-1]) if parts[0]=='Z' else None})
if a.finish:
    assert all(r['finished'] and r['exit_code']==0 for r in states)
    for pid in reversed(parents):os.kill(pid,signal.SIGKILL)
print(json.dumps(states))
