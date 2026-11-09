"""Exploratory CNN/Transformer comparison using a held-out ImageNet-V2 partition."""
from datetime import datetime, timezone
import gc
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import numpy as np
import timm
import torch
from torch.utils.data import DataLoader
from torchvision import transforms
from torchvision.transforms import InterpolationMode
from validation.vision_data import Images, stratified_split

CACHE = ROOT/'.cache/proposalc'


def eligible(model):
    modules = {}
    for name, module in model.named_modules():
        if name == 'head' or name.startswith('head.') or name == 'head_dist': continue
        if isinstance(module,torch.nn.Linear) or (isinstance(module,torch.nn.Conv2d)
            and module.kernel_size == (1,1) and module.groups == 1):
            modules[name] = module
    return modules


@torch.no_grad()
def calibrate(model, loader):
    modules = eligible(model)
    stats = {n:torch.zeros(m.weight.shape[1],device='cuda') for n,m in modules.items()}
    count = {n:0 for n in modules}
    def hook(name):
        def collect(module, args, output):
            x = args[0].detach()
            if isinstance(module,torch.nn.Conv2d): x = x.permute(0,2,3,1)
            x = x.reshape(-1,x.shape[-1]).float()
            stats[name] += (x*x).sum(dim=0)
            count[name] += len(x)
        return collect
    handles = [m.register_forward_hook(hook(n)) for n,m in modules.items()]
    try:
        for i,(images,_,_) in enumerate(loader):
            model(images.to('cuda',non_blocking=True))
            if (i+1)%50 == 0: print('Calibration batch',i+1,flush=True)
    finally:
        for handle in handles: handle.remove()
    return {n:(value/count[n]).cpu() for n,value in stats.items()}


