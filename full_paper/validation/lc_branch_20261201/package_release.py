"""Curate a self-checking supplement with data, source, paper and RTL evidence."""
import hashlib,json,re,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from validation.lc_20261201.summarize import collect
OUT=ROOT/'validation/results/lc_branch_20261201'
STEM='LC_Branch_Replication_2026-12-01'


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    assert json.loads((OUT/'completion.json').read_text())['status']=='completed'
    payloads=json.loads((OUT/'payload_index.json').read_text())
    assert payloads['status']=='completed' and payloads['endpoint_objects']==34
    review=json.loads((OUT/'pdf_review.json').read_text());assert review['status']=='passed'
    pdf=ROOT/'output/pdf/OneShot_LC_Transformer_Paper_Branch_2026-12-01.pdf'
    assert sha(pdf)==review['pdf_sha256']
    chosen=set()
    def add(p):
        p=Path(p)
        if p.is_file():chosen.add(p)
    def tree(directory,suffixes=None):
        for p in directory.rglob('*'):
            if '__pycache__' not in p.parts and p.is_file() and (suffixes is None or p.suffix in suffixes):add(p)
    tree(ROOT/'validation/lc_branch_20261201',{'.py','.md','.json','.sh','.ps1'})
    for n in json.loads((ROOT/'validation/lc_branch_20261201/upstream.json').read_text())['files']:
        add(ROOT/n)
    tree(ROOT/'validation/lc_20261201',{'.py','.md','.json','.txt'})
    tree(ROOT/'ccpack',{'.py'})
    for p in (ROOT/'validation').glob('*'):
        if p.suffix=='.py':add(p)
    for n in ('assets_manifest.json','phase3_protocol.json','phase3_holdout.json','phase4_assets.json',
              'lmeval_task_manifest.json','slice_assets_manifest.json','slice_revision.json'):
        add(ROOT/'validation'/n)
    add(ROOT/'.cache/proposalc/lm-eval-v0.4.4.zip')
    for p in (ROOT/'tests').glob('*lc*.py'):add(p)
    for p in (ROOT/'tests').glob('test_linear_combination.py'):add(p)
    for p in (ROOT/'cluster/gcp').glob('lc_branch*'):add(p)
    tree(ROOT/'hardware',{'.sv','.py'})
    for p in OUT.rglob('*'):
        if 'endpoints' not in p.relative_to(OUT).parts and p.suffix in ('.json','.jsonl','.md','.csv','.log','.txt','.py','.pdf','.png','.sv','.pt'):add(p)
    # Complete numerical reference closure used by the summary collector.
    _,sources=collect()
    for n in sources:add(ROOT/n)
    task_summary=json.loads((OUT/'downstream/summary.json').read_text())
    for n in task_summary['source_sha256']:add(ROOT/n)
    for seed in range(3):
        for n in (f'cache_seed{seed}.json',f'sensitivity_seed{seed}.json'):add(ROOT/'.cache/proposalc/phase3'/n)
    tree(ROOT/'.cache/proposalc/hardware/hardfloat/HardFloat-1',{'.v','.vi','.txt'})
    add(ROOT/'.cache/proposalc/hardware/nangate45/LICENSE')
    add(ROOT/'.cache/proposalc/hardware/nangate45/README.md')
    add(ROOT/'validation/results/hardware_frontend_v2/nangate_cells.v')
    for n in ('array','array_postphysical'):
        add(ROOT/f'validation/results/lc_20261201/{n}/result.json')
    add(ROOT/'validation/results/lc_20261201/array_physical/result.json')
    for lc in (0,1):add(ROOT/f'validation/results/lc_20261201/array_physical/lc{lc}/physical.v')
    add(ROOT/'validation/results/lc_20261201/HARDWARE_REPORT.md')
    add(ROOT/'validation/results/lc_20261201/bandwidth_area_time.csv')
    add(ROOT/'validation/results/lc_20261201/REPORT.md')
    for n in ('lc_20261201','lc_branch_20261201'):tree(ROOT/'paper'/n,{'.tex','.bib','.pdf','.png','.md'})
    add(ROOT/'requirements-validation.txt')
    add(pdf);add(ROOT/'.cache/lc-branch-20261201/source.tar.gz')
    for p in chosen:
        rel=p.relative_to(ROOT).as_posix()
        assert not any(x in rel.lower() for x in ('ed25519','.env','ssh-keys','credential')),(rel,'unexpected secret path')
        if p.suffix in ('.py','.json','.md','.txt','.sh','.ps1'):
            b=p.read_bytes();assert not re.search(rb'^-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----\r?$',b,re.MULTILINE),rel
    entries=[{'path':p.relative_to(ROOT).as_posix(),'bytes':p.stat().st_size,'sha256':sha(p)} for p in sorted(chosen)]
    manifest=dict(status='completed',format='Imported-LC supplemental data and full updated paper',files=entries,
                  encoded_weights='Excluded from ZIP; SHA256 and private GCS addresses are recorded per endpoint.',
                  prior_reference_release_sha256='51b29ae651e1223178e98f75d92c6ab1a370d7b21946584e0c733583eee14ac2')
    target=ROOT/'output/releases'/(STEM+'.zip');target.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(chosen):z.write(p,p.relative_to(ROOT).as_posix())
        z.writestr('BRANCH_RELEASE_MANIFEST.json',json.dumps(manifest,indent=2)+'\n')
    with zipfile.ZipFile(target) as z:assert z.testzip() is None
    receipt=dict(status='completed',file_count=len(entries),bytes=target.stat().st_size,sha256=sha(target),pdf_sha256=sha(pdf))
    target.with_suffix('.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps(receipt))


if __name__=='__main__':main()
