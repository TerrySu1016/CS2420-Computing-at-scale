"""Validate experimental completeness and provenance without rerunning models."""
from datetime import datetime,timezone
import hashlib
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET
import torch

ROOT=Path(__file__).resolve().parents[1];R=ROOT/'validation/results'

def read(name):return [json.loads(l) for l in (R/name).read_text().splitlines()]

def main():
    files=['phase2_opt125m.jsonl','phase2_saved.jsonl','phase2_channel.jsonl','phase2_vision.jsonl']
    raw={f:read(f) for f in files};data={f:[r for r in rows if r['status']=='completed'] for f,rows in raw.items()}
    assert [len(data[f]) for f in files]==[14,7,6,4]
    rows={r['config']['name']:r for r in data[files[0]]};assert len(rows)==14
    base=next(r for r in read('opt125m_g2_dev.jsonl') if r['config']['grouping']=='dense')
    test=next(r for r in read('opt125m_g1.jsonl') if r['method']=='dense')
    # G1 used the original test-specific field name; preserve its raw ledger.
    test={**test,'evaluation_sha256':test['test_sha256']}
    for r in rows.values():
        assert math.isfinite(r['ppl']) and r['evaluation_sha256']==base['evaluation_sha256']
        assert len(r['layers'])==72
        for layer in r['layers']:
            m,n=layer['shape'];assert layer['retained_count']==m*layer['groups']
        if r['config']['name'] in ['diagnostic_fc1','diagnostic_fc2','fc2_swap','fc2_cov','fc2_ria','fc2_ria_mean','fc2_ria_affine','uniform_fixed_matched_tiles','fc2_ria_seed1','fc2_ria_seed2']:
            assert r['hardware']['packed_tiles']==4320 and r['hardware']['dense_tiles']==5184
        if 'weight_file' in r:
            p=ROOT/r['weight_file'];assert hashlib.sha256(p.read_bytes()).hexdigest()==r['weight_sha256']
            state=torch.load(p,map_location='cpu',weights_only=True)
            assert state['weights'].keys()==state['masks'].keys()=={f'{i}.fc2' for i in range(12)}
            for key,w in state['weights'].items():
                mask=state['masks'][key];assert torch.all(mask.sum(1)==1536)
                assert list(w.shape)==[768,3072] and torch.isfinite(w).all() and torch.all(w[~mask]==0)
            if r['config']['name'] in ['fc2_ria_mean','fc2_ria_affine']:
                parent=torch.load(ROOT/rows['fc2_ria']['weight_file'],map_location='cpu',weights_only=True)
                assert all(torch.equal(state['masks'][k],parent['masks'][k]) for k in state['masks'])
            del state
    names=['fc2_ria','fc2_ria_seed1','fc2_ria_seed2']
    assert len({rows[n]['calibration_sha256'] for n in names})==3
    for r in data[files[1]]:
        parent=rows[r['config']['source_name']]
        assert r['source_weight_sha256']==parent['weight_sha256']
        if r['config']['mode']=='local':
            assert r['heldout_documents_disjoint'] and len(r['local_errors'])==12
            assert all(q['samples']==16*2048 for q in r['local_errors'].values())
        else:
            ref=base if r['config']['eval_split']=='validation' else test
            assert r['evaluation_sha256']==ref['evaluation_sha256'] and r['scored_tokens']==ref['scored_tokens']
            assert math.isclose(math.exp(sum(r['window_nll'])/len(r['window_nll'])),r['ppl'],rel_tol=1e-10)
    assert len({r['heldout_sha256'] for r in data[files[1]] if r['config']['mode']=='local'})==1
    assert {(r['config']['seed'],r['config']['eval_split']) for r in data[files[2]]}=={(i,s) for i in range(3) for s in ['validation','test']}
    for r in data[files[2]]:
        assert r['hardware']['actual_shrunk_tiles']==4320 and r['parameters']==111074304
        assert len(r['layers'])==12 and all(q['graph_equivalence_checked'] for q in r['layers'])
        ref=base if r['config']['eval_split']=='validation' else test
        assert r['evaluation_sha256']==ref['evaluation_sha256']
        assert r['calibration_sha256']==rows[names[r['config']['seed']]]['calibration_sha256']
    split=ROOT/'validation/vision_split_manifest.json';split_hash=hashlib.sha256(split.read_bytes()).hexdigest()
    original=read('vision_exploratory.jsonl')
    for model in ['convnext_base.fb_in1k','deit_base_patch16_224.fb_in1k']:
        a,b=[next(r for r in data[files[3]] if r['model']==model and r['method']==m) for m in ['fc2_fixed_none','fc2_fixed_exact_ls']]
        dense=next(r for r in original if r['model']==model and r['method']=='dense')
        assert a['labels']==b['labels']==dense['labels'] and a['images']==b['images']==8000
        assert a['split_manifest_sha256']==b['split_manifest_sha256']==split_hash
        assert [q['mask_sha256'] for q in a['layers']]==[q['mask_sha256'] for q in b['layers']]
        assert len(a['layers'])==(36 if model.startswith('convnext') else 12)
        for r in [a,b]:
            assert r['correct']==[x==y for x,y in zip(r['predictions'],r['labels'])]
            assert abs(sum(r['correct'])/8000-r['accuracy'])<1e-12
    suites=ET.parse(R/'phase2_tests.xml').getroot()
    if suites.tag=='testsuite':suites=[suites]
    assert sum(int(s.attrib['tests']) for s in suites)==21
    assert all(int(s.attrib['errors'])==int(s.attrib['failures'])==0 for s in suites)
    summary={'checked_utc':datetime.now(timezone.utc).isoformat(),'passed':True,'tests':21,
             'complete_counts':{f:len(r) for f,r in data.items()},
             'retained_failed_attempts':{f:len(raw[f])-len(r) for f,r in data.items()},
             'ledger_sha256':{f:hashlib.sha256((R/f).read_bytes()).hexdigest() for f in files}}
    (R/'phase2_consistency.json').write_text(json.dumps(summary,indent=2),encoding='utf-8');print(json.dumps(summary))


if __name__=='__main__':main()
