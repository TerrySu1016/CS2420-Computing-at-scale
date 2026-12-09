"""One-matrix benchmark; compare with the completed official OPT-1.3B layer 0."""
import hashlib,json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch
from ccpack.pair_lsa import ria_pair_groups
from validation.run_opt import digest_tensor
torch.set_num_threads(2)
torch.backends.cuda.matmul.allow_tf32=False
folder=ROOT/'.cache/proposalc';meta=json.loads((folder/'directions_opt13/seed0/manifest.json').read_text())
reference=meta['layers'][0]
state=torch.load(folder/'opt-1.3b/pytorch_model.bin',map_location='cpu',weights_only=True,mmap=True)
h=torch.load(ROOT/reference['moment_path'],map_location='cpu',weights_only=True)
w=state['model.decoder.layers.0.fc2.weight'].to('cuda')
score=w.float().abs()*h.diag().clamp_min(0).sqrt().to('cuda')
torch.cuda.synchronize();start=time.perf_counter()
pairs,diag=ria_pair_groups(score,batch=4,return_diagnostics=True)
torch.cuda.synchronize();seconds=time.perf_counter()-start
old={tuple(sorted(p)) for p in reference['pairs']};new={tuple(sorted(p)) for p in pairs}
result={'status':'completed','shape':list(score.shape),'seconds':seconds,
        'same_ordered_pairs_as_official':pairs==reference['pairs'],
        'same_unordered_pair_fraction':len(old&new)/len(old),'diagnostics':diag,
        'reference_moment_sha256':reference['moment_sha256'],'score_sha256':digest_tensor(score),
        'pairs':pairs,'source_sha256':hashlib.sha256((ROOT/'ccpack/pair_lsa.py').read_bytes()).hexdigest(),
        'timing_scope':'One matrix, run concurrently with the original calibration process; not an isolated speed benchmark.'}
(ROOT/'validation/results/pair_lsa_benchmark.json').write_text(json.dumps(result,indent=2))
print(json.dumps({k:v for k,v in result.items() if k!='pairs'}))
