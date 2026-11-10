"""Freeze the survivor-selection comparison before whole-model evaluation."""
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
from ccpack.frontier import cc_counts,tile_cap


def main():
    destination=ROOT/'validation/ls_selection_launch.json'
    if destination.exists():
        print('Existing frozen launch preserved');return
    sources=list((CACHE/'tokens').glob('*.json'))
    sources+=list((ROOT/'validation').glob('*holdout*.json'))
    sources+=list((ROOT/'validation').glob('*confirmation*.json'))
    sources+=[ROOT/'validation/directions_data.json']
    docs,hashes=set(),set()
    for path in sources:identifiers(json.loads(path.read_text(encoding='utf8')),docs,hashes)
    excluded=len(docs)
    with gzip.open(CACHE/'c4/train.00000.json.gz','rt',encoding='utf8') as file:
        texts=[json.loads(line)['text'] for line in file]
    tokenizer=AutoTokenizer.from_pretrained(CACHE/'opt-125m',local_files_only=True,use_fast=False)
    rng=random.Random(242071);samples=[];records=[]
    while len(samples)<64:
        i=rng.randrange(len(texts))
        if i in docs:continue
        sha=hashlib.sha256(texts[i].encode()).hexdigest()
        if sha in hashes:continue
        tokens=tokenizer(texts[i],return_tensors='pt').input_ids[0]
        if len(tokens)<=2048:continue
        offset=rng.randrange(len(tokens)-2048)
        samples.append(tokens[offset:offset+2048])
        records.append({'document_index':i,'text_sha256':sha,'token_offset':offset})
        docs.add(i);hashes.add(sha)
    directory=CACHE/'ls_selection';directory.mkdir(exist_ok=True)
    token_path=directory/'confirmation.pt';tokens=torch.stack(samples);torch.save(tokens,token_path)
    data={'token_path':str(token_path.relative_to(ROOT)),'token_sha256':digest_tensor(tokens),
          'file_sha256':digest(token_path),'seed':242071,'sequences':64,'length':2048,
          'samples':records,'excluded_known_document_ids':excluded,
          'excluded_sources_sha256':{str(p.relative_to(ROOT)):digest(p) for p in sources}}
    data_path=ROOT/'validation/ls_selection_data.json';data_path.write_text(json.dumps(data,indent=2))
    allocations={};assets={str(token_path.relative_to(ROOT)):digest(token_path),
                           str(data_path.relative_to(ROOT)):digest(data_path)}
    for seed in [0,1]:
        sensitivity=CACHE/f'phase3/sensitivity_seed{seed}.json'
        sens=json.loads(sensitivity.read_text())
        for rho in [.875,.75]:allocations[f'{seed}:{rho}']=cc_counts(tile_cap(rho),sens['values'])
        for path in [sensitivity,CACHE/f'phase3/cache_seed{seed}.json',CACHE/f'phase3/moments_seed{seed}.pt']:
            assets[str(path.relative_to(ROOT))]=digest(path)
    for path in [ROOT/'validation/phase3_holdout.json',CACHE/'wikitext2/validation.parquet',
                 CACHE/'opt-125m/pytorch_model.bin',CACHE/'opt-125m/config.json']:
        assets[str(path.relative_to(ROOT))]=digest(path)
    code=['ccpack/ls_selection.py','ccpack/dual_ls.py','ccpack/moderate.py','ccpack/frontier.py',
          'validation/run_ls_selection.py','validation/prepare_ls_selection.py',
          'validation/run_opt.py','validation/run_phase3.py','validation/LS_SELECTION_PROTOCOL.md']
    plans=[{'method':method,'rho':rho,'seed':seed} for seed in [0,1] for rho in [.875,.75]
           for method in ['score_ls','select_ls']]
    launch={'created_utc':datetime.now(timezone.utc).isoformat(),'plans':plans,'allocations':allocations,
        'search':{'eta':.01,'proposals_per_row':64,'passes':1,'batch_rows':32,'relative_improvement':1e-6},
        'source_sha256':snapshot([ROOT/name for name in code]),'asset_sha256':assets,
        'confirmation':{k:data[k] for k in ['token_path','token_sha256','file_sha256','sequences','length']},
        'no_gradient_retraining':True,'primary':'Per-budget fresh C4 paired NLL difference, averaged over both fixed calibration seeds.',
        'multiple_comparisons':'Two budgets; two-sided 97.5% bootstrap intervals (Bonferroni family-wise 95% target).',
        'success':'At least one budget has interval upper PPL ratio below 1 and both seed point ratios below 1; all budgets reported.',
        'limits':'Conditional on OPT-125M and these two pipelines; neither hardware speed nor algorithmic novelty is established.'}
    destination.write_text(json.dumps(launch,indent=2));print('FROZEN',digest(destination),'excluded',excluded,flush=True)


if __name__=='__main__':main()
