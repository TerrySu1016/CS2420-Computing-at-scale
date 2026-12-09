"""Final consistency checks across experiment ledgers, without rerunning models."""
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
RESULTS=ROOT/'validation/results'


def read(name):
    return [json.loads(line) for line in (RESULTS/name).read_text(encoding='utf-8').splitlines()]


def finite(value):
    if isinstance(value,float):assert math.isfinite(value)
    elif isinstance(value,dict):
        for item in value.values():finite(item)
    elif isinstance(value,list):
        for item in value:finite(item)


def main():
    names=['opt125m_g1.jsonl','opt125m_g2_dev.jsonl','opt125m_unstructured_dev.jsonl',
           'opt125m_slice_dev.jsonl','vision_exploratory.jsonl']
    data={n:read(n) for n in names}
    complete={n:[r for r in rows if r['status']=='completed'] for n,rows in data.items()}
    for rows in complete.values():
        for row in rows:finite(row)
    assert {r['method'] for r in complete[names[0]]}=={'dense','wanda','magnitude','sparsegpt-original'}
    expected={('dense','none',.5,0),('fixed','none',.5,0),('fixed','obs',.5,0),('swap','obs',.5,0),
              ('channel','exact_ls',.5,0),('ria_wanda','obs',.5,0),('ria_score','obs',.5,0),
              ('fixed','exact_ls',.5,0),('swap','exact_ls',.5,0),('ria_wanda','exact_ls',.5,0),
              ('fixed','obs',.875,0),('channel','exact_ls',.875,0)}|{('swap','obs',.875,s) for s in [0,1,2]}
    keys=[tuple(r['config'][k] for k in ['grouping','compensation','rho','seed']) for r in complete[names[1]]]
    assert set(keys)==expected and len(keys)==len(expected)
    for r in complete[names[1]]:
        if r['config']['grouping']=='dense':continue
        assert len(r['layers'])==72
        for layer in r['layers']:
            m,n=layer['shape'];assert layer['groups']==math.ceil(r['config']['rho']*n)
            assert layer['retained_count']==m*layer['groups']
    assert {(r['method'],r['config']['sparsity']) for r in complete[names[2]]}=={(m,s) for m in ['wanda','sparsegpt-original'] for s in [.5,.125]}
    assert {r['retained_embedding_dimension'] for r in complete[names[3]]}=={384,672,768}
    endpoint=next(r for r in complete[names[3]] if r['retained_embedding_dimension']==768)
    dense=next(r for r in complete[names[1]] if r['config']['grouping']=='dense')
    assert abs(endpoint['ppl']/dense['ppl']-1)<=.01
    hashes={r['evaluation_sha256'] for n in names[1:4] for r in complete[n]}
    assert len(hashes)==1
    light=[r for r in complete[names[1]] if r['config']['grouping']=='swap' and r['config']['rho']==.875]
    assert len({r['calibration_sha256'] for r in light})==3
    vision=complete[names[4]]
    assert {(r['model'],r['method']) for r in vision}=={(m,t) for m in ['convnext_base.fb_in1k','deit_base_patch16_224.fb_in1k'] for t in ['dense','magnitude_row50','wanda_row50','cc_fixed_1of2']}
    labels=vision[0]['labels']
    assert Counter(labels)==Counter({k:8 for k in range(1000)})
    for r in vision:
        assert r['labels']==labels and r['images']==8000
        assert r['correct']==[p==y for p,y in zip(r['predictions'],r['labels'])]
        assert abs(sum(r['correct'])/8000-r['accuracy'])<1e-12
    split=json.loads((ROOT/'validation/vision_split_manifest.json').read_text())
    assert len(split['calibration'])==2000 and len(split['evaluation'])==8000
    assert not {r['sha256'] for r in split['calibration']} & {r['sha256'] for r in split['evaluation']}
    assert json.loads((RESULTS/'integrity.json').read_text())['all_match']
    tests=ET.parse(RESULTS/'tests.xml').getroot()
    suites=[tests] if tests.tag=='testsuite' else list(tests)
    assert sum(int(t.attrib['tests']) for t in suites)==16
    assert all(int(t.attrib['failures'])==int(t.attrib['errors'])==0 for t in suites)
    files=list((ROOT/'ccpack').glob('*.py'))+list((ROOT/'validation').glob('*.py'))
    record={'verified_utc':datetime.now(timezone.utc).isoformat(),'all_consistency_checks_passed':True,
            'completed_counts':{n:len(r) for n,r in complete.items()},
            'failed_attempt_counts':{n:sum(r['status']=='failed' for r in rows) for n,rows in data.items()},
            'current_source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
            'note':'Hashes freeze the final source. Earlier wrapper hashes differ where logging/CLI controls were added during the recorded development sequence.'}
    (RESULTS/'consistency.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in record.items() if k!='current_source_sha256'}))


if __name__=='__main__':main()
