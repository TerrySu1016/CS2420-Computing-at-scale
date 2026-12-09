"""Pin the author's public HardFloat release for an optional arithmetic anchor."""
import hashlib
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / '.cache/proposalc/hardware/hardfloat'
URL = 'https://www.jhauser.us/arithmetic/HardFloat-1.zip'


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    archive = OUT / 'HardFloat-1.zip'
    manifest = OUT / 'manifest.json'
    if not archive.exists():
        response = requests.get(URL, timeout=60)
        response.raise_for_status()
        archive.write_bytes(response.content)
    sha = hashlib.sha256(archive.read_bytes()).hexdigest()
    if manifest.exists():
        assert json.loads(manifest.read_text())['sha256'] == sha
    with zipfile.ZipFile(archive) as zipped:
        for name in zipped.namelist():
            target = (OUT / name).resolve()
            assert OUT.resolve() in target.parents
        zipped.extractall(OUT)
    if not manifest.exists():
        manifest.write_text(json.dumps({'url': URL, 'sha256': sha, 'bytes': archive.stat().st_size,
                                        'downloaded_utc': datetime.now(timezone.utc).isoformat(),
                                        'identity': 'Author-hosted Berkeley HardFloat Release 1 archive; pinned local bytes.'}, indent=2))
    print(manifest.read_text())


if __name__ == '__main__':
    main()
