"""Hold original-card endpoint locks while importing the second GPU's shard."""
import fcntl,hashlib,json,subprocess,time,traceback
from pathlib import Path
OUT=Path('/opt/cc-research/lc-20261201-opt350/output/followup13')
BUCKET='gs://fcsn-report-cc-research-20261121'
REMOTE=BUCKET+'/runs/lc-20261201-seed2/output/research'
PLANS=[(.75,'cc',41),(.75,'lc',41),(.875,'cc',41),(.875,'lc',41),(.9,'lc',41),(.75,'lc',1)]

def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(4*2**20),b''):h.update(b)
    return h.hexdigest()
def cp(src,dst,required=True):
    r=subprocess.run(['gcloud','storage','cp',str(src),str(dst),'--quiet'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=600)
    if required and r.returncode:raise RuntimeError(r.stderr.decode())
    return r.returncode==0
def write(p,obj):
    tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(obj,indent=2)+'\n');tmp.replace(p)

def main():
    locks={};state={'status':'locking','imported':[]};stage=OUT/'seed2_import';stage.mkdir(exist_ok=True)
    try:
        for rho,method,points in PLANS:
            name=f'opt1.3b_{method}_r{rho:g}_s2_g{points}'
            p=OUT/(name+'.json');assert not p.exists() or json.loads(p.read_text()).get('status')!='completed'
            lock=(OUT/'.locks'/f'1.3b_{method}_{rho:g}_2_{points}_False.lock').open('a')
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);locks[name]=lock
        state['status']='waiting_for_second_gpu';write(OUT/'seed2_bridge.json',state)
        sent90=False;deadline=time.monotonic()+6800
        while locks:
            if time.monotonic()>deadline:raise TimeoutError('Second-GPU bridge finite deadline')
            base='opt1.3b_cc_r0.9_s2_g41';p=OUT/(base+'.json')
            if not sent90 and p.exists() and json.loads(p.read_text()).get('status')=='completed':
                r=json.loads(p.read_text());assert sha(OUT/r['endpoint_file'])==r['endpoint_sha256']
                cp(OUT/r['endpoint_file'],BUCKET+'/inputs/lc-20261201/seed2-cc90/'+base+'.pt')
                cp(p,BUCKET+'/inputs/lc-20261201/seed2-cc90/'+base+'.json');sent90=True
            for name in list(locks):
                p=stage/(name+'.json')
                if not cp(REMOTE+'/'+name+'.json',p,required=False):continue
                r=json.loads(p.read_text());assert r['status']=='completed'
                endpoint=stage/(name+'.pt');cp(REMOTE+'/endpoints/'+name+'.pt',endpoint)
                assert sha(endpoint)==r['endpoint_sha256']
                endpoint.replace(OUT/r['endpoint_file']);p.replace(OUT/(name+'.json'))
                state['imported'].append(name);write(OUT/'seed2_bridge.json',state)
                locks.pop(name).close();print('IMPORTED',name,flush=True)
            time.sleep(20)
        state['status']='completed'
    except Exception as e:state.update(status='failed',error=repr(e),traceback=traceback.format_exc());raise
    finally:
        for handle in locks.values():handle.close()
        write(OUT/'seed2_bridge.json',state)

if __name__=='__main__':main()
