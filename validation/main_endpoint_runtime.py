"""Sealed-launch checks and endpoint restoration shared by main evaluations."""
import json
from pathlib import Path
import torch
from transformers import OPTForCausalLM
from validation.prepare_phase3 import digest
from validation.recovery_endpoints import restore_decoder_state
from validation.packed_endpoints import restore_packed_linears


def verified_launch(root, launchpath, evaluator_path):
    launch = json.loads(launchpath.read_text())
    mainpath = root / 'validation/main_confirmation_launch.json'
    if not mainpath.exists():
        raise RuntimeError('Final recipe must be sealed before any confirmation evaluation')
    main = json.loads(mainpath.read_text())
    if main.get('status') != 'frozen' or main.get('numerical_recipe_locked') is not True:
        raise RuntimeError('Main recipe is not frozen')
    assert main['seeds'] == [5, 6, 7]
    assert launch['status'] == 'frozen' and launch['study_stage'] == 'independent_confirmation'
    assert launch['parent_main_launch_sha256'] == digest(mainpath)
    for record in [main, launch]:
        for name, sha in {**record['source_sha256'], **record['asset_sha256']}.items():
            assert digest(root / name) == sha, name
    for source in [Path(__file__), evaluator_path]:
        assert any((root / name).resolve() == source.resolve() and sha == digest(source)
                   for name, sha in launch['source_sha256'].items()), str(source)
    expected = {p['name']: p for p in main['endpoint_plans']}
    actual = {p['name']: p for p in launch['plans']}
    assert len(expected) == len(main['endpoint_plans'])
    assert len(actual) == len(launch['plans']) and actual.keys() == expected.keys()
    for name, plan in actual.items():
        assert plan['design'] == expected[name], name
        assert plan['model_folder'] == expected[name]['model_folder']
        assert plan['model_folder'] in main['models']
        if expected[name]['method'] == 'dense':
            assert plan.get('endpoint_path') is None and expected[name]['seed'] is None
        else:
            assert expected[name]['seed'] in main['seeds']
            receipt = root / plan['construction_receipt_path']
            assert digest(receipt) == plan['construction_receipt_sha256']
            data = json.loads(receipt.read_text())
            assert data['status'] == 'completed' and data['parent_main_launch_sha256'] == digest(mainpath)
            assert data['design'] == expected[name]
            assert data['recipe_complete'] is True
            assert data['recovery_updates'] == expected[name]['recovery']['updates']
            assert data['endpoint_path'] == plan['endpoint_path']
            assert data['endpoint_sha256'] == plan['endpoint_sha256']
            assert digest(root / plan['endpoint_path']) == plan['endpoint_sha256']
    return main, launch


@torch.no_grad()
def load_endpoint(root, plan):
    folder = root / '.cache/proposalc' / plan['model_folder']
    assert digest(folder / 'pytorch_model.bin') == plan['base_weight_sha256']
    model = OPTForCausalLM.from_pretrained(folder, local_files_only=True,
        torch_dtype=torch.float16, attn_implementation='eager').eval()
    audit = {'model_folder': plan['model_folder'], 'topology': plan['topology']}
    if plan['topology'] == 'slice':
        from validation.slice_endpoints import restore_slice_state
        initial = plan['slice_initializer']
        path = root / initial['path']
        assert digest(path) == initial['sha256']
        state = torch.load(path, map_location='cpu', weights_only=True)
        restore_slice_state(model, state['state_dict'], initial['dimension'])
        del state
    else:
        assert plan['topology'] == 'standard'
    if plan.get('endpoint_path'):
        path = root / plan['endpoint_path']
        assert digest(path) == plan['endpoint_sha256']
        saved = torch.load(path, map_location='cpu', weights_only=True)
        if plan['endpoint_format'] == 'packed_linears':
            assert plan['topology'] == 'standard'
            audit['packed_support'] = restore_packed_linears(model, saved)
        else:
            assert plan['endpoint_format'] == 'decoder_state'
            state = saved['decoder_state']
            if plan['topology'] == 'slice':
                incompatible = model.load_state_dict(state, strict=False)
                assert not incompatible.unexpected_keys
                assert all(not n.startswith('model.decoder.layers.') for n in incompatible.missing_keys)
            else:
                audit['restored_topology'] = restore_decoder_state(model, state)
            if plan.get('support_parent'):
                support = plan['support_parent']
                path = root / support['path']
                assert digest(path) == support['sha256']
                masks = torch.load(path, map_location='cpu', weights_only=True)
                checks = 0
                for key, item in masks.items():
                    if isinstance(item, dict) and 'keep' in item:
                        weight = state[f'model.decoder.layers.{key}.weight']
                        assert weight.shape == item['keep'].shape
                        assert torch.all(weight[~item['keep']] == 0)
                        checks += 1
                assert checks > 0
                audit['preserved_support_layers'] = checks
        del saved
    else:
        assert plan['design']['method'] == 'dense'
    audit['decoder_linear_shapes'] = {f'{i}.{name}': list(module.weight.shape)
        for i, block in enumerate(model.model.decoder.layers)
        for name, module in block.named_modules() if isinstance(module, torch.nn.Linear)}
    assert all(torch.isfinite(p).all() for p in model.parameters())
    model.config.use_cache = False
    return model, audit
