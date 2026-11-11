"""Audit actual frozen deployment state and its fixed cross-scale cost model."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys
import traceback
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import torch
from validation.main_endpoint_runtime import verified_launch, load_endpoint
from validation.main_endpoint_cost import packed_mapping_check, frozen_cost_rows
from validation.main_cost_layout import build_layout
from validation.perfect_service_oracle import perfect_service_rows
from validation.hardware_catalog_runtime import verify_catalog
from validation.prepare_phase3 import digest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--launch', required=True)
    parser.add_argument('--name', required=True)
    args = parser.parse_args()
    assert re.fullmatch('[a-z0-9_]+', args.name)
    launchpath = ROOT / args.launch
    mainlaunch, launch = verified_launch(ROOT, launchpath, Path(__file__))
    plan = next(p for p in launch['plans'] if p['name'] == args.name)
    contract = mainlaunch['hardware_cost_contract']
    assert contract['area_definition'] == 'post_repair_standard_cell_instance_area_excludes_whitespace_and_memories'
    assert contract['physical_die_side_um'] == 796
    catalogpath = ROOT / contract['catalog_path']
    assert digest(catalogpath) == contract['catalog_sha256']
    catalog = json.loads(catalogpath.read_text())
    hardware_audit = verify_catalog(ROOT, catalog)
    directory = ROOT / 'validation/results/main_endpoint_cost'
    directory.mkdir(exist_ok=True)
    destination = directory / f'{args.name}.json'
    if destination.exists():
        raise RuntimeError('Preserve prior independent cost audit')
    record = {'status': 'running', 'started_utc': datetime.now(timezone.utc).isoformat(),
              'design': plan['design'], 'evaluation_launch_sha256': digest(launchpath),
              'parent_main_launch_sha256': launch['parent_main_launch_sha256'],
              'catalog_sha256': contract['catalog_sha256'], 'quality_data_read': False,
              'new_gpu_inference': False, 'mapping_checks': {}, 'hardware_audit': hardware_audit}
    destination.write_text(json.dumps(record, indent=2) + '\n')
    try:
        torch.set_num_threads(4)
        model, record['deployment_audit'] = load_endpoint(ROOT, plan)
        assert plan['topology'] == 'standard'
        shapes = record['deployment_audit']['decoder_linear_shapes']
        heads = [b.self_attn.num_heads for b in model.model.decoder.layers]
        groups = {}
        platform = 'direct'
        if plan.get('endpoint_format') == 'packed_linears':
            platform = 'packed'
            saved = torch.load(ROOT / plan['endpoint_path'], map_location='cpu', weights_only=True)
            for key, item in saved.items():
                groups[key] = item['groups']
                record['mapping_checks'][key] = packed_mapping_check(item['weights'].float().numpy(),
                    item['keep'].numpy(), item['groups'])
            assert groups and len(groups) == len(record['deployment_audit']['packed_support'])
            del saved
        config = model.config.to_dict()
        layout = build_layout(config, shapes, groups, heads)
        if plan['design']['method'] != 'dense':
            receipt = json.loads((ROOT / plan['construction_receipt_path']).read_text())['construction']
            assert shapes == receipt['decoder_shapes'] and heads == receipt['heads_per_block']
            assert layout['decoder_tiles'] == receipt['decoder_tiles']
            assert receipt['support_cleanup_applied'] is False
        record.update(status='completed', layout=layout, decoder_shapes=shapes,
                      rows=frozen_cost_rows(layout, model_folder=plan['model_folder'], platform=platform,
                                            contract=contract, catalog=catalog),
                      interpretation='Measured 8x4 macro area times modeled 128x128 schedule; not whole-chip speed or energy.')
        if platform == 'packed':
            record['perfect_service_oracle_rows'] = perfect_service_rows(layout,
                model_folder=plan['model_folder'], contract=contract, catalog=catalog)
            record['perfect_service_oracle_is_empirical'] = False
            record['perfect_service_oracle_area_assumption'] = contract['oracle_area_assumption']
        record['area_definition'] = contract['area_definition']
        record['fixed_physical_die_side_um'] = contract['physical_die_side_um']
        for row in record['rows'] + record.get('perfect_service_oracle_rows', []):
            row['post_repair_standard_cell_area_um2'] = row['final_macro_area_um2']
            row['standard_cell_area_times_logical_cycles'] = row['macro_area_times_logical_cycles']
    except Exception as exc:
        record.update(status='failed', error=repr(exc), traceback=traceback.format_exc())
        traceback.print_exc()
    record['finished_utc'] = datetime.now(timezone.utc).isoformat()
    destination.write_text(json.dumps(record, indent=2) + '\n')
    if record['status'] != 'completed':
        raise RuntimeError('Independent endpoint cost failure retained')
    print('MAIN ENDPOINT COST AUDITED', args.name, layout['decoder_tiles'], flush=True)


if __name__ == '__main__':
    main()
