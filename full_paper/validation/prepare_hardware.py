"""Fetch the officially linked OpenROAD binary with upstream digest verification."""
import base64,hashlib,json
from pathlib import Path
import requests
ROOT=Path(__file__).resolve().parents[1]
CACHE=ROOT/'.cache/proposalc/hardware';CACHE.mkdir(parents=True,exist_ok=True)
VERSION='26Q2-1164-g08f67ee5ec'
NAME='openroad_26Q2-1164-g08f67ee5ec_amd64-ubuntu-24.04.deb'
URL=f'https://vaultlink.precisioninno.com/api/releases/{VERSION}/{NAME}/download'
path=CACHE/NAME
if not path.exists():
    r=requests.get(URL,stream=True,timeout=(20,90));r.raise_for_status()
    with path.open('wb') as f:
        for chunk in r.iter_content(1024*1024):f.write(chunk)
raw=path.read_bytes()
assert len(raw)==63800256 and base64.b64encode(hashlib.md5(raw).digest()).decode()=='+1hKUJeH+uFmJ24UjnUk3g=='
manifest={'openroad':{'version':VERSION,'url':URL,'path':str(path.relative_to(ROOT)),'sha256':hashlib.sha256(raw).hexdigest(),
                     'upstream_md5_verified':True,'bytes':len(raw)}}
(CACHE/'binary_manifest.json').write_text(json.dumps(manifest,indent=2))
print(json.dumps(manifest,indent=2))
