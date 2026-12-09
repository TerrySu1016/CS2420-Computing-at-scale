"""Full-model development follow-up; no reuse of the independent main data."""
import argparse
import json
from pathlib import Path
import sys
import time
import traceback
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import pandas as pd
import torch
from transformers import AutoTokenizer, OPTForCausalLM
from ccpack.chain_cc import nested_four_blocks, drop_one_ls
from ccpack.conditional_packing import conditional_packing
from ccpack.moderate import partial_pairs
from validation.novelty_reopen.run_row_exception_screen import HERE, now, nmse
from validation.prepare_phase3 import digest
from validation.provenance import snapshot
from validation.run_opt import CACHE, digest_tensor, evaluate


def freeze():
    path = HERE/'chain_models_launch.json'
    if path.exists():
        raise RuntimeError('Preserve existing launch')
    parent_path = HERE/'chain_launch.json'
    parent = json.loads(parent_path.read_text())
    screen_path = HERE/'chain_result.json'
    screen = json.loads(screen_path.read_text())
    assert screen['status'] == 'completed' and screen['decision']['promote_to_whole_model_pilot']
    sources = dict(parent['source_sha256'])
    sources.update(snapshot([Path(__file__), HERE/'CHAIN_MODEL_PROTOCOL.md']))
    assets = dict(parent['asset_sha256'])
    paths = [CACHE/'wikitext2/validation.parquet']
    for model in ['opt-125m', 'opt-350m']:
        meta = json.loads((ROOT/parent['moment_manifests'][model]).read_text())
        if model == 'opt-350m':
            paths += [ROOT/layer['moment_path'] for layer in meta['layers']]
        for name in ['tokenizer_config.json', 'special_tokens_map.json', 'vocab.json', 'merges.txt']:
            p = CACHE/model/name
            if p.exists():
                paths.append(p)
    assets.update({str(p.relative_to(ROOT)): digest(p) for p in paths})
    launch = {'created_utc': now(), 'status': 'frozen', 'development_only': True,
              'parent_launch_sha256': digest(parent_path), 'screen_result_sha256': digest(screen_path),
              'source_sha256': sources, 'asset_sha256': assets,
              'moment_manifests': parent['moment_manifests'],
              'development_manifest': parent['development_manifest'],
              'models': ['opt-125m', 'opt-350m'], 'scope': 'All FC2 projections only',
              'retained_fraction': 0.75, 'calibration_seed': 0, 'gradient_updates': 0,
              'methods': ['dense', 'disjoint_obs_two', 'nested_chain_two', 'contiguous_three_four'],
              'gate': {'dense_ppl_ratio_max': 1.10,
                       'strictly_lower_than_original_and_contiguous_every_dataset_and_model': True}}
    path.write_text(json.dumps(launch, indent=2)+'\n', encoding='utf-8')
    print('FROZEN', digest(path), flush=True)


def decision(records, launch):
    rows = []
    for model in launch['models']:
        lookup = {r['method']: r for r in records if r['model'] == model}
        for dataset in ['wikitext_validation', 'c4_development']:
            vals = {method: row[dataset]['ppl'] for method, row in lookup.items()}
            rows.append({'model': model, 'dataset': dataset, 'ppl': vals,
                         'candidate_over_dense': vals['nested_chain_two']/vals['dense'],
                         'candidate_over_original_cc': vals['nested_chain_two']/vals['disjoint_obs_two'],
                         'candidate_over_contiguous': vals['nested_chain_two']/vals['contiguous_three_four'],
                         'pass': vals['nested_chain_two'] <= launch['gate']['dense_ppl_ratio_max']*vals['dense']
                                 and vals['nested_chain_two'] < vals['disjoint_obs_two']
                                 and vals['nested_chain_two'] < vals['contiguous_three_four']})
    return {'development_usefulness_gate_passed': all(r['pass'] for r in rows), 'rows': rows,
            'publication_main_result_established': False, 'novel_method_established': False,
            'net_hardware_gain_established': False, 'independent_confirmation': False}


