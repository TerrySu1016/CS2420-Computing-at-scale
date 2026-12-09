"""Reserve unseen-by-this-project C4 documents without evaluating any model."""
import gzip,hashlib,json,random,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch
from transformers import AutoTokenizer
from validation.run_opt import CACHE,digest_tensor
from validation.prepare_phase3 import digest
from validation.prepare_directions_data import identifiers

torch.set_num_threads(2)
destination=ROOT/'validation/cheap_confirmation_data.json'
if destination.exists():raise RuntimeError('Preserve reserved documents')
sources=list((CACHE/'tokens').glob('*.json'))+list((ROOT/'validation').glob('*.json'))
docs,hashes=set(),set()
for path in sources:identifiers(json.loads(path.read_text(encoding='utf8')),docs,hashes)
excluded=len(docs)
with gzip.open(CACHE/'c4/train.00000.json.gz','rt',encoding='utf8') as f:texts=[json.loads(line)['text'] for line in f]
tokenizer=AutoTokenizer.from_pretrained(CACHE/'opt-125m',local_files_only=True,use_fast=False)
rng=random.Random(242081);samples=[];records=[]
while len(samples)<64:
    i=rng.randrange(len(texts))
    if i in docs:continue
    sha=hashlib.sha256(texts[i].encode()).hexdigest()
    if sha in hashes:continue
    tokens=tokenizer(texts[i],return_tensors='pt').input_ids[0]
    if len(tokens)<=2048:continue
    offset=rng.randrange(len(tokens)-2048)
    samples.append(tokens[offset:offset+2048]);records.append({'document_index':i,'text_sha256':sha,'token_offset':offset})
    docs.add(i);hashes.add(sha)
directory=CACHE/'cheap_selection';directory.mkdir(exist_ok=True)
token_path=directory/'confirmation.pt';tokens=torch.stack(samples);torch.save(tokens,token_path)
data={'token_path':str(token_path.relative_to(ROOT)),'token_sha256':digest_tensor(tokens),'file_sha256':digest(token_path),
    'seed':242081,'sequences':64,'length':2048,'samples':records,'excluded_known_document_ids':excluded,
    'excluded_sources_sha256':{str(p.relative_to(ROOT)):digest(p) for p in sources}}
destination.write_text(json.dumps(data,indent=2));print('RESERVED',digest(destination),'excluded',excluded,flush=True)
