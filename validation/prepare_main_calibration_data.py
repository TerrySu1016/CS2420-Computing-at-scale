"""Seal independent construction data without using any model predictions."""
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
    destination=ROOT/'validation/main_calibration_data.json'
    if destination.exists():raise RuntimeError('Preserve reserved calibration data')
    directory=CACHE/'main_result_data'
    if directory.exists():raise RuntimeError('Inspect incomplete preparation before retry')
    directory.mkdir()
    torch.set_num_threads(2)
    sources=sorted((CACHE/'tokens').glob('*.json'))+sorted((ROOT/'validation').glob('*.json'))
    docs,hashes=set(),set()
    for p in sources:identifiers(json.loads(p.read_text(encoding='utf8')),docs,hashes)
    initial_docs,initial_hashes=len(docs),len(hashes)
    with gzip.open(CACHE/'c4/train.00000.json.gz','rt',encoding='utf8') as stream:
        texts=[json.loads(line)['text'] for line in stream]
    tokenizer=AutoTokenizer.from_pretrained(CACHE/'opt-125m',local_files_only=True,use_fast=False)
    assets={}
    for name in ['vocab.json','merges.txt']:
        p=CACHE/'opt-125m'/name;assets[str(p.relative_to(ROOT))]=digest(p)
        assert digest(CACHE/'opt-350m'/name)==digest(p)
    groups={}
    for seed in [5,6,7]:
        rng=random.Random(242120+seed);records=[];samples=[]
        while len(samples)<128:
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
        tokens=torch.stack(samples);path=directory/f'calibration_seed{seed}.pt';torch.save(tokens,path)
        groups[str(seed)]={'rng_seed':242120+seed,'sequences':128,'length':2048,'samples':records,
                          'token_path':str(path.relative_to(ROOT)),'file_sha256':digest(path),'token_sha256':digest_tensor(tokens)}
        print('RESERVED CALIBRATION',seed,flush=True)
    own_sources=[Path(__file__),ROOT/'validation/MAIN_CALIBRATION_DATA_PROTOCOL.md',ROOT/'validation/prepare_directions_data.py']
    record={'created_utc':datetime.now(timezone.utc).isoformat(),'complete':True,'model_predictions_used':False,
            'status':'reserved, not used for construction or evaluation','groups':groups,
            'initial_excluded_document_ids':initial_docs,'initial_excluded_text_hashes':initial_hashes,
            'source_sha256':snapshot(own_sources),'tokenizer_assets':assets,
            'exclusion_sources_sha256':{str(p.relative_to(ROOT)):digest(p) for p in sources},
            'c4_shard_sha256':digest(CACHE/'c4/train.00000.json.gz')}
    assert len(docs)-initial_docs==len(hashes)-initial_hashes==384
    destination.write_text(json.dumps(record,indent=2)+'\n',encoding='utf8')
    print('NEW CALIBRATION SEALED',digest(destination),initial_docs,'prior documents excluded')


if __name__=='__main__':main()
