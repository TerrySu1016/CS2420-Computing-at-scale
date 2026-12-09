"""Resume-safe LC jobs; raw losses, physical endpoints and immutable hashes."""
import argparse,contextlib,gc,hashlib,json,math,os,sys,time,traceback
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import torch
import pandas as pd
from transformers import AutoTokenizer,OPTForCausalLM
from ccpack.linear_combination import compress,LCLinear,decode
from ccpack.lc_reuse import compress_reusing_cc
from ccpack.axis_cc import compress_axis
from ccpack.moderate import partial_pairs,allocate_units
from ccpack.frontier import cc_counts,tile_cap
from ccpack.dual_ls import row_ls_dual
from ccpack.torch_methods import ria_groups
from ccpack.pair_lsa import ria_pair_groups
from validation.run_opt import evaluate,digest_tensor
from validation.run_phase3 import mean_kl

FAMILIES=['self_attn.k_proj','self_attn.v_proj','self_attn.q_proj','self_attn.out_proj','fc1','fc2']
ACTIVE=['fc2','self_attn.q_proj','self_attn.k_proj','self_attn.out_proj']
CACHE=ROOT/'.cache/proposalc'

def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(2**20),b''):h.update(b)
    return h.hexdigest()

def save(p,obj):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    t=p.with_suffix('.tmp');t.write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n',encoding='utf-8');t.replace(p)


@contextlib.contextmanager
def endpoint_lock(args):
    """Prevent duplicate cloud fits when CPU-heavy preparation is prefetched."""
    if os.name=='nt':
        yield
        return
    import fcntl
    directory=Path(args.output)/'.locks';directory.mkdir(parents=True,exist_ok=True)
    key=f'{args.model}_{args.method}_{args.rho:g}_{args.seed}_{args.points}_{args.refined}'
    with (directory/f'{key}.lock').open('a') as handle:
        deadline=time.monotonic()+7200
        while True:
            try:fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB);break
            except BlockingIOError:
                if time.monotonic()>deadline:raise TimeoutError('Endpoint prefetch lock expired')
                time.sleep(5)
        try:yield
        finally:fcntl.flock(handle,fcntl.LOCK_UN)

def resolve_old(p):return ROOT/str(p).replace('\\','/')

def sources(archive=None):
    names=['validation/lc_20261201/run.py','validation/lc_20261201/PROTOCOL.md',
           'ccpack/linear_combination.py','ccpack/moderate.py','ccpack/frontier.py',
           'ccpack/dual_ls.py','ccpack/torch_methods.py','ccpack/pair_lsa.py','ccpack/lc_reuse.py','ccpack/axis_cc.py','validation/run_opt.py']
    result={}
    if archive is not None:archive.mkdir(exist_ok=True)
    for n in names:
        data=(ROOT/n).read_bytes();digest=hashlib.sha256(data).hexdigest();result[n]=digest
        if archive is not None:
            destination=archive/(digest+Path(n).suffix)
            if not destination.exists():
                temporary=archive/(digest+f'.{os.getpid()}.tmp');temporary.write_bytes(data);temporary.replace(destination)
    return result

