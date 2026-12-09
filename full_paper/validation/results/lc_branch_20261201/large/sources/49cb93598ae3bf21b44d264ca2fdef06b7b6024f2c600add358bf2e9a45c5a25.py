"""Wait for an explicitly delegated endpoint; never fit it concurrently."""
import hashlib,json,subprocess,time
from pathlib import Path


def maybe_import(args):
    out=Path(args.output)
    key=f'opt{args.model}_branch_r{args.rho:g}_s{args.seed}_{args.c_method}{args.points}'
    marker=out/'delegated'/(key+'.json')
    if not marker.exists():return False
    config={k:getattr(args,k) for k in ('model','seed','rho','c_method','points')}
    info=json.loads(marker.read_text());assert info['config']==config
    remote=info['remote'];deadline=time.monotonic()+7200
    target=out/(key+'.json')
    # Existing valid imported completion remains resumable.
    if target.exists() and json.loads(target.read_text()).get('status')=='completed':return True
    temp=out/(key+'.importing.json')
    while time.monotonic()<deadline:
        if not marker.exists():return False  # explicit cancellation before fitting
        result=subprocess.run(['gcloud','storage','cp',remote+'/'+key+'.json',str(temp),'--quiet'],
                              stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=90)
        if result.returncode==0:
            data=temp.read_bytes();r=json.loads(data)
            if r.get('status')=='completed':
                assert r['config']==config and r['upstream_commit']=='ab9e53acb92c9a2ee0cc478dafa9692283e51853'
                ep=out/r['endpoint_file'];assert ep.parent==out/'endpoints';ep.parent.mkdir(exist_ok=True)
                subprocess.run(['gcloud','storage','cp',remote+'/'+r['endpoint_file'],str(ep),'--quiet'],check=True,timeout=600)
                h=hashlib.sha256()
                with ep.open('rb') as f:
                    for b in iter(lambda:f.read(2**20),b''):h.update(b)
                assert h.hexdigest()==r['endpoint_sha256']
                subprocess.run(['gcloud','storage','rsync',remote+'/sources',str(out/'sources'),'--recursive','--quiet'],check=True,timeout=120)
                receipts=out/'import_receipts';receipts.mkdir(exist_ok=True)
                (receipts/(key+'.json')).write_text(json.dumps(dict(source=remote,record_sha256=hashlib.sha256(data).hexdigest(),
                    endpoint_sha256=h.hexdigest(),kind='completed exact preparation on second GPU; no duplicate fit'),indent=2)+'\n')
                temp.replace(target)
                print('IMPORTED DELEGATED ENDPOINT',key,flush=True);return True
        print('WAITING FOR DELEGATED ENDPOINT',key,flush=True);time.sleep(20)
    raise TimeoutError('Delegated endpoint did not finish within its bounded handoff')
