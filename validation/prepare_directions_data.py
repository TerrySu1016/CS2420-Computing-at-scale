"""Disjoint recovery tokens and sealed confirmation documents from pinned C4."""
import gzip,hashlib,json,random,sys
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch
from transformers import AutoTokenizer
from validation.run_opt import CACHE,digest_tensor
from validation.prepare_phase3 import digest

def identifiers(obj,docs,hashes):
    if isinstance(obj,dict):
        if 'document_index' in obj:docs.add(int(obj['document_index']))
        if 'text_sha256' in obj:hashes.add(obj['text_sha256'])
        for value in obj.values():identifiers(value,docs,hashes)
    elif isinstance(obj,list):
        for value in obj:identifiers(value,docs,hashes)

def main():
    out=CACHE/'directions';out.mkdir(exist_ok=True)
    meta_path=ROOT/'validation/directions_data.json'
    if meta_path.exists():
        meta=json.loads(meta_path.read_text());assert meta['complete'];return
    sources=list((CACHE/'tokens').glob('*.json'))
    sources+=list((ROOT/'validation').glob('*holdout*.json'))+list((ROOT/'validation').glob('*confirmation*.json'))
    docs,hashes=set(),set()
    for p in sources:identifiers(json.loads(p.read_text(encoding='utf8')),docs,hashes)
    excluded_n=len(docs)
    with gzip.open(CACHE/'c4/train.00000.json.gz','rt',encoding='utf8') as f:
        texts=[json.loads(x)['text'] for x in f]
    tokenizer=AutoTokenizer.from_pretrained(CACHE/'opt-125m',local_files_only=True,use_fast=False)
    groups={}
    # Fresh confirmation is reserved before recovery sampling, never used here
    # for scoring or selection. Calibration seeds 3/4 are already excluded.
    for name,num,length,seed in [('confirmation',64,2048,242063),('recovery',2048,512,242064)]:
        rng=random.Random(seed);samples=[];records=[]
        while len(samples)<num:
            i=rng.randrange(len(texts))
            if i in docs:continue
            h=hashlib.sha256(texts[i].encode()).hexdigest()
            if h in hashes:continue
            ids=tokenizer(texts[i],return_tensors='pt').input_ids[0]
            if len(ids)<=length:continue
            start=rng.randrange(len(ids)-length)
            samples.append(ids[start:start+length]);records.append({'document_index':i,'text_sha256':h,'token_offset':start})
            docs.add(i);hashes.add(h)
            if len(samples)%256==0:print(name,len(samples),flush=True)
        tokens=torch.stack(samples);path=out/(name+'_tokens.pt');torch.save(tokens,path)
        groups[name]={'token_path':str(path.relative_to(ROOT)),'token_sha256':digest_tensor(tokens),
                      'file_sha256':digest(path),'sequences':num,'length':length,'seed':seed,'samples':records}
    assert not ({x['document_index'] for x in groups['confirmation']['samples']} & {x['document_index'] for x in groups['recovery']['samples']})
    meta={'complete':True,'created_utc':datetime.now(timezone.utc).isoformat(),
          'excluded_prior_document_ids':excluded_n,'exclusion_manifest_sha256':{str(p.relative_to(ROOT)):digest(p) for p in sources},
          'groups':groups,'source_sha256':digest(Path(__file__))}
    meta_path.write_text(json.dumps(meta,indent=2));print('Disjoint direction data complete.',flush=True)

if __name__=='__main__':main()
