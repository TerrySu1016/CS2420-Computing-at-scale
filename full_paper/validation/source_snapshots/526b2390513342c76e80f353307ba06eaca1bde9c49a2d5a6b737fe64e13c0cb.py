"""Build the three follow-up endpoints serially; do not inspect fresh data."""
import gc,json,sys,time,traceback
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch
from transformers import OPTForCausalLM
from validation.run_cheap_selection import build
from validation.run_conditional_packing import build as conditional_build
from validation.run_opt import CACHE
from validation.prepare_phase3 import digest
launch_path=ROOT/'validation/cheap_finalist_launch.json';launch=json.loads(launch_path.read_text())
for name,sha in {**launch['source_sha256'],**launch['asset_sha256']}.items():assert digest(ROOT/name)==sha,name
ledger=ROOT/launch['build_ledger'];torch.set_num_threads(4);torch.backends.cuda.matmul.allow_tf32=False
torch.backends.cudnn.allow_tf32=False
for config in launch['plans']:
    old=[json.loads(s) for s in ledger.read_text().splitlines()] if ledger.exists() else []
    if any(r['config']==config and r['status']=='completed' for r in old):continue
    torch.manual_seed(config['seed']);rec={'config':config,'launch_sha256':digest(launch_path),'started_utc':datetime.now(timezone.utc).isoformat()}
    try:
        model=OPTForCausalLM.from_pretrained(CACHE/'opt-125m',local_files_only=True,torch_dtype=torch.float16,attn_implementation='eager').eval().cuda()
        model.config.use_cache=False;torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
        builder=conditional_build if config['method'] in ['conditional_groups','obs_parallel'] else build
        rec['layers'],rec['hardware'],endpoint,rec['calibration_sha256']=builder(model,config,launch)
        rec['compression_seconds']=time.perf_counter()-start;rec['algorithm_seconds']=sum(r['seconds'] for r in rec['layers'])
        rec.update(endpoint_path=str(endpoint.relative_to(ROOT)),endpoint_sha256=digest(endpoint),status='completed',peak_MiB=torch.cuda.max_memory_allocated()/2**20)
        del model;gc.collect();torch.cuda.empty_cache()
    except Exception as e:rec.update(status='failed',error=repr(e),traceback=traceback.format_exc());traceback.print_exc()
    finally:
        rec['finished_utc']=datetime.now(timezone.utc).isoformat()
        with ledger.open('a') as f:f.write(json.dumps(rec)+'\n')
    print('BUILT',config,rec['status'],rec.get('compression_seconds'),flush=True)
    if rec['status']!='completed':raise RuntimeError('Failed build retained')
