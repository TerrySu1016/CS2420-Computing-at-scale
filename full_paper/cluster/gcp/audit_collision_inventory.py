"""Check GCS presence/generations and raw-record bytes, not endpoint payloads."""
import argparse
import base64
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--listing',required=True)
    parser.add_argument('--output-dir',required=True)
    args=parser.parse_args()
    output=Path(args.output_dir)
    # gcloud emits a separate JSON array for each supplied wildcard.
    remaining=Path(args.listing).read_text(encoding='utf-8-sig').strip()
    listing=[]
    decoder=json.JSONDecoder()
    while remaining:
        batch,end=decoder.raw_decode(remaining)
        assert isinstance(batch,list)
        listing.extend(batch)
        remaining=remaining[end:].lstrip()
    objects={item['metadata']['name']:item['metadata'] for item in listing if item['type']=='cloud_object'}
    prefix='runs/cc-collision-20261122a-'
    joins=[('opt125_result.json',prefix+'small/output/model/'),
           ('opt13_result.json',prefix+'large/output/model/'),
           ('correction_result.json',prefix+'large/output/correction/models/')]
    endpoints,records=[],[]
    for filename,path in joins:
        raw=(output/filename).read_bytes()
        record=json.loads(raw)
        assert record['status']=='completed'
        actual_md5=base64.b64encode(hashlib.md5(raw).digest()).decode()
        assert actual_md5==objects[path+'result.json']['md5Hash']
        records.append({'file':filename,'md5_base64':actual_md5,'gcs_generation':objects[path+'result.json']['generation']})
        methods=record['records'] if 'records' in record else record['methods'].values()
        expected=set()
        for method in methods:
            for layer in method['layers']:
                name=path+layer['endpoint']
                assert name not in expected
                expected.add(name)
                obj=objects[name]
                assert int(obj['size'])>0 and obj['crc32c'] and obj['md5Hash']
                endpoints.append({'object':name,'bytes':int(obj['size']),'generation':obj['generation'],
                                  'gcs_md5_base64':obj['md5Hash'],'gcs_crc32c':obj['crc32c'],
                                  'expected_payload_sha256_from_record':layer['endpoint_sha256']})
        assert expected=={name for name in objects if name.startswith(path) and name.endswith('.pt')}
    assert len(endpoints)==1080
    result={'inventory_passed':True,'captured_utc':datetime.now(timezone.utc).isoformat(),
            'endpoint_count':len(endpoints),'endpoint_bytes':sum(r['bytes'] for r in endpoints),
            'raw_records_md5_verified':records,'endpoint_payload_sha256_verified':False,
            'scope':'All expected endpoint objects present; raw JSON bytes verified against GCS MD5. Endpoint payloads were not downloaded or independently hashed.',
            'endpoints':endpoints}
    (output/'gcs_inventory_audit.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='endpoints'}))


if __name__=='__main__':main()
