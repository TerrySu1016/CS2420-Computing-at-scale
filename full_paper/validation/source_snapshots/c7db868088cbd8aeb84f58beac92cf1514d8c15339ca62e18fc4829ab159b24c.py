"""Audit whether support refinement changes exact producer-compaction options."""
import json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

torch.set_num_threads(2)
out=ROOT/'validation/results/selection_unused_producers.json'
assert not out.exists()
sources={};candidates=[]
for stem in ['cheap_screen','conditional_extension','cheap_transfer']:
    path=ROOT/f'validation/results/{stem}.jsonl';sources[str(path.relative_to(ROOT))]=digest(path)
    for r in map(json.loads,path.read_text().splitlines()):
        c=r.get('config',{})
        if r.get('status')=='completed' and c.get('method') in ['score_ls','obs_parallel'] and c.get('seed')==0:
            candidates.append((stem,r))
assert len(candidates)==4
rows=[]
for stem,r in candidates:
    path=ROOT/r['endpoint_path'];assert digest(path)==r['endpoint_sha256']
    saved=torch.load(path,map_location='cpu',weights_only=True);layers=[]
    for key,item in saved.items():
        if not key.endswith('.fc2'):continue
        weight,keep=item['weights'],item['keep'];assert torch.all(weight[~keep]==0)
        support_live=keep.any(0);value_live=weight.ne(0).any(0)
        assert not torch.any(value_live & ~support_live)
        hidden=weight.shape[0];original=weight.shape[1];live=int(support_live.sum())
        layers.append({'key':key,'original_inputs':original,'support_live_inputs':live,
            'numerically_live_inputs':int(value_live.sum()),'support_unused_inputs':original-live,
            'support_based_producer_tile_saving':(math.ceil(original/128)-math.ceil(live/128))*math.ceil(hidden/128)})
    rows.append({'config':r['config'],'parent_ledger':stem,'endpoint_sha256':r['endpoint_sha256'],
        'layers':layers,'support_unused_producers':sum(x['support_unused_inputs'] for x in layers),
        'support_based_producer_tile_saving':sum(x['support_based_producer_tile_saving'] for x in layers),
        'numerically_unused_producers':sum(x['original_inputs']-x['numerically_live_inputs'] for x in layers)})
    print('UNUSED PRODUCERS',r['config'],rows[-1]['support_unused_producers'],rows[-1]['support_based_producer_tile_saving'],flush=True)
    del saved
out.write_text(json.dumps({'status':'audited','source_sha256':snapshot([Path(__file__)]),'source_records_sha256':sources,
    'rows':rows,'new_quality_evaluations':0,'main_result_gate_pass':False,
    'scope':'Existing saved masks only. Support-based global FFN producer elimination; no near-zero threshold or inference-data prediction.'},indent=2)+'\n')
