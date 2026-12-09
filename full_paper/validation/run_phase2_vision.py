"""Fixed-support contraction-layer recovery in the existing public vision pilot."""
from datetime import datetime,timezone
import gc
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import timm
import torch
from torch.utils.data import DataLoader
from torchvision import transforms
from torchvision.transforms import InterpolationMode
from validation.vision_data import Images
from validation.run_vision import evaluate
from ccpack.torch_methods import row_ls


def modules(model):
    return {n:m for n,m in model.named_modules() if n.endswith('mlp.fc2')}


@torch.no_grad()
def calibrate(model,loader):
    chosen=modules(model)
    h={n:torch.zeros((m.weight.shape[1],)*2,device='cuda') for n,m in chosen.items()}
    counts={n:0 for n in chosen}
    def hook(name):
        def collect(module,args,output):
            x=args[0]
            if isinstance(module,torch.nn.Conv2d):
                assert module.kernel_size==(1,1) and module.groups==1
                x=x.permute(0,2,3,1)
            x=x.reshape(-1,x.shape[-1]).float()
            h[name].addmm_(x.T,x);counts[name]+=len(x)
        return collect
    handles=[m.register_forward_hook(hook(n)) for n,m in chosen.items()]
    try:
        for i,(images,_,_) in enumerate(loader):
            model(images.to('cuda',non_blocking=True))
            if (i+1)%50==0:print('Calibration batch',i+1,flush=True)
    finally:
        for handle in handles:handle.remove()
    return {n:(matrix/counts[n]).cpu() for n,matrix in h.items()},counts


@torch.no_grad()
def prune(model,moments,method):
    records=[]
    for name,module in modules(model).items():
        w=module.weight.detach().reshape(module.weight.shape[0],-1).clone()
        h=moments[name].to('cuda')
        score=w.abs()*h.diag().clamp_min(0).sqrt()[None,:]
        grouped=score.reshape(w.shape[0],-1,2)
        keep=torch.zeros_like(grouped,dtype=torch.bool).scatter_(-1,grouped.argmax(-1,keepdim=True),True).reshape(w.shape)
        updated=row_ls(w,h,keep) if method=='fc2_fixed_exact_ls' else w*keep
        assert torch.all(keep.sum(1)==w.shape[1]//2) and torch.isfinite(updated).all() and torch.all(updated[~keep]==0)
        module.weight.copy_(updated.reshape(module.weight.shape))
        delta=updated-w
        records.append({'name':name,'shape':list(module.weight.shape),'eligible_weights':w.numel(),
                        'kept_weights':int(keep.sum()),'mask_sha256':hashlib.sha256(keep.cpu().numpy().tobytes()).hexdigest(),
                        'calibration_local_nmse':(torch.sum((delta@h)*delta)/torch.sum((w@h)*w).clamp_min(1e-20)).item()})
        print('Compressed',name,flush=True)
    return records


def main():
    torch.set_num_threads(4);torch.manual_seed(42)
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    protocol=json.loads((ROOT/'validation/phase2_vision_protocol.json').read_text())
    manifest_path=ROOT/'validation/vision_split_manifest.json';manifest=json.loads(manifest_path.read_text())
    root=ROOT/'.cache/proposalc/imagenetv2/images'
    cal=[str(root/r['path']) for r in manifest['calibration']]
    val=[str(root/r['path']) for r in manifest['evaluation']]
    assert len(cal)==2000 and len(val)==8000 and not set(cal)&set(val)
    transform=transforms.Compose([transforms.Resize(256,interpolation=InterpolationMode.BICUBIC),transforms.CenterCrop(224),transforms.ToTensor(),transforms.Normalize((.485,.456,.406),(.229,.224,.225))])
    loader_args=dict(batch_size=8,shuffle=False,num_workers=2,pin_memory=True,persistent_workers=True)
    cal_loader=DataLoader(Images(cal,transform),**loader_args)
    val_loader=DataLoader(Images(val,transform),**loader_args)
    assets=json.loads((ROOT/'validation/vision_assets_manifest.json').read_text())
    ledger=ROOT/'validation/results/phase2_vision.jsonl'
    for name in protocol['models']:
        moments=None
        for method in protocol['methods']:
            rows=[json.loads(l) for l in ledger.read_text().splitlines()] if ledger.exists() else []
            if any(r['model']==name and r['method']==method and r['status']=='completed' for r in rows):continue
            record={'started_utc':datetime.now(timezone.utc).isoformat(),'model':name,'method':method,
                    'model_revision':assets['models'][name],'dataset_revision':assets['dataset_revision'],
                    'split_manifest_sha256':hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
                    'code_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    'phase':'adaptive role-matched vision exploration','precision':'float32','calibration_images':2000}
            model=None
            try:
                model=timm.create_model(name,pretrained=False).eval()
                timm.models.load_checkpoint(model,str(ROOT/'.cache/proposalc/vision_models'/name/'model.safetensors'),strict=True)
                model.to('cuda');torch.cuda.reset_peak_memory_stats()
                assert len(modules(model))==(36 if name.startswith('convnext') else 12)
                if moments is None:
                    start=time.perf_counter();moments,counts=calibrate(model,cal_loader)
                    record['calibration_seconds']=time.perf_counter()-start
                    record['calibration_spatial_token_counts']=counts
                record['parameters']=sum(p.numel() for p in model.parameters())
                start=time.perf_counter();record['layers']=prune(model,moments,method)
                torch.cuda.synchronize();record['pruning_seconds']=time.perf_counter()-start
                record['eligible_weight_fraction']=sum(r['eligible_weights'] for r in record['layers'])/record['parameters']
                record['total_parameter_fraction_removed']=sum(r['eligible_weights']-r['kept_weights'] for r in record['layers'])/record['parameters']
                record.update(evaluate(model,val_loader))
                record['peak_allocated_MiB']=torch.cuda.max_memory_allocated()/2**20;record['status']='completed'
                print('RESULT',name,method,record['accuracy'],flush=True)
            except Exception as e:
                record.update(status='failed',error=repr(e),traceback=traceback.format_exc());traceback.print_exc()
            finally:
                record['finished_utc']=datetime.now(timezone.utc).isoformat()
                with ledger.open('a',encoding='utf-8') as f:f.write(json.dumps(record)+'\n')
                del model;gc.collect();torch.cuda.empty_cache()
            if record['status']!='completed':raise RuntimeError('Vision follow-up failed; see ledger')


if __name__=='__main__':main()
