"""Verify historical inputs and cached pinned upstream files without network calls."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
HISTORICAL={
    'cc_prelim.py':'37fe168af751bb12c18465750d416ebbc0c30f4030f47e89054d8131576eccfc',
    'train_char_transformer.py':'321150b4f05b647ddf50b4c10351e03f2fec56d624bf34fbfdc933eab489d4f5',
    'cc_results.jsonl':'4e32cf35fdd342aac7ee0a667c8639f66b0b881599986f73b517f31ce159154f',
}


def digest(path):
    result=hashlib.sha256()
    with path.open('rb') as stream:
        while chunk:=stream.read(4*1024*1024):result.update(chunk)
    return result.hexdigest()


def main():
    records=[]
    for name,expected in HISTORICAL.items():
        actual=digest(ROOT/name)
        records.append({'path':name,'category':'historical_input','sha256':actual,'matches':actual==expected})
    seen=set()
    for name in ['assets_manifest.json','slice_assets_manifest.json','vision_assets_manifest.json']:
        manifest=json.loads((ROOT/'validation'/name).read_text(encoding='utf-8'))
        for entry in manifest['files']:
            key=(entry['path'],entry['sha256'])
            if key in seen:continue
            seen.add(key)
            actual=digest(ROOT/entry['path'])
            records.append({'path':entry['path'],'category':'pinned_asset','sha256':actual,'matches':actual==entry['sha256']})
    historical_lines=len((ROOT/'cc_results.jsonl').read_text(encoding='utf-8').splitlines())
    result={'checked_utc':datetime.now(timezone.utc).isoformat(),'historical_result_lines':historical_lines,
            'all_match':all(r['matches'] for r in records),'files':records}
    (ROOT/'validation/results/integrity.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps({'files':len(records),'historical_result_lines':historical_lines,'all_match':result['all_match']}))
    assert result['all_match'] and historical_lines==31


if __name__=='__main__':main()
