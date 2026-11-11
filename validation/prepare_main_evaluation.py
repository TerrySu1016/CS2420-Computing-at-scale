"""Seal the complete endpoint evaluation family after independent construction."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation.prepare_phase3 import digest


def prepare(root=ROOT):
    mainpath = root / 'validation/main_confirmation_launch.json'
    if not mainpath.exists():
        raise RuntimeError('Freeze the main recipe and finish construction before sealing evaluation')
    main = json.loads(mainpath.read_text())
    assert main['status'] == 'frozen' and main['numerical_recipe_locked'] is True
    assert main['seeds'] == [5, 6, 7]
    destination = root / 'validation/main_endpoint_evaluation_launch.json'
    if destination.exists():
        raise RuntimeError('Preserve the existing evaluation launch')
    # The metadata seed list alone cannot prove that every family actually
    # declares all replicas. Check design coverage before reading receipts.
    assert main['models'] and len(set(main['models'])) == len(main['models'])
    families = {}
    for model in main['models']:
        dense = [p for p in main['endpoint_plans'] if p['model_folder'] == model and p['method'] == 'dense']
        assert len(dense) == 1 and dense[0]['seed'] is None
    for design in main['endpoint_plans']:
        if design['method'] != 'dense':
            key = (design['model_folder'], design['method'], json.dumps(design.get('initializer'), sort_keys=True),
                   json.dumps(design['recovery'], sort_keys=True))
            families.setdefault(key, []).append(design['seed'])
    assert all(sorted(seeds) == [5, 6, 7] for seeds in families.values()), 'Every declared family needs all three replicas'
    for name, sha in {**main['source_sha256'], **main['asset_sha256']}.items():
        assert digest(root / name) == sha, name
    required = [Path(__file__), ROOT / 'validation/main_endpoint_runtime.py',
                ROOT / 'validation/evaluate_main_endpoint_ppl.py',
                ROOT / 'validation/evaluate_main_endpoint_tasks.py',
                ROOT / 'validation/evaluate_confirmed_endpoint_tasks.py']
    for source in required:
        assert any((root / name).resolve() == source.resolve() and sha == digest(source)
                   for name, sha in main['source_sha256'].items()), str(source)
    plans, assets = [], dict(main['asset_sha256'])
    for design in main['endpoint_plans']:
        # Current fresh constructor supports the standard OPT topology.
        # A SliceGPT or recovered family requires its separately audited builder.
        assert design['model_folder'] in main['models']
        assert design['recovery']['updates'] == 0, 'No final recovery builder has been sealed in this path'
        folder = root / '.cache/proposalc' / design['model_folder']
        weights = folder / 'pytorch_model.bin'
        key = str(weights.relative_to(root))
        weight_sha = digest(weights)
        assert any((root / name).resolve() == weights.resolve() and sha == weight_sha
                   for name, sha in main['asset_sha256'].items()), 'Base model must be pinned before construction'
        assets[key] = weight_sha
        plan = {'name': design['name'], 'design': design, 'model_folder': design['model_folder'],
                'base_weight_sha256': weight_sha, 'topology': 'standard',
                'endpoint_path': None, 'endpoint_format': None}
        if design['method'] == 'dense':
            assert design['seed'] is None
        else:
            assert design['seed'] in main['seeds']
            path = root / 'validation/results/main_initializers' / (design['name'] + '.json')
            receipt = json.loads(path.read_text())
            assert receipt['status'] == 'completed' and receipt['design'] == design
            assert receipt['parent_main_launch_sha256'] == digest(mainpath)
            assert receipt['recipe_complete'] is True and receipt['recovery_updates'] == 0
            endpoint = root / receipt['endpoint_path']
            assert digest(endpoint) == receipt['endpoint_sha256']
            endpoint_format = receipt['construction']['endpoint_format']
            assert endpoint_format in ['packed_linears', 'decoder_state']
            plan.update(endpoint_path=receipt['endpoint_path'], endpoint_sha256=receipt['endpoint_sha256'],
                        endpoint_format=endpoint_format, construction_receipt_path=str(path.relative_to(root)),
                        construction_receipt_sha256=digest(path))
            assets[receipt['endpoint_path']] = receipt['endpoint_sha256']
            assets[str(path.relative_to(root))] = digest(path)
        plans.append(plan)
    assert len({p['name'] for p in plans}) == len(plans)
    launch = {'status': 'frozen', 'study_stage': 'independent_confirmation',
              'created_utc': datetime.now(timezone.utc).isoformat(),
              'parent_main_launch_sha256': digest(mainpath), 'plans': plans,
              'source_sha256': main['source_sha256'], 'asset_sha256': assets,
              'primary_metrics': main['task_primary_metrics'], 'num_fewshot': main['task_num_fewshot'],
              'task_manifest_sha256': main['task_manifest_sha256'],
              'no_quality_scores_read_to_create_launch': True}
    destination.write_text(json.dumps(launch, indent=2) + '\n')
    print('COMPLETE ENDPOINT EVALUATION FAMILY FROZEN', len(plans), digest(destination), flush=True)
    return launch


if __name__ == '__main__':
    prepare()
