"""Independent delivery checks: fresh IDs, format feasibility and file links."""
import json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np,torch
from ccpack.core import pack
from validation.prepare_directions_data import identifiers
from validation.prepare_phase3 import digest
torch.set_num_threads(4)
launch=json.loads((ROOT/'validation/cheap_finalist_launch.json').read_text())
summary=json.loads((ROOT/'validation/results/cheap_selection_summary.json').read_text());assert summary['complete']
data=json.loads((ROOT/'validation/cheap_confirmation_data.json').read_text())
past_docs,past_hashes=set(),set()
for name,sha in data['excluded_sources_sha256'].items():
    path=ROOT/name;assert digest(path)==sha,name
    identifiers(json.loads(path.read_text(encoding='utf8')),past_docs,past_hashes)
fresh_docs={s['document_index'] for s in data['samples']};fresh_hashes={s['text_sha256'] for s in data['samples']}
assert len(fresh_docs)==len(fresh_hashes)==64
assert not (fresh_docs&past_docs) and not (fresh_hashes&past_hashes)
builds=[json.loads(s) for s in (ROOT/launch['build_ledger']).read_text().splitlines()]
transfer=[json.loads(s) for s in (ROOT/'validation/results/cheap_transfer.jsonl').read_text().splitlines()]
screen=[json.loads(s) for p in ['validation/results/cheap_screen.jsonl','validation/results/conditional_extension.jsonl'] for s in (ROOT/p).read_text().splitlines()]
selected=next(r for r in screen if r['config']['method']==launch['finalist'])
models=[selected,next(r for r in builds if r['config']['rho']==.875 and r['config']['seed']==0),next(r for r in transfer if r['config']['method']==launch['finalist'])]
format_checks=[]
for model in models:
    state=torch.load(ROOT/model['endpoint_path'],weights_only=True)
    for key,item in state.items():
        assert torch.all(item['weights'][~item['keep']]==0)
        for group in item['groups']:assert torch.all(item['keep'][:,group].sum(1)==1)
    key=next(k for k in state if k.endswith('fc2'));item=state[key]
    w=item['weights'].float().numpy();mask=item['keep'].numpy()
    packed,_=pack(w,item['groups'],allowed=mask)
    x=np.random.default_rng(242085).normal(size=(w.shape[1],4)).astype('float32')
    actual=packed.matmul(x);expected=w@x
    np.testing.assert_allclose(actual,expected,rtol=4e-4,atol=4e-5)
    format_checks.append({'endpoint_sha256':model['endpoint_sha256'],'matrix':key,
        'max_absolute_error':float(np.max(np.abs(actual-expected))),'all_layer_masks_feasible':True})
    del state
link_count=0
for relative in ['ProposalC_Cheap_Selection_Result_zh.md','validation/CHEAP_SELECTION_REPORT.md','validation/literature/cheap_selection_novelty.md']:
    path=ROOT/relative
    for target in re.findall(r'\]\(([^)]+)\)',path.read_text(encoding='utf8')):
        if target.startswith(('http:','https:','#')):continue
        assert (path.parent/target).exists(),(relative,target)
        link_count+=1
for ext,magic in [('png',b'\x89PNG'),('pdf',b'%PDF')]:
    assert (ROOT/f'validation/figures/cheap_selection/comparison.{ext}').read_bytes().startswith(magic)
audit={'passed':True,'fresh_document_disjointness':True,'excluded_unique_documents':len(past_docs),
       'new_unique_documents':64,'packed_reference_checks':format_checks,'valid_local_links':link_count,
       'summary_sha256':digest(ROOT/'validation/results/cheap_selection_summary.json'),
       'independent_obs_test_sha256':digest(ROOT/'tests/test_obs_saliency.py'),
       'earlier_ls_launch_unchanged':digest(ROOT/'validation/ls_selection_launch.json')=='c333b5bb1a6e4913cb36270d33b43a067540859841a9db8ef398e1254b1b33f4'}
assert audit['earlier_ls_launch_unchanged']
(ROOT/'validation/results/cheap_selection_delivery_audit.json').write_text(json.dumps(audit,indent=2));print(json.dumps(audit,indent=2))
