"""Replay frozen identities and encoded constraints for the two local screens."""
import hashlib
import json
from pathlib import Path
import torch

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    torch.set_num_threads(4)
    audited=[]
    for name in ('conditional','polarity'):
        launch_path=HERE/f'{name}_launch.json'
        result_path=HERE/f'{name}_result.json'
        launch=json.loads(launch_path.read_text())
        result=json.loads(result_path.read_text())
        assert result['status']=='completed' and result['launch_sha256']==sha(launch_path)
        for relative,expected in launch['source_sha256'].items():
            assert sha(ROOT/relative)==expected,relative
        assert len(result['records'])==6
        for row in result['records']:
            path=Path(row['endpoint'])
            assert sha(path)==row['endpoint_sha256']
            state=torch.load(path,map_location='cpu',weights_only=True)
            w,c,p,k=(state[x] for x in ('weight','coefficients','pairs','codes'))
            assert torch.isfinite(w).all() and torch.isfinite(c).all()
            assert c.shape==k.shape==(len(w),w.shape[1]//2)
            assert torch.equal(p.flatten().sort().values,torch.arange(w.shape[1]))
            assert torch.all((k>=0)&(k<=3))
            d=torch.tensor(((1,0),(0,1),(1,1),(1,-1)),dtype=w.dtype)[k]
            assert torch.equal(w[:,p.flatten()],(c[...,None]*d).reshape(len(w),-1))
            if name=='polarity':
                extra=state['polarity_code']
                assert torch.all((extra==2)|(extra==3))
                assert torch.all((k<2)|(k==extra[None]))
            audited.append({'screen':name,'model':row['model'],'block':row['block'],
                            'endpoint_sha256':row['endpoint_sha256']})
    output={'passed':True,'audited_endpoints':len(audited),'source_sha256':sha(__file__),
            'scope':'Local endpoint bytes, current frozen source identities and encoded weight constraints; not a model re-evaluation.',
            'records':audited}
    (HERE/'followup_artifact_audit.json').write_text(json.dumps(output,indent=2)+'\n')
    print(json.dumps({k:v for k,v in output.items() if k!='records'}))


if __name__=='__main__':main()
