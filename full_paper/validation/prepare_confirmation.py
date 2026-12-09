"""Freeze genuinely new confirmation documents without looking at model outcomes."""
import gzip,hashlib,json,random,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch
from transformers import AutoTokenizer
from validation.run_opt import CACHE,prepare_tokens,digest_tensor
from validation.prepare_phase3 import digest

def main():
    output=ROOT/'validation/phase4_confirmation.json'
    if output.exists():
        record=json.loads(output.read_text());assert digest_tensor(torch.load(ROOT/record['token_path'],weights_only=True))==record['token_sha256'];print('Confirmation sample already frozen');return
    tokenizer=AutoTokenizer.from_pretrained(CACHE/'opt-125m',use_fast=False,local_files_only=True)
    sources=[];excluded=[]
    for seed in range(5):
        _,_,info=prepare_tokens(tokenizer,seed,128,2048)
        excluded+=info['samples'];sources.append(CACHE/'tokens'/f'c4_seed{seed}_n128_t2048.json')
    prior=json.loads((ROOT/'validation/phase3_holdout.json').read_text())
    for path in [CACHE/'tokens/c4_seed17_n16_t2048.json',ROOT/prior['sample_manifest']]:
        excluded+=json.loads(path.read_text())['samples'];sources.append(path)
    doc_ids={x['document_index'] for x in excluded};hashes={x['text_sha256'] for x in excluded}
    with gzip.open(CACHE/'c4/train.00000.json.gz','rt',encoding='utf8') as f:texts=[json.loads(line)['text'] for line in f]
    rng=random.Random(20261109);tokens=[];sample=[]
    while len(tokens)<128:
        index=rng.randrange(len(texts))
        if index in doc_ids:continue
        text_hash=hashlib.sha256(texts[index].encode()).hexdigest()
        if text_hash in hashes:continue
        ids=tokenizer(texts[index],return_tensors='pt').input_ids
        if ids.shape[1]<=2048:continue
        offset=rng.randrange(ids.shape[1]-2048)
        tokens.append(ids[:,offset:offset+2048]);sample.append({'document_index':index,'text_sha256':text_hash,'token_offset':offset})
        doc_ids.add(index);hashes.add(text_hash)
    token=torch.cat(tokens);path=CACHE/'tokens/phase4_confirmation_n128_t2048.pt';torch.save(token,path)
    record={'created_utc':datetime.now(timezone.utc).isoformat(),'sample_seed':20261109,'samples':sample,'n':128,'seqlen':2048,
            'token_path':str(path.relative_to(ROOT)),'token_sha256':digest_tensor(token),
            'excluded_manifests':{str(p.relative_to(ROOT)):digest(p) for p in sources},
            'sampling':'Uniform document draws from pinned C4 first training shard; reject previously used calibration/evaluation content, duplicates and short documents; uniform token offset.',
            'excluded':'All calibration documents from seeds 0/1/2/3/4, prior mechanism seed17 and phase3 development holdout.',
            'source_sha256':digest(Path(__file__)),'declared_before_confirmation_outcomes':True,
            'note':'Fresh unique documents within the training shard, not the official C4 validation benchmark. No model has been evaluated here during preparation.'}
    output.write_text(json.dumps(record,indent=2));print('Frozen 128 confirmation documents',record['token_sha256'],flush=True)

if __name__=='__main__':main()
