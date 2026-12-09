"""Create a curated, checksummed paper/data/source release after completion."""
import argparse,ast,hashlib,json,os,re,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'validation/results/lc_20261201'
DEST=ROOT/'output/releases/OneShot_LC_Transformer_2026-12-01.zip'
SKIP={'__pycache__','cache','endpoints','transport','.locks','seed2_import'}

def walk(directory,extensions):
    for base,dirs,names in os.walk(directory):
        dirs[:]=[d for d in dirs if d not in SKIP]
        for name in names:
            p=Path(base)/name
            if p.suffix.lower() in extensions:yield p

def closure(seeds):
    found=set();queue=list(seeds)
    while queue:
        p=queue.pop()
        if p in found or not p.is_file():continue
        found.add(p)
        for node in ast.walk(ast.parse(p.read_text(encoding='utf-8-sig'))):
            names=[]
            if isinstance(node,ast.Import):names=[x.name for x in node.names]
            if isinstance(node,ast.ImportFrom) and node.module:
                if node.level:
                    base=p.parent
                    for _ in range(node.level-1):base=base.parent
                    target=base/Path(*node.module.split('.'));names=[]
                    for candidate in (target.with_suffix('.py'),target/'__init__.py'):
                        if candidate.is_file():queue.append(candidate)
                else:names=[node.module]
            for name in names:
                if name.split('.')[0] not in ('ccpack','validation','hardware'):continue
                target=ROOT/Path(*name.split('.'))
                for candidate in (target.with_suffix('.py'),target/'__init__.py'):
                    if candidate.is_file():queue.append(candidate)
    return found