def allocate(model,rho,values):
    layers=model.config.num_hidden_layers;hidden=model.config.hidden_size
    dense=layers*12*(hidden//128)**2
    quantum=2*(hidden//128);cap=quantum*math.floor(dense*rho/quantum+1e-9)
    counts={f'{i}.{n}':4*hidden if n=='fc2' else hidden for i in range(layers) for n in FAMILIES}
    units=(dense-cap)//(hidden//128)
    for keys,limit in [([f'{i}.fc2' for i in range(layers)],2*hidden//128),
                       ([f'{i}.{n}' for i in range(layers) for n in ACTIVE[1:]],hidden//256)]:
        use=min(units,len(keys)*limit)
        selected=allocate_units([values[k] for k in keys],limit,use)[0]
        for k,u in zip(keys,selected):counts[k]-=128*u
        units-=use
    assert units==0
    return counts,cap,dense


@torch.no_grad()
def prepare(model,tokens,size,seed,work,use_existing=True):
    """Reuse pinned local moments; otherwise collect identical dense inputs."""
    if use_existing and size=='125m' and (CACHE/f'phase3/cache_seed{seed}.json').exists():
        meta=json.loads((CACHE/f'phase3/cache_seed{seed}.json').read_text())
        hp=resolve_old(meta['moment_path']);assert sha(hp)==meta['moment_sha256']
        assert meta['calibration_sha256']==digest_tensor(tokens)
        moments=torch.load(hp,map_location='cpu',weights_only=True)['h']
        values=json.loads((CACHE/f'phase3/sensitivity_seed{seed}.json').read_text())['values']
        return meta['pairs'],values,lambda i:{n:moments[f'{i}.{n}'] for n in ACTIVE},{'kind':'verified_historical','moment_sha256':meta['moment_sha256']}
    if use_existing and size=='350m' and (CACHE/f'phase4_opt350/seed{seed}/manifest.json').exists():
        d=CACHE/f'phase4_opt350/seed{seed}';meta=json.loads((d/'manifest.json').read_text())
        assert meta['calibration_sha256']==digest_tensor(tokens)
        for layer in meta['layers']:assert sha(resolve_old(layer['moment_path']))==layer['moment_sha256']
        pairs={f'{i}.{n}':r['pairs'][n] for i,r in enumerate(meta['layers']) for n in ACTIVE}
        values=json.loads((d/'sensitivity.json').read_text())['cc']
        return pairs,values,lambda i:torch.load(resolve_old(meta['layers'][i]['moment_path']),map_location='cpu',weights_only=True)['h'],{'kind':'verified_historical','manifest_sha256':sha(d/'manifest.json')}
    d=work/f'preparation_{size}_seed{seed}';d.mkdir(parents=True,exist_ok=True)
    meta_path=d/'manifest.json';meta=json.loads(meta_path.read_text()) if meta_path.exists() else {'calibration_sha256':digest_tensor(tokens),'pairs':{},'sensitivity':{},'moments':{}}
    assert meta['calibration_sha256']==digest_tensor(tokens)
    if len(meta['moments'])!=len(model.model.decoder.layers):
        print('Preparing dense moments',size,seed,flush=True);started=time.perf_counter()
        modules={f'{i}.{n}':b.get_submodule(n) for i,b in enumerate(model.model.decoder.layers) for n in ACTIVE}
        moments={k:torch.zeros((m.in_features,m.in_features),device='cuda') for k,m in modules.items()}
        def hook(key):
            def collect(module,args,out):
                x=args[0].reshape(-1,args[0].shape[-1]).float();moments[key].addmm_(x.T,x)
            return collect
        handles=[m.register_forward_hook(hook(k)) for k,m in modules.items()]
        try:
            for j,ids in enumerate(tokens):
                model.model(ids[None].to('cuda'),use_cache=False)
                if (j+1)%16==0:print('Calibration',j+1,flush=True)
        finally:
            for handle in handles:handle.remove()
        for i in range(len(model.model.decoder.layers)):
            hp=d/f'layer{i}.pt';torch.save({n:(moments[f'{i}.{n}']/tokens.numel()).cpu() for n in ACTIVE},hp)
            meta['moments'][str(i)]=dict(file=hp.name,sha256=sha(hp))
        meta['calibration_seconds']=time.perf_counter()-started;save(meta_path,meta)
        del moments;gc.collect();torch.cuda.empty_cache()
    def load(i):
        hp=d/meta['moments'][str(i)]['file'];assert sha(hp)==meta['moments'][str(i)]['sha256']
        return torch.load(hp,map_location='cpu',weights_only=True)
    # Optional old pair/sensitivity metadata keeps identical selection despite
    # recomputing moments on a different GPU. It is recorded, not hash-equated.
    template=ROOT/f'validation/lc_20261201/assets/{size}_seed{seed}.json'
    if template.exists():
        t=json.loads(template.read_text());assert t['calibration_sha256']==digest_tensor(tokens)
        meta['pairs'].update(t['pairs']);meta['sensitivity'].update(t['sensitivity']);meta['template_sha256']=sha(template)
    inputs=tokens[:4]
    if len(meta['sensitivity'])<len(model.model.decoder.layers)*4:
        teacher=[model(ids[None].to('cuda'),use_cache=False).logits[0,:-1].cpu() for ids in inputs]
    for i,b in enumerate(model.model.decoder.layers):
        moments=load(i)
        for n in ACTIVE:
            key=f'{i}.{n}';module=b.get_submodule(n)
            if key in meta['pairs'] and key in meta['sensitivity']:continue
            w=module.weight.detach().clone();h=moments[n].to('cuda')
            score=w.float().abs()*h.diag().clamp_min(0).sqrt()
            if key not in meta['pairs']:
                if size=='1.3b':
                    meta['pairs'][key],diagnostics=ria_pair_groups(score,batch=16,return_diagnostics=True)
                    meta.setdefault('pairing_diagnostics',{})[key]=diagnostics
                else:meta['pairs'][key],_=ria_groups(score,2,name=key,fast=False,lsa=True)
            if key not in meta['sensitivity']:
                _,keep=partial_pairs(score,meta['pairs'][key],w.shape[1]//2)
                updated=row_ls_dual(w,h,keep,batch_rows=8)
                try:module.weight.copy_(updated);meta['sensitivity'][key]=max(0.,mean_kl(model,teacher,inputs))
                finally:module.weight.copy_(w)
            save(meta_path,meta);print('Prepared',key,flush=True)
    meta['status']='completed';save(meta_path,meta)
    return meta['pairs'],meta['sensitivity'],load,{'kind':'new_dense_moments','manifest_sha256':sha(meta_path),'preparation':meta}


def load_model(size):
    location=os.environ.get('LC_MODEL_'+size.upper().replace('.','_'),str(CACHE/f'opt-{size}'))
    model=OPTForCausalLM.from_pretrained(location,torch_dtype=torch.float16,local_files_only=True,attn_implementation='eager').eval().to('cuda')
    model.config.use_cache=False
    return model,location


def prior_fits(out,config,preparation):
    """Reuse an identical layer fit across budgets, never across data/seeds."""
    candidates=[]
    for path in out.glob(f"opt{config['model']}_{config['method']}_r*_s{config['seed']}_g{config['points']}*.json"):
        r=json.loads(path.read_text())
        if r.get('status')!='completed':continue
        if any(r['config'][k]!=config[k] for k in ('model','method','seed','points','refined')):continue
        if r.get('preparation')!=preparation:continue
        if r['source_sha256']['ccpack/linear_combination.py']!=sha(ROOT/'ccpack/linear_combination.py'):continue
        if any(r['source_sha256'].get(n) not in (None,sha(ROOT/n)) for n in ('ccpack/lc_reuse.py','ccpack/axis_cc.py')):continue
        candidates.append((r,path))
    return candidates,{}


def reuse_fit(priors,loaded,key,count,keep,groups,out,device):
    mask_sha=digest_tensor(keep)
    for r,path in priors:
        info=next((d for d in r['layers'] if d['key']==key and d['packed_columns']==count and d['mask_sha256']==mask_sha),None)
        if info is None:continue
        ep=out/r['endpoint_file']
        if str(ep) not in loaded:
            assert sha(ep)==r['endpoint_sha256']
            loaded[str(ep)]=torch.load(ep,map_location='cpu',weights_only=True)
        e=loaded[str(ep)][key]
        expected_pairs=torch.tensor([g for g in groups if len(g)==2],dtype=torch.long)
        expected_singles=torch.tensor([g[0] for g in groups if len(g)==1],dtype=torch.long)
        assert torch.equal(e['pairs'],expected_pairs) and torch.equal(e['singles'],expected_singles)
        assert e['output_features']==keep.shape[0] and e['input_features']==keep.shape[1]
        result={k:v.to(device) if torch.is_tensor(v) else v for k,v in e.items()}
        details={**info,'fit_seconds':0.,'search_seconds':0.,'reused_identical_fit':True,
                 'reuse_source':path.name,'reuse_endpoint_sha256':r['endpoint_sha256']}
        return result,details
    return None


@torch.no_grad()
def job(args):
    torch.set_num_threads(4);torch.manual_seed(args.seed)
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    out=Path(args.output).resolve();out.mkdir(parents=True,exist_ok=True)
    config={'model':args.model,'seed':args.seed,'rho':args.rho,'method':args.method,'points':args.points,'refined':args.refined}
    key=f"opt{args.model}_{args.method}_r{args.rho:g}_s{args.seed}_g{args.points}"+('_refined' if args.refined else '')
    resultpath=out/f'{key}.json'
    if resultpath.exists() and json.loads(resultpath.read_text()).get('status')=='completed':
        print('Already complete',key,flush=True);return
    start=time.perf_counter()
    record=dict(config=config,started_utc=datetime.now(timezone.utc).isoformat(),status='running',
                source_sha256=sources(out/'sources'),no_gradient_retraining=True,development_only=True,
                gpu=torch.cuda.get_device_name(),torch=torch.__version__,batch_rows=args.batch_rows,precision='FP16 stream scale/pre-add and coefficients; FP32 LS; TF32 disabled')
    save(resultpath,record)
    try:
        model,location=load_model(args.model)
        tokenizer=AutoTokenizer.from_pretrained(location,use_fast=False,local_files_only=True)
        tokens=torch.load(CACHE/f'tokens/c4_seed{args.seed}_n128_t2048.pt',weights_only=True)
        c4=torch.load(CACHE/'tokens/c4_seed38_n64_t2048.pt',weights_only=True)
        wt=tokenizer('\n\n'.join(pd.read_parquet(CACHE/'wikitext2/validation.parquet')['text']),return_tensors='pt').input_ids
        record.update(calibration_sha256=digest_tensor(tokens),heldout_sha256=digest_tensor(c4),validation_sha256=digest_tensor(wt))
        shapes={f'{i}.{n}':list(b.get_submodule(n).weight.shape) for i,b in enumerate(model.model.decoder.layers) for n in FAMILIES}
        unchanged={n:list(p.shape) for n,p in model.named_parameters() if p.ndim==2 and (n=='lm_head.weight' or 'project_in.weight' in n or 'project_out.weight' in n)}
        # tied lm_head is omitted from named_parameters; count it explicitly
        unchanged['lm_head.weight']=list(model.lm_head.weight.shape)
        counts={k:s[1] for k,s in shapes.items()}
        details=[];endpoints={};torch.cuda.reset_peak_memory_stats()
        if args.method!='dense':
            pairs,values,load,provenance=prepare(model,tokens,args.model,args.seed,out/'cache',not args.fresh_moments)
            record['preparation']=provenance
            priors,loaded=prior_fits(out,config,provenance)
            cc_priors,cc_loaded=prior_fits(out,{**config,'method':'cc','points':41,'refined':False},provenance) if args.method=='lc' else ([],{})
            counts,cap,dense=allocate(model,args.rho,values)
            record['allocation']=counts;save(resultpath,record)
            begun=time.perf_counter()
            for i,b in enumerate(model.model.decoder.layers):
                moments=load(i)
                for n in ACTIVE:
                    keymod=f'{i}.{n}';module=b.get_submodule(n);w=module.weight.detach()
                    if counts[keymod]==w.shape[1]:continue
                    h=moments[n].to('cuda');score=w.float().abs()*h.diag().clamp_min(0).sqrt()
                    groups,keep=partial_pairs(score,pairs[keymod],counts[keymod])
                    cached=reuse_fit(priors,loaded,keymod,counts[keymod],keep,groups,out,w.device) if args.method!='cc_axis' else None
                    cc_reference=reuse_fit(cc_priors,cc_loaded,keymod,counts[keymod],keep,groups,out,w.device) if not cached else None
                    if args.method=='cc_axis':endpoint,info,keep=compress_axis(w,h,groups,keep,batch_rows=args.batch_rows)
                    elif cached:endpoint,info=cached
                    elif cc_reference:endpoint,info=compress_reusing_cc(w,h,groups,keep,*cc_reference,points=args.points,refined=args.refined,batch_rows=args.batch_rows)
                    else:endpoint,info=compress(w,h,groups,keep,points=args.points,refined=args.refined,method=args.method,batch_rows=args.batch_rows)
                    info.update(key=keymod,mask_sha256=digest_tensor(keep),effective_weight_sha256=digest_tensor(decode(endpoint)),
                                coefficient_sha256=digest_tensor(endpoint['coefficients']))
                    if args.method in ('cc','cc_axis'):
                        # Existing dense zero-weight execution, with the same fitted support.
                        module.weight.copy_(decode(endpoint).to(w.dtype))
                    else:
                        parent,_,leaf=n.rpartition('.');owner=b.get_submodule(parent) if parent else b
                        setattr(owner,leaf,LCLinear(endpoint,module.bias).eval())
                    endpoints[keymod]={k:v.cpu() if torch.is_tensor(v) else v for k,v in endpoint.items()}
                    if module.bias is not None:endpoints[keymod]['bias']=module.bias.detach().cpu()
                    details.append(info);print('Compressed',keymod,'mixed',info['mixed_cells'],'fallback',info['fallback_rows'],flush=True)
                record['layers']=details;save(resultpath,record)
            torch.cuda.synchronize();record['compression_seconds']=time.perf_counter()-begun
            record['search_seconds']=sum(r.get('search_seconds',0) for r in details)
            ep=out/'endpoints'/f'{key}.pt';ep.parent.mkdir(exist_ok=True)
            torch.save(endpoints,ep);record['endpoint_sha256']=sha(ep);record['endpoint_file']=str(ep.relative_to(out))
        dense=sum(math.ceil(m/128)*math.ceil(n/128) for m,n in shapes.values())
        tiles=sum(math.ceil(shapes[k][0]/128)*math.ceil(n/128) for k,n in counts.items())
        head=sum(math.ceil(m/128)*math.ceil(n/128) for m,n in unchanged.values())
        record['hardware']=dict(tiles=tiles,dense_tiles=dense,unchanged_linear_tiles=head,
                                whole_linear_tile_ratio=(tiles+head)/(dense+head),scope='All six decoder-block linear families; unchanged head and embedding projections included separately.',
                                block_shapes=shapes,unchanged_shapes=unchanged)
        save(resultpath,record)
        record['validation']=evaluate(model,wt,2048)
        record['c4_heldout']=evaluate(model,c4.reshape(1,-1),2048)
        record.update(status='completed',peak_allocated_MiB=torch.cuda.max_memory_allocated()/2**20)
        print('RESULT',config,record['validation']['ppl'],record['c4_heldout']['ppl'],flush=True)
    except Exception as e:
        record.update(status='failed',error=repr(e),traceback=traceback.format_exc());traceback.print_exc()
        raise
    finally:
        record.update(finished_utc=datetime.now(timezone.utc).isoformat(),total_seconds=time.perf_counter()-start)
        save(resultpath,record)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--model',choices=['125m','350m','1.3b'],required=True)
    p.add_argument('--seed',type=int,default=0);p.add_argument('--rho',type=float,default=.75)
    p.add_argument('--method',choices=['lc','cc','cc_axis','dense'],default='lc');p.add_argument('--points',type=int,default=41)
    p.add_argument('--refined',action='store_true');p.add_argument('--fresh-moments',action='store_true')
    p.add_argument('--batch-rows',type=int,default=8)
    p.add_argument('--output',default=str(ROOT/'validation/results/lc_20261201'))
    args=p.parse_args()
    with endpoint_lock(args):job(args)
