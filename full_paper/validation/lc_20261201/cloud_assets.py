"""Resolve pinned model assets into the same paths used by local jobs."""
import argparse,json,os
from pathlib import Path
from huggingface_hub import snapshot_download
p=argparse.ArgumentParser();p.add_argument('--model',required=True);a=p.parse_args()
root=Path(__file__).resolve().parents[2]
revisions={'125m':'27dcfa74d334bc871f3234de431e71c6eeba5dd6',
           '350m':'08ab08cc4b72ff5593870b5d527cf4230323703c',
           '1.3b':'3f5c25d0bc631cb57ac65913f76e22c2dfb61d62'}
location=snapshot_download('facebook/opt-'+a.model,revision=revisions[a.model],
    allow_patterns=['*.json','merges.txt','pytorch_model*.bin','*.safetensors'])
target=root/'.cache/proposalc'/('opt-'+a.model)
if not target.exists():target.symlink_to(location,target_is_directory=True)
print(json.dumps({'model':a.model,'revision':revisions[a.model],'location':location}))