def collect_files():
    tests=[ROOT/'tests'/name for name in ('test_linear_combination.py','test_lc_pair_batch.py','test_lc_fit_reuse.py','test_lc_cc_reference.py','test_axis_cc.py')]
    files=closure([*(ROOT/'validation/lc_20261201').glob('*.py'),*tests])
    files.update((ROOT/'ccpack').glob('*.py'))
    files.update(walk(ROOT/'paper/lc_20261201',{'.tex','.bib','.md','.ps1','.pdf','.png'}))
    files.update(walk(ROOT/'validation/lc_20261201',{'.md','.json','.txt'}))
    # Result data and reproducible hardware netlists, not binary build trees.
    for name in ('array','array_mapped','array_physical','array_postphysical','bandwidth','column_cost','hardware_final','downstream','sources'):
        files.update(walk(OUT/name,{'.json','.jsonl','.csv','.md','.txt','.log','.py','.v','.sv','.tcl','.ys','.sdc'}))
    for name in ('research','followup13'):
        files.update(walk(OUT/'cloud350'/name,{'.json','.log','.py','.md','.txt'}))
    files.update(walk(OUT/'cloud_seed2',{'.json','.log','.py','.md','.txt'}))
    files.update(p for p in OUT.iterdir() if p.is_file() and p.suffix in ('.json','.csv','.md','.log','.txt'))
    for name in ('payload_manifest.json','payload_manifest_source.py','backup-status.json','environment.txt','handoff_runner.py','PROTOCOL.md'):
        p=OUT/'cloud350'/name
        if p.exists():files.add(p)
    summary=json.loads((OUT/'summary.json').read_text())
    files.update(ROOT/name for name in summary['source_sha256'])
    files.update((ROOT/'cluster/gcp').glob('lc*'))
    for name in ('lc_shared_frontend.sv','lc_systolic_tile.sv','cc_lc_column.sv','fp16_ws_tile.sv','frontend_flow.tcl'):
        files.add(ROOT/'hardware'/name)
    files.add(ROOT/'validation/results/hardware_frontend_v2/nangate_cells.v')
    vendor=ROOT/'.cache/proposalc/hardware'
    files.update(walk(vendor/'hardfloat/HardFloat-1/source',{'.v','.vi'}))
    files.add(vendor/'hardfloat/HardFloat-1/COPYING.txt')
    files.update(walk(vendor/'nangate45',{'.lib','.lef','.tcl','.md'}));files.add(vendor/'nangate45/LICENSE')
    files.add(ROOT/'validation/vendor/ria/lib/prune.py');files.update((ROOT/'validation/vendor/ria').glob('LICENSE*'))
    files.add(ROOT/'validation/lmeval_task_manifest.json');files.add(ROOT/'validation/phase3_holdout.json')
    files.add(ROOT/'.cache/proposalc/lm-eval-v0.4.4.zip')
    files.add(ROOT/'.cache/proposalc/wikitext2/validation.parquet')
    for seed in (0,1,2):
        for suffix in ('.json','.pt'):files.add(ROOT/f'.cache/proposalc/tokens/c4_seed{seed}_n128_t2048{suffix}')
        files.add(ROOT/f'.cache/proposalc/phase3/cache_seed{seed}.json')
        files.add(ROOT/f'.cache/proposalc/phase3/sensitivity_seed{seed}.json')
    for suffix in ('.json','.pt'):files.add(ROOT/f'.cache/proposalc/tokens/c4_seed38_n64_t2048{suffix}')
    files.add(ROOT/'output/pdf/OneShot_LC_Transformer_Paper_2026-12-01.pdf')
    missing=[str(p.relative_to(ROOT)) for p in files if not p.is_file()]
    assert not missing,{'missing_release_inputs':sorted(missing)}
    assert not any('ssh' in p.relative_to(ROOT).parts for p in files)
    return files

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--inventory',action='store_true');args=parser.parse_args()
    files=collect_files()
    if args.inventory:
        print(json.dumps({'files':len(files),'uncompressed_bytes':sum(p.stat().st_size for p in files),'missing_files':0}))
        return
    completion=json.loads((OUT/'completion.json').read_text());assert completion['status']=='completed',completion['status']
    payloads=json.loads((OUT/'payload_index.json').read_text());assert payloads['status']=='completed'
    test_log=(OUT/'final_numerical_tests.log').read_bytes()
    encoding='utf-16' if test_log.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig'
    assert '13 passed' in test_log.decode(encoding)
    review=json.loads((OUT/'pdf_review.json').read_text());assert review['status']=='passed'
    assert review['pdf_sha256']==hashlib.sha256((ROOT/review['pdf']).read_bytes()).hexdigest()
    # Junctions and execution handoffs must not leave referenced evidence out.
    for record in completion['quality_plans']:
        p=ROOT/record['source'];assert p in files
        assert hashlib.sha256(p.read_bytes()).hexdigest()==record['sha256']
    for directory,key in [('array_physical','lc'),('column_cost','format')]:
        data=json.loads((OUT/directory/'result.json').read_text())
        assert data['status']=='completed'
        for row in data['results']:
            name=f"lc{row[key]}" if directory=='array_physical' else f"r{row['rows']}_f{row[key]}"
            folder=OUT/directory/name
            for filename in ('mapped.v','physical.v','physical_metrics.json','physical.tcl'):
                assert folder/filename in files,(folder,filename)
            assert hashlib.sha256((folder/'mapped.v').read_bytes()).hexdigest()==row['mapped_sha256']
            assert json.loads((folder/'physical_metrics.json').read_text())==row['physical']
    for directory in ('array','bandwidth'):
        assert all(OUT/directory/f'lc{i}.txt' in files for i in (0,1,2))
    for source in json.loads((OUT/'sources/index.json').read_text())['records']:
        candidates=list((OUT/'sources').glob(source['sha256']+'.*'))
        assert source['available'] and len(candidates)==1 and candidates[0] in files
        assert hashlib.sha256(candidates[0].read_bytes()).hexdigest()==source['sha256']
    DEST.parent.mkdir(parents=True,exist_ok=True);temporary=DEST.with_suffix('.partial.zip');manifest=[]
    secret=re.compile(rb'-----BEGIN (?:OPENSSH |RSA |EC )?PRIVATE KEY-----|(?:ghp_|github_pat_|hf_)[A-Za-z0-9_]{24,}')
    with zipfile.ZipFile(temporary,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for p in sorted(files):
            data=p.read_bytes();name=p.relative_to(ROOT).as_posix()
            assert not secret.search(data),f'Possible credential in {name}'
            archive.writestr(name,data)
            manifest.append(dict(path=name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
        index=dict(files=manifest,completed_new_quality_endpoints=completion['new_quality_endpoints_completed'],
            verified_payload_backups=payloads['verified_backups'],scope='Paper, figures, scientific code, raw losses/task outputs/hardware results, frozen input tokens and open-source hardware IP. Pretrained weights and large encoded payloads are indexed separately.')
        archive.writestr('LC_RELEASE_MANIFEST.json',json.dumps(index,indent=2)+'\n')
        archive.writestr('README_LC_RELEASE.md','# One-shot LC study, December 1, 2026\n\nStart with [the reproduction guide](paper/lc_20261201/REPRODUCE.md), [the experiment report](validation/results/lc_20261201/REPORT.md), and [the paper PDF](output/pdf/OneShot_LC_Transformer_Paper_2026-12-01.pdf).\n\nEvery entry is checksummed in LC_RELEASE_MANIFEST.json. No credentials or pretrained model weights are included. Large encoded payloads and their verified GCS generations are listed in validation/results/lc_20261201/payload_index.json.\n')
    with zipfile.ZipFile(temporary) as archive:assert archive.testzip() is None
    temporary.replace(DEST)
    h=hashlib.sha256()
    with DEST.open('rb') as f:
        for b in iter(lambda:f.read(4*2**20),b''):h.update(b)
    receipt=dict(path=DEST.relative_to(ROOT).as_posix(),bytes=DEST.stat().st_size,sha256=h.hexdigest(),files=len(manifest),zip_crc_verified=True)
    (DEST.with_suffix('.json')).write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps(receipt))

if __name__=='__main__':main()
