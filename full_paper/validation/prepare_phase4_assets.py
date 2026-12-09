"""Pinned second model and evaluation-tool source; no GPU use."""
from concurrent.futures import ThreadPoolExecutor
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from validation.prepare_assets import download,CACHE
REV='08ab08cc4b72ff5593870b5d527cf4230323703c'
EVAL='543617fef9ba885e87f8db8930fbbff1d4e2ca49'
files=['config.json','generation_config.json','merges.txt','vocab.json','tokenizer_config.json','special_tokens_map.json','pytorch_model.bin','LICENSE.md','README.md']
jobs=[(f'https://huggingface.co/facebook/opt-350m/resolve/{REV}/{p}',CACHE/'opt-350m'/p) for p in files]
jobs.append((f'https://github.com/EleutherAI/lm-evaluation-harness/archive/{EVAL}.zip',CACHE/'lm-eval-v0.4.4.zip'))
with ThreadPoolExecutor(max_workers=3) as pool: records=list(pool.map(lambda x:download(*x),jobs))
(ROOT/'validation/phase4_assets.json').write_text(json.dumps({'opt350m_revision':REV,'lm_eval_revision':EVAL,'lm_eval_tag':'v0.4.4','files':records},indent=2))
print('Assets complete',flush=True)
