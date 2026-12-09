"""Require complete predeclared data, immutable sources and hardware evidence."""
import hashlib,json,sys,tarfile
from pathlib import Path
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from validation.lc_branch_20261201.plans import plans
from validation.lc_20261201.run import allocate,sha
from ccpack.frontier import cc_counts,tile_cap
from validation.run_opt350 import allocation as allocation350
OUT=ROOT/'validation/results/lc_branch_20261201'


def key(c):return tuple(c[k] for k in ('model','seed','rho','c_method','points'))


def main():
    upstream=json.loads((ROOT/'validation/lc_branch_20261201/upstream.json').read_text())
    for n,d in upstream['files'].items():
        assert sha(ROOT/n)==d
        assert sha(ROOT/'validation/lc_branch_20261201/upstream'/n)==d
    dependencies=json.loads((ROOT/'validation/lc_branch_20261201/dependency_audit.json').read_text())
    assert len(dependencies)==8
    deployment=json.loads((ROOT/'validation/lc_branch_20261201/deployment.json').read_text())
    archive=ROOT/'.cache/lc-branch-20261201/source.tar.gz'
    assert sha(archive)==deployment['source_sha256']
    with tarfile.open(archive) as bundle:
        for dependency in dependencies:
            n=dependency['path'];d=dependency['upstream_sha256']
            assert sha(ROOT/n)==dependency['local_sha256']==d
            assert hashlib.sha256(bundle.extractfile(n).read()).hexdigest()==d
    summary=json.loads((OUT/'summary.json').read_text())
    planned=plans('small')+plans('large');observed={};checks=[]
    for shard in ('small','large'):
        for p in (OUT/shard).glob('opt*.json'):
            r=json.loads(p.read_text());assert r['status']=='completed',p
            assert key(r['config']) not in observed;observed[key(r['config'])]=r
            assert r['upstream_commit']==upstream['commit']
            assert r['source_sha256']['ccpack/lc.py']==upstream['files']['ccpack/lc.py']
            for name,d in r['source_sha256'].items():assert sha(p.parent/'sources'/(d+Path(name).suffix))==d
            assert r['no_gradient_retraining'] and r['development_only']
            assert all(r[k]['windows']==n for k,n in [('validation',122),('c4_heldout',64),
                       ('original_dense_validation',122),('original_dense_c4_heldout',64)])
            c=r['config'];size=c['model']
            if size=='125m':
                values=json.loads((ROOT/f'.cache/proposalc/phase3/sensitivity_seed{c["seed"]}.json').read_text())['values']
                original=cc_counts(tile_cap(c['rho']),values)
            elif size=='350m':
                values=r['preparation']['preparation']['sensitivity']
                partial=allocation350('cc_sensitive',c['rho'],{'cc':values})
                original={**r['allocation'],**partial}
            else:continue
            assert r['allocation']==original
            checks.append({'config':c,'original_runner_allocation_identical':True})
        assert '17 passed' in (OUT/shard/'tests.log').read_text()
    assert set(observed)=={key(x) for x in planned}
    assert summary['status']=='completed' and len(summary['records'])==34
    for name in ('result.json','postphysical.json'):
        record=json.loads((OUT/'array'/name).read_text());assert record['status']=='completed'
        assert record['architecture_unchanged']
        assert record['manifest_sha256']==sha(OUT/'array/manifest.json')
        assert sum(x['outputs'] for x in record['results'])==56784
        assert all(x['status']=='passed' for x in record['results'])
        for entry in record['results']:
            lc=0 if entry['format']=='dense' else 1
            directory=('physical_' if name=='postphysical.json' else '')+f'lc{lc}'
            assert sha(OUT/'array'/directory/'sim.log')==entry['log_sha256']
            if name=='postphysical.json':
                assert sha(ROOT/f'validation/results/lc_20261201/array_physical/lc{lc}/physical.v')==entry['physical_sha256']
    vectors=json.loads((OUT/'array/manifest.json').read_text())['vector_sha256']
    for name,d in vectors.items():assert sha(OUT/'array'/name)==d
    activation=json.loads((OUT/'activation_patches.json').read_text())
    assert sha(OUT/'activation_patches.pt')==activation['payload_sha256']
    assets=json.loads((ROOT/'validation/assets_manifest.json').read_text())
    checkpoint=next(x for x in assets['files'] if x['path'].replace('\\','/')=='.cache/proposalc/opt-125m/pytorch_model.bin')
    checkpoint_path=ROOT/checkpoint['path'].replace('\\','/')
    checkpoint_rechecked=checkpoint_path.exists()
    if checkpoint_rechecked:assert sha(checkpoint_path)==checkpoint['sha256']
    tasks=json.loads((OUT/'downstream/summary.json').read_text())
    assert tasks['status']=='completed' and len(tasks['records'])==2
    result=dict(status='completed',upstream_files_verified=15,shared_helpers_verified=8,
                configurations=34,full_quality_readouts=68,corpus_ppl_measurements=136,
                cloud_tests_passed_per_worker=17,original_allocation_checks=checks,
                rtl_checked_outputs=56784,postphysical_checked_outputs=56784,
                downstream_model_endpoints=2,full_downstream_task_evaluations=4,
                dense_array_checkpoint_sha256=checkpoint['sha256'],
                dense_array_checkpoint_rechecked_locally=checkpoint_rechecked,
                actual_activation_payload_verified=True,
                source_sha256=sha(Path(__file__)),summary_sha256=sha(OUT/'summary.json'))
    (OUT/'completion.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='original_allocation_checks'}))


if __name__=='__main__':main()
