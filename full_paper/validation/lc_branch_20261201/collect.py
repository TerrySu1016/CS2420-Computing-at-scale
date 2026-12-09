"""Download bounded result metadata, never caches or large endpoint tensors."""
import hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'validation/results/lc_branch_20261201'
GCLOUD='D:/Start_Up/google-cloud-sdk/bin/gcloud.ps1'


def main():
    for shard in ('small','large','seed2'):
        target=OUT/shard;target.mkdir(parents=True,exist_ok=True)
        remote='gs://fcsn-report-cc-research-20261121/runs/lc-branch-20261201-'+shard+'/output'
        with (target/'download.log').open('w') as log:
            result=subprocess.run(['powershell','-NoProfile','-File',GCLOUD,'storage','rsync',remote,str(target),
                        '--recursive','--exclude=.*cache/.*|.*endpoints/.*','--quiet','--project=fcsn-report'],stdout=log,stderr=subprocess.STDOUT)
        if result.returncode:print('Download not ready or failed; inspect',target/'download.log')
    # Publish completed delegated measurements locally as soon as their
    # payload-first upload completes. The master worker later imports the
    # identical records; this collection step never launches a fit.
    delegated=OUT/'seed2';master=OUT/'large'
    campaign=delegated/'campaign.json'
    if campaign.exists() and json.loads(campaign.read_text()).get('status')=='failed':
        raise RuntimeError('Delegated GPU queue failed; inspect seed2/campaign.json')
    for path in delegated.glob('opt*.json'):
        data=path.read_bytes();r=json.loads(data)
        if r.get('status')!='completed':continue
        assert r['config']['model']=='1.3b' and r['config']['seed']==2
        assert r['upstream_commit']=='ab9e53acb92c9a2ee0cc478dafa9692283e51853'
        (master/'sources').mkdir(exist_ok=True)
        for name,digest in r['source_sha256'].items():
            name=digest+Path(name).suffix;source=delegated/'sources'/name
            assert hashlib.sha256(source.read_bytes()).hexdigest()==digest
            destination=master/'sources'/name
            if not destination.exists():destination.write_bytes(source.read_bytes())
            assert hashlib.sha256(destination.read_bytes()).hexdigest()==digest
        destination=master/path.name
        if destination.exists():assert destination.read_bytes()==data
        else:
            temporary=destination.with_suffix('.collecting');temporary.write_bytes(data);temporary.replace(destination)
        receipts=master/'collection_receipts';receipts.mkdir(exist_ok=True)
        (receipts/path.name).write_text(json.dumps(dict(
            source='gs://fcsn-report-cc-research-20261121/runs/lc-branch-20261201-seed2/output/'+path.name,
            record_sha256=hashlib.sha256(data).hexdigest(),
            scope='Exact completed record collected before master queue import; no new fit.'),indent=2)+'\n')
    counts={s:sum(json.loads(p.read_text()).get('status')=='completed' for p in (OUT/s).glob('opt*.json')) for s in ('small','large')}
    print(json.dumps(counts))


if __name__=='__main__':main()
