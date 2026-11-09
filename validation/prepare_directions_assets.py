"""Download public pinned OPT-1.3B and primary papers, no remote code execution."""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from validation.prepare_assets import download,CACHE

if __name__=='__main__':
    plan=json.loads((ROOT/'validation/directions_opt13_asset_plan.json').read_text())
    names=['config.json','generation_config.json','merges.txt','vocab.json',
           'tokenizer_config.json','special_tokens_map.json','pytorch_model.bin','LICENSE.md','README.md']
    jobs=[(f"https://huggingface.co/facebook/opt-1.3b/resolve/{plan['revision']}/{n}",CACHE/'opt-1.3b'/n) for n in names]
    jobs += [('https://arxiv.org/pdf/2310.02065',CACHE/'papers/venom_2310.02065.pdf'),
             ('https://arxiv.org/pdf/2008.13006',CACHE/'papers/tilewise_2008.13006.pdf')]
    with ThreadPoolExecutor(max_workers=3) as pool:
        files=list(pool.map(lambda x:download(*x),jobs))
    (ROOT/'validation/directions_assets.json').write_text(json.dumps({'model_revision':plan['revision'],'files':files},indent=2))
    print('Directions assets complete.',flush=True)
