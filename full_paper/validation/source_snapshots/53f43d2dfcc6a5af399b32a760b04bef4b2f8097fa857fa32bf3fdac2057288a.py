"""Reserve identical long documents and their short segment views."""
import gzip,hashlib,json,random,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch
from transformers import AutoTokenizer
from validation.run_opt import CACHE,digest_tensor
from validation.prepare_phase3 import digest
from validation.prepare_directions_data import identifiers
from validation.provenance import snapshot

def main():
    dest=ROOT/'validation/context_recovery_data.json';directory=CACHE/'context_recovery_data'
    if dest.exists() or directory.exists():raise RuntimeError('Preserve data preparation attempt')
    directory.mkdir();torch.set_num_threads(2)
    sources=sorted((CACHE/'tokens').glob('*.json'))+sorted((ROOT/'validation').glob('*.json'))
    docs,hashes=set(),set()
    for p in sources:identifiers(json.loads(p.read_text(encoding='utf8')),docs,hashes)
    initial_docs,initial_hashes=len(docs),len(hashes)
    with gzip.open(CACHE/'c4/train.00000.json.gz','rt',encoding='utf8') as stream:
        texts=[json.loads(line)['text'] for line in stream]
    tokenizer=AutoTokenizer.from_pretrained(CACHE/'opt-125m',local_files_only=True,use_fast=False)
    rng=random.Random(242130);samples=[];records=[]
    while len(samples)<2048:
        index=rng.randrange(len(texts))
        if index in docs:continue
        sha=hashlib.sha256(texts[index].encode()).hexdigest()
        if sha in hashes:continue
        ids=tokenizer(texts[index],return_tensors='pt').input_ids[0]
        if len(ids)<=2048:continue
        offset=rng.randrange(len(ids)-2048)
        samples.append(ids[offset:offset+2048].clone())
        records.append({'document_index':index,'text_sha256':sha,'token_offset':offset})
        docs.add(index);hashes.add(sha)
        if len(samples)%256==0:print('CONTEXT DATA',len(samples),flush=True)
    tokens=torch.stack(samples);path=directory/'documents.pt';torch.save(tokens,path)
    assert len(docs)-initial_docs==len(hashes)-initial_hashes==2048
    assert torch.equal(tokens.reshape(-1),tokens.reshape(-1,512).reshape(-1))
    report={'created_utc':datetime.now(timezone.utc).isoformat(),'status':'completed',
        'model_predictions_used':False,'rng_seed':242130,'documents':2048,'context_length':2048,
        'input_tokens':tokens.numel(),'prediction_positions_per_document':2044,
        'token_path':str(path.relative_to(ROOT)),'token_sha256':digest_tensor(tokens),'file_sha256':digest(path),
        'short_segments_sha256':digest_tensor(tokens.reshape(-1,512)),'samples':records,
        'initial_excluded_document_ids':initial_docs,'initial_excluded_text_hashes':initial_hashes,
        'source_sha256':snapshot([Path(__file__),ROOT/'validation/CONTEXT_RECOVERY_PROTOCOL.md',ROOT/'validation/prepare_directions_data.py']),
        'exclusion_sources_sha256':{str(p.relative_to(ROOT)):digest(p) for p in sources},
        'c4_shard_sha256':digest(CACHE/'c4/train.00000.json.gz'),
        'tokenizer_sha256':{n:digest(CACHE/'opt-125m'/n) for n in ['vocab.json','merges.txt']}}
    dest.write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    print('CONTEXT DATA SEALED',digest(dest),initial_docs,flush=True)

if __name__=='__main__':main()