@torch.no_grad()
def run():
    launch_path = HERE/'chain_models_launch.json'
    launch = json.loads(launch_path.read_text())
    for path, sha in {**launch['source_sha256'], **launch['asset_sha256']}.items():
        if digest(ROOT/path) != sha:
            raise RuntimeError(f'Frozen dependency changed: {path}')
    dest, endpoint_dir = HERE/'chain_models_result.json', CACHE/'chain_models'
    if dest.exists() or endpoint_dir.exists():
        raise RuntimeError('Preserve existing attempt/results')
    endpoint_dir.mkdir(parents=True)
    torch.set_num_threads(4)
    torch.manual_seed(0)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    result = {'started_utc': now(), 'status': 'running', 'launch_sha256': digest(launch_path),
              'development_only': True, 'gradient_updates': 0, 'records': [],
              'hardware_measured': False, 'torch_version': torch.__version__,
              'allow_fp16_reduced_precision_reduction': torch.backends.cuda.matmul.allow_fp16_reduced_precision_reduction}
    def write():
        dest.write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    write()
    start = time.perf_counter()
    try:
        c4 = torch.load(ROOT/launch['development_manifest']['token_path'], map_location='cpu', weights_only=True)
        assert digest_tensor(c4) == launch['development_manifest']['token_sha256']
        assert list(c4.shape) == [64, 2048]
        for model_name in launch['models']:
            tokenizer = AutoTokenizer.from_pretrained(CACHE/model_name, local_files_only=True, use_fast=False)
            wt = tokenizer('\n\n'.join(pd.read_parquet(CACHE/'wikitext2/validation.parquet')['text']),
                           return_tensors='pt').input_ids
            meta = json.loads((ROOT/launch['moment_manifests'][model_name]).read_text())
            all_h = (torch.load(ROOT/meta['moment_path'], map_location='cpu', weights_only=True)['h']
                     if model_name == 'opt-125m' else None)
            for method in launch['methods']:
                print('MODEL START', model_name, method, flush=True)
                record = {'model': model_name, 'method': method, 'layers': [],
                          'wikitext_validation_token_sha256': digest_tensor(wt),
                          'c4_development_token_sha256': digest_tensor(c4),
                          'same_calibration_seed': 0, 'status': 'running'}
                model = OPTForCausalLM.from_pretrained(CACHE/model_name, local_files_only=True,
                        torch_dtype=torch.float16, attn_implementation='eager').eval().cuda()
                model.config.use_cache = False
                torch.cuda.reset_peak_memory_stats()
                begin = time.perf_counter()
                saved = {}
                if method != 'dense':
                    for index, block in enumerate(model.model.decoder.layers):
                        key, layer = f'{index}.fc2', block.fc2
                        w = layer.weight.detach().clone()
                        if all_h is not None:
                            h, pairs = all_h[key].cuda(), meta['pairs'][key]
                        else:
                            info = meta['layers'][index]
                            h = torch.load(ROOT/info['moment_path'], map_location='cpu', weights_only=True)['h']['fc2'].cuda()
                            pairs = info['pairs']['fc2']
                        count = 3*w.shape[1]//4
                        blocks = None
                        fit_start = time.perf_counter()
                        if method == 'disjoint_obs_two':
                            updated, keep, groups, _, audit = conditional_packing(w, h, pairs, count, 'obs_parallel')
                        else:
                            groups, _ = partial_pairs(w.float().abs()*h.diag().clamp_min(0).sqrt(), pairs, count)
                            blocks = (torch.arange(w.shape[1], device=w.device).reshape(-1, 4)
                                      if method == 'contiguous_three_four' else nested_four_blocks(groups, w.shape[1], w.device))
                            updated, keep, audit = drop_one_ls(w, h, blocks, fits=2)
                        torch.cuda.synchronize()
                        assert torch.all(keep.sum(1) == count) and torch.isfinite(updated).all()
                        layer.weight.copy_(updated)
                        record['layers'].append({'key': key, 'retained_per_row': count, 'original_shape': list(w.shape),
                            'mask_sha256': digest_tensor(keep), 'weight_sha256': digest_tensor(updated),
                            'calibration': nmse(w, updated, h), 'seconds': time.perf_counter()-fit_start,
                            'diagnostics': audit})
                        saved[key] = {'weight': updated.cpu(), 'keep': keep.cpu(), 'groups': groups,
                                      'blocks': None if blocks is None else blocks.cpu()}
                        print('MODEL LAYER', model_name, method, index, flush=True)
                        del updated, w, h
                    path = endpoint_dir/f'{model_name}_{method}.pt'
                    torch.save(saved, path)
                    record.update(endpoint_path=str(path.relative_to(ROOT)), endpoint_sha256=digest(path))
                record['construction_seconds'] = time.perf_counter()-begin
                record['wikitext_validation'] = evaluate(model, wt, 2048)
                record['c4_development'] = evaluate(model, c4.reshape(1, -1), 2048)
                record.update(status='completed', seconds=time.perf_counter()-begin,
                              peak_allocated_MiB=torch.cuda.max_memory_allocated()/2**20)
                result['records'].append(record)
                write()
                print('MODEL RESULT', model_name, method, record['wikitext_validation']['ppl'],
                      record['c4_development']['ppl'], flush=True)
                del model, saved
                torch.cuda.empty_cache()
            del all_h
        result['decision'] = decision(result['records'], launch)
        result['status'] = 'completed'
    except Exception as exc:
        result.update(status='failed', error=repr(exc), traceback=traceback.format_exc())
        traceback.print_exc()
    result.update(finished_utc=now(), seconds=time.perf_counter()-start)
    write()
    if result['status'] != 'completed':
        raise RuntimeError('Failed attempt preserved')
    print('MODEL DECISION', json.dumps(result['decision']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['freeze', 'run'])
    args = parser.parse_args()
    freeze() if args.action == 'freeze' else run()
