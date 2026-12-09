"""Content-addressed local source snapshots for this non-Git research workspace."""
import hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def snapshot(paths):
    directory=ROOT/'validation/source_snapshots';directory.mkdir(exist_ok=True)
    result={}
    for path in paths:
        path=Path(path);data=path.read_bytes();digest=hashlib.sha256(data).hexdigest()
        out=directory/(digest+path.suffix)
        if out.exists():assert out.read_bytes()==data
        else:out.write_bytes(data)
        result[str(path.relative_to(ROOT))]=digest
    return result
