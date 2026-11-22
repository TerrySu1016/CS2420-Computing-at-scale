"""Freeze new calibration draws and document-disjoint validation tokens on CPU."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re
import sys
import torch
from transformers import AutoTokenizer

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from validation.cluster_scale.pilot import tokens_for_run,tensor_digest
from validation.cluster_scale.prepare import digest


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    output=Path(args.output)
    output.mkdir(parents=True,exist_ok=False)
    catalog=json.loads((ROOT/'validation/cluster_scale/model_catalog.json').read_text())
    selected=catalog[1]
    tokenizer=AutoTokenizer.from_pretrained(selected['model_id'],revision=selected['revision'],
        use_fast=True,cache_dir=str(ROOT/'.cache/replication-tokenizer'))
    sources=sorted((ROOT/'validation').glob('*data.json'))
    sources += [ROOT/'.cache/cluster_scale/data/calibration_pool.jsonl',ROOT/'.cache/cluster_scale/data/c4_development.jsonl']
    exclusions=set()
    for path in sources:
        exclusions.update(re.findall(r'"([0-9a-f]{64})"',path.read_text(encoding='utf-8')))
    # The exclusion is a conservative superset including source/token hashes.
    manifest=dict(model=selected,seeds=[23,37],samples=128,length=2048,
        tokenizer_probe=tokenizer('Column combining for transformers.').input_ids,
        preparation_source_sha256=digest(__file__),files={},tokens={},calibration={},
        exclusions={p.relative_to(ROOT).as_posix():digest(p) for p in sources},
        stage='fixed replication; fresh C4 validation documents; historically used WikiText test')
    for seed in (23,37):
        calibration,_,identity=tokens_for_run(tokenizer,ROOT/'.cache/cluster_scale/data',seed,128,2048)
        name=f'calibration-{seed}.pt'
        torch.save(calibration,output/name)
        manifest['tokens'][name]=tensor_digest(calibration)
        manifest['calibration'][str(seed)]=identity['calibration_documents']
    standard=json.loads((ROOT/'validation/standard_benchmark_data.json').read_text())
    asset=standard['c4_asset']
    path=ROOT/asset['path'].replace('\\','/')
    if digest(path)!=asset['sha256']:
        raise RuntimeError('Pinned C4 validation shard changed')
    documents,windows=[],[]
    with gzip.open(path,'rt',encoding='utf-8') as stream:
        for index,line in enumerate(stream):
            if index<1100:
                continue
            text=json.loads(line)['text']
            if not 12000<=len(text)<=200000:
                continue
            sha=hashlib.sha256(text.encode()).hexdigest()
            if sha in exclusions:
                continue
            ids=tokenizer(text,return_tensors='pt').input_ids[0]
            if len(ids)<2048:
                continue
            windows.append(ids[:2048])
            documents.append(dict(source_row=index,text_sha256=sha,start=0))
            exclusions.add(sha)
            if len(windows)==64:
                break
    if len(windows)!=64:
        raise RuntimeError('Insufficient new validation documents')
    c4=torch.stack(windows)
    torch.save(c4,output/'c4_confirmation.pt')
    manifest.update(c4_asset=asset,c4_documents=documents)
    manifest['tokens']['c4_confirmation.pt']=tensor_digest(c4)
    import pandas as pd
    wt=ROOT/'.cache/proposalc/wikitext2/test.parquet'
    if digest(wt)!='5f1bea067869d04849c0f975a2b29c4ff47d867f484f5010ea5e861eab246d91':
        raise RuntimeError('WikiText test changed')
    ids=tokenizer('\n\n'.join(pd.read_parquet(wt)['text'].tolist()),return_tensors='pt').input_ids[0]
    windows=ids[:len(ids)//2048*2048].reshape(-1,2048)
    torch.save(windows,output/'wikitext_test.pt')
    manifest.update(wikitext_test_asset_sha256=digest(wt),wikitext_test_dropped_tail_tokens=len(ids)%2048)
    manifest['tokens']['wikitext_test.pt']=tensor_digest(windows)
    manifest['files']={p.name:digest(p) for p in sorted(output.glob('*.pt'))}
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps(dict(c4_documents=len(documents),c4_source_rows=[documents[0]['source_row'],documents[-1]['source_row']],
        wikitext_windows=len(windows),manifest_sha256=digest(output/'manifest.json'))))


if __name__=='__main__':
    main()
