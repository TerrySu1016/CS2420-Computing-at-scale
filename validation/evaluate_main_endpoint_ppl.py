"""Evaluate frozen independent endpoints; never choose a recipe from these scores."""
import argparse
from datetime import datetime, timezone
import importlib.metadata
import json
from pathlib import Path
import re
import sys
import traceback
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import torch
from validation.main_endpoint_runtime import verified_launch, load_endpoint
from validation.prepare_phase3 import digest
from validation.run_opt import digest_tensor, evaluate


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--launch', required=True)
    parser.add_argument('--name', required=True)
    args = parser.parse_args()
    assert re.fullmatch('[a-z0-9_]+', args.name)
    launchpath = ROOT / args.launch
    mainlaunch, launch = verified_launch(ROOT, launchpath, Path(__file__))
    plan = next(p for p in launch['plans'] if p['name'] == args.name)
    assert mainlaunch['ppl_evaluation_order'] == ['c4_confirmation', 'wikitext2_test', 'c4_official_validation']
    assert mainlaunch['quality_dense_ratio_limit'] == 1.10
    manifests = {
        'standard': ROOT / 'validation/standard_benchmark_data.json',
        'reserved': ROOT / 'validation/diverse_recovery_data.json',
    }
    for key, path in manifests.items():
        assert digest(path) == mainlaunch[f'{key}_evaluation_manifest_sha256']
    standard = json.loads(manifests['standard'].read_text())
    reserved = json.loads(manifests['reserved'].read_text())['groups']['confirmation']
    datasets = {'c4_confirmation': reserved, **standard['groups']}
    directory = ROOT / 'validation/results/main_endpoint_ppl'
    directory.mkdir(exist_ok=True)
    destination = directory / f'{args.name}.json'
    if destination.exists():
        raise RuntimeError('Preserve prior confirmation evaluation; do not overwrite failures')
    record = {'status': 'running', 'started_utc': datetime.now(timezone.utc).isoformat(),
              'design': plan['design'], 'endpoint_plan': plan,
              'evaluation_launch_sha256': digest(launchpath),
              'parent_main_launch_sha256': launch['parent_main_launch_sha256'],
              'stage': 'independent_confirmation', 'scores': {},
              'versions': {p: importlib.metadata.version(p) for p in ['torch', 'transformers', 'numpy']}}
    destination.write_text(json.dumps(record, indent=2) + '\n')
    try:
        torch.set_num_threads(4)
        torch.manual_seed(0)
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        model, record['deployment_audit'] = load_endpoint(ROOT, plan)
        model = model.cuda().eval()
        torch.cuda.reset_peak_memory_stats()
        for name in mainlaunch['ppl_evaluation_order']:
            group = datasets[name]
            path = ROOT / group['token_path']
            assert digest(path) == group['file_sha256']
            tokens = torch.load(path, map_location='cpu', weights_only=True)
            assert digest_tensor(tokens) == group['token_sha256']
            if name == 'c4_confirmation':
                assert list(tokens.shape) == [256, 2048]
                ids = [s['text_sha256'] for s in group['samples']]
                assert len(ids) == len(set(ids)) == 256
                unit = 'independent_document_window'
            else:
                assert list(tokens.shape) == group['shape']
                ids = None
                unit = 'concatenated_full_window_not_independent_document'
            # evaluate() resets attention on each full window. Flattening here
            # does NOT score boundary transitions between document rows.
            result = evaluate(model, tokens.reshape(1, -1), 2048)
            if name == 'c4_confirmation':
                assert result['windows'] == 256 and result['scored_tokens'] == 256 * 2047
                assert result['dropped_tail_tokens'] == 0
            else:
                assert result['windows'] == group['full_windows']
            record['scores'][name] = {**result, 'token_sha256': group['token_sha256'],
                'token_file_sha256': group['file_sha256'], 'unit': unit, 'unit_ids': ids}
            destination.write_text(json.dumps(record, indent=2) + '\n')
            print('MAIN PPL', args.name, name, result['ppl'], flush=True)
        record.update(status='completed', peak_allocated_MiB=torch.cuda.max_memory_allocated() / 2**20)
    except Exception as exc:
        record.update(status='failed', error=repr(exc), traceback=traceback.format_exc())
        traceback.print_exc()
    record['finished_utc'] = datetime.now(timezone.utc).isoformat()
    destination.write_text(json.dumps(record, indent=2) + '\n')
    if record['status'] != 'completed':
        raise RuntimeError('Confirmation evaluation failure preserved')


if __name__ == '__main__':
    main()