@torch.no_grad()
def prune(model, stats, method):
    records = []
    for name,module in eligible(model).items():
        weight = module.weight
        w = weight.reshape(weight.shape[0],-1)
        score = w.abs()
        if method != 'magnitude_row50': score = score * stats[name].to(w.device).sqrt()[None,:]
        if method == 'cc_fixed_1of2':
            if w.shape[1]%2: raise ValueError('Odd feature count')
            grouped = score.reshape(w.shape[0],-1,2)
            selected = grouped.argmax(dim=-1,keepdim=True)
            keep = torch.zeros_like(grouped,dtype=torch.bool).scatter_(-1,selected,True).reshape(w.shape)
        else:
            keep = torch.zeros_like(w,dtype=torch.bool)
            selected = torch.argsort(score,dim=-1,descending=True,stable=True)[:,:w.shape[1]//2]
            keep.scatter_(1,selected,True)
        weight.copy_((w*keep).reshape(weight.shape))
        assert torch.all(keep.sum(dim=1) == w.shape[1]//2)
        records.append({'name':name,'shape':list(weight.shape),'eligible_weights':w.numel(),
                        'kept_weights':int(keep.sum()),'input_channels_used':int(keep.any(dim=0).sum())})
    return records


@torch.no_grad()
def evaluate(model, loader):
    predictions, labels, correctness = [],[],[]
    loss_sum=0.
    started=time.perf_counter()
    for i,(images,target,index) in enumerate(loader):
        logits=model(images.to('cuda',non_blocking=True))
        targets=target.to('cuda',non_blocking=True)
        pred=logits.argmax(dim=1)
        loss_sum+=torch.nn.functional.cross_entropy(logits,targets,reduction='sum').item()
        predictions.extend(pred.cpu().tolist());labels.extend(target.tolist())
        correctness.extend((pred==targets).cpu().tolist())
        if (i+1)%100 == 0: print('Evaluation images',len(labels),'accuracy',np.mean(correctness),flush=True)
    torch.cuda.synchronize()
    return {'accuracy':float(np.mean(correctness)),'cross_entropy':loss_sum/len(labels),
            'images':len(labels),'predictions':predictions,'labels':labels,'correct':correctness,
            'evaluation_seconds':time.perf_counter()-started}


def main():
    torch.set_num_threads(4);torch.manual_seed(42)
    torch.backends.cuda.matmul.allow_tf32=False
    torch.backends.cudnn.allow_tf32=False
    protocol=json.loads((ROOT/'validation/vision_protocol.json').read_text())
    assets=json.loads((ROOT/'validation/vision_assets_manifest.json').read_text())
    root=CACHE/'imagenetv2/images'
    names=json.loads((root/'complete.json').read_text())['images']
    paths=[root/p for p in names]
    calibration,evaluation=stratified_split(paths)
    if len(calibration)!=2000 or len(evaluation)!=8000: raise ValueError('Unexpected split sizes')
    hashes={str(p):hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in calibration+evaluation}
    if {hashes[p] for p in calibration}&{hashes[p] for p in evaluation}:
        raise ValueError('Exact duplicate image content across splits')
    manifest={'protocol':protocol,'calibration':[{'path':str(Path(p).relative_to(root)),'sha256':hashes[p]} for p in calibration],
              'evaluation':[{'path':str(Path(p).relative_to(root)),'sha256':hashes[p]} for p in evaluation]}
    (ROOT/'validation/vision_split_manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    transform=transforms.Compose([transforms.Resize(256,interpolation=InterpolationMode.BICUBIC),
                                  transforms.CenterCrop(224),transforms.ToTensor(),
                                  transforms.Normalize((.485,.456,.406),(.229,.224,.225))])
    calibration_loader=DataLoader(Images(calibration,transform),batch_size=8,shuffle=False,
                                  num_workers=2,pin_memory=True,persistent_workers=True)
    evaluation_loader=DataLoader(Images(evaluation,transform),batch_size=8,shuffle=False,
                                 num_workers=2,pin_memory=True,persistent_workers=True)
    ledger=ROOT/'validation/results/vision_exploratory.jsonl'
    ledger.parent.mkdir(exist_ok=True)
    for name in protocol['models']:
        stats=None
        for method in protocol['methods']:
            record={'model':name,'method':method,'phase':'exploratory','dataset':'ImageNet-V2 MatchedFrequency held-out partition',
                    'model_revision':assets['models'][name],'dataset_revision':assets['dataset_revision'],
                    'started_utc':datetime.now(timezone.utc).isoformat(),'calibration_images':2000,
                    'precision':'float32','no_gradient_or_weight_retraining':True,
                    'code_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
            model=None
            try:
                torch.cuda.empty_cache();torch.cuda.reset_peak_memory_stats()
                model=timm.create_model(name,pretrained=False).eval()
                timm.models.load_checkpoint(model,str(CACHE/'vision_models'/name/'model.safetensors'),strict=True)
                model.to('cuda')
                record['parameters']=sum(p.numel() for p in model.parameters())
                modules=eligible(model)
                record['eligible_module_count']=len(modules)
                record['eligible_weight_fraction']=sum(m.weight.numel() for m in modules.values())/record['parameters']
                del modules
                if stats is None:
                    start=time.perf_counter(); stats=calibrate(model,calibration_loader)
                    record['calibration_seconds']=time.perf_counter()-start
                    stats_path=ROOT/'validation/results'/f'{name}_activation_second_moments.json'
                    stats_path.write_text(json.dumps({n:v.tolist() for n,v in stats.items()}),encoding='utf-8')
                record['activation_statistics_path']=f'validation/results/{name}_activation_second_moments.json'
                start=time.perf_counter()
                record['layers']=[] if method=='dense' else prune(model,stats,method)
                torch.cuda.synchronize();record['pruning_seconds']=time.perf_counter()-start
                print('Evaluating',name,method,flush=True)
                record.update(evaluate(model,evaluation_loader))
                record['peak_allocated_MiB']=torch.cuda.max_memory_allocated()/2**20
                record['status']='completed'
                print('RESULT',name,method,record['accuracy'],flush=True)
            except Exception as e:
                record.update(status='failed',error=repr(e),traceback=traceback.format_exc());traceback.print_exc()
            finally:
                record['finished_utc']=datetime.now(timezone.utc).isoformat()
                with ledger.open('a',encoding='utf-8') as f:f.write(json.dumps(record)+'\n')
                del model;gc.collect();torch.cuda.empty_cache()
            if record['status']!='completed': raise RuntimeError('Vision experiment failed; see ledger')


if __name__=='__main__':main()
