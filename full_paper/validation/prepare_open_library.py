"""Pinned open Nangate45 platform files, including license and source hashes."""
import hashlib,json
from pathlib import Path
import requests
ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT/'.cache/proposalc/hardware/nangate45';DEST.mkdir(parents=True,exist_ok=True)
REV='9ca2a9e76b5608f71dd04db8c72ad92f54bdd132'
BASE=f'https://raw.githubusercontent.com/The-OpenROAD-Project/OpenROAD-flow-scripts/{REV}/flow/platforms/nangate45/'
files=['LICENSE','README.md','config.mk','setRC.tcl','make_tracks.tcl','fastroute.tcl','lef/NangateOpenCellLibrary.tech.lef','lef/NangateOpenCellLibrary.macro.mod.lef','lib/NangateOpenCellLibrary_typical.lib']
records=[]
for name in files:
    p=DEST/name;p.parent.mkdir(parents=True,exist_ok=True)
    if not p.exists():
        r=requests.get(BASE+name,timeout=40);r.raise_for_status();p.write_bytes(r.content)
    records.append({'name':name,'url':BASE+name,'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
out={'repository':'The-OpenROAD-Project/OpenROAD-flow-scripts','revision':REV,'platform':'nangate45',
     'claim':'Open predictive library, not a fabricated chip or foundry signoff result. Typical corner only.', 'files':records}
(DEST/'manifest.json').write_text(json.dumps(out,indent=2));print(json.dumps({'revision':REV,'files':len(records)}))
