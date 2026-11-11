"""Complete a fine FFN/head baseline grid with explicit old-score reuse."""
import argparse, copy, gc, json, math, sys, time, traceback
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import pandas as pd
import torch
from transformers import OPTForCausalLM, AutoTokenizer
from ccpack.frontier import tile_cap
from validation.run_opt import CACHE, prepare_tokens, digest_tensor, evaluate
from validation.run_phase3 import load_cache, mean_kl
from validation.run_head_ffn_baseline import head_option, choose
from validation.run_phase4_curves import slice_ffn
from validation.prepare_phase3 import digest

WIDTHS = list(range(3072, 1535, -128))
RATIOS = [.775, .80, .82, .85, .875]


def load_model():
    model = OPTForCausalLM.from_pretrained(CACHE / 'opt-125m', local_files_only=True,
        torch_dtype=torch.float16, attn_implementation='eager').eval().cuda()
    model.config.use_cache = False
    return model


@torch.no_grad()
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', choices=[0, 1, 2], type=int, required=True)
    args = parser.parse_args()
    launchpath = ROOT / 'validation/opt125_head_grid_launch.json'
    launch = json.loads(launchpath.read_text())
    for name, sha in {**launch['source_sha256'], **launch['asset_sha256']}.items():
        assert digest(ROOT / name) == sha, name
    destination = ROOT / f'validation/results/opt125_head_grid_seed{args.seed}.json'
    if destination.exists():
        raise RuntimeError('Preserve fine head-grid attempt')
    record = {'seed': args.seed, 'started_utc': datetime.now(timezone.utc).isoformat(),
              'launch_sha256': digest(launchpath), 'source_sha256': launch['source_sha256'],
              'development_only': True, 'gradient_recovery': False, 'points': []}
    try:
        torch.set_num_threads(4)
        torch.manual_seed(args.seed)
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        meta, moments = load_cache(args.seed)
        tokenizer = AutoTokenizer.from_pretrained(CACHE / 'opt-125m', local_files_only=True, use_fast=False)
        _, calibration, info = prepare_tokens(tokenizer, args.seed, 128, 2048)
        assert info['token_sha256'] == meta['calibration_sha256']
        inputs = calibration[:4]
        record.update(calibration_sha256=info['token_sha256'], scoring_token_sha256=digest_tensor(inputs),
                      moment_sha256=meta['moment_sha256'])
        old_ffn = old_heads = None
        if args.seed == 0:
            old_ffn = json.loads((CACHE / 'direction_d/candidates_seed0.json').read_text())
            old_heads = json.loads((ROOT / 'validation/results/head_ffn_baseline.json').read_text())
            assert old_ffn['complete'] and old_heads['status'] == 'completed'
            assert old_ffn['calibration_sha256'] == old_heads['calibration_sha256'] == info['token_sha256']
            assert old_ffn['scoring_token_sha256'] == digest_tensor(inputs)
            assert old_heads['ffn_candidate_file_sha256'] == digest(CACHE / 'direction_d/candidates_seed0.json')
            record['historical_source_checks'] = []
            for parent in [old_ffn, old_heads]:
                for name, sha in parent['source_sha256'].items():
                    current = digest(ROOT / name)
                    if current != sha:
                        override = launch['historical_score_sources'][name]
                        assert override['historical_sha256'] == sha and override['current_sha256'] == current
                        assert digest(ROOT / override['archive_path']) == sha
                        record['historical_source_checks'].append({'path': name, **override})
                    else:
                        assert current == sha
        model = load_model()
        teacher = [model(ids[None].cuda(), use_cache=False).logits[0, :-1].cpu() for ids in inputs]
        lists, tables = [], []
        started = time.perf_counter()
        for index, block in enumerate(model.model.decoder.layers):
            h = moments[f'{index}.fc2'].cuda()
            ffn = [{'width': 3072, 'proxy': 0., 'source': 'dense_identity'}]
            cached = {} if old_ffn is None else {c.get('width', 3072): c for c in old_ffn['lists'][index]
                                                if c['kind'] in ['graph', 'dense']}
            original_up, original_down = block.fc1, block.fc2
            for width in WIDTHS[1:]:
                if width in cached:
                    ffn.append({'width': width, 'proxy': cached[width]['proxy'], 'source': 'explicit_old_score_reuse'})
                    continue
                try:
                    details = slice_ffn(block, h, width)
                    ffn.append({'width': width, 'proxy': max(0., mean_kl(model, teacher, inputs)),
                                'compaction': details, 'source': 'new_intervention_score'})
                finally:
                    block.fc1, block.fc2 = original_up, original_down
            del h
            if old_heads is not None:
                heads = [{'heads': c['heads'], 'proxy': c['head_proxy'], 'source': 'explicit_old_score_reuse'}
                         for c in old_heads['head_candidates'][index]]
            else:
                h = moments[f'{index}.self_attn.out_proj'].cuda()
                score = (block.self_attn.out_proj.weight.float().square() * h.diag()[None]).reshape(768, 12, 64).sum((0, 2))
                order = torch.argsort(score, stable=True).cpu().tolist()
                heads = [{'heads': list(range(12)), 'proxy': 0., 'source': 'dense_identity'}]
                original = block.self_attn
                for removed in [2, 4, 6]:
                    kept = sorted(set(range(12)) - set(order[:removed]))
                    try:
                        block.self_attn = copy.deepcopy(original)
                        solver = head_option(block, h, kept)
                        heads.append({'heads': kept, 'proxy': max(0., mean_kl(model, teacher, inputs)),
                                      'solver': solver, 'source': 'new_intervention_score'})
                    finally:
                        block.self_attn = original
                del h
            alternatives = [{'block': index, 'width': f['width'], 'heads': a['heads'],
                'decoder_tiles': 12 * len(a['heads']) + 12 * (f['width'] // 128),
                'proxy': f['proxy'] + a['proxy'], 'ffn_proxy': f['proxy'], 'head_proxy': a['proxy']}
                for f in ffn for a in heads]
            assert len(ffn) == 13 and len(heads) == 4
            lists.append(alternatives)
            tables.append({'block': index, 'ffn': ffn, 'heads': heads})
            print('OPT125 FINE HEAD CANDIDATES', args.seed, index, time.perf_counter() - started, flush=True)
        record.update(candidate_tables=tables, candidate_lists=lists, candidate_seconds=time.perf_counter() - started)
        table = CACHE / f'opt125_head_grid/candidates_seed{args.seed}.json'
        if table.exists():
            raise RuntimeError('Preserve fine-grid candidates')
        table.write_text(json.dumps(record, indent=2) + '\n')
        record.update(candidate_path=str(table.relative_to(ROOT)), candidate_sha256=digest(table))
        del teacher, model
        gc.collect()
        torch.cuda.empty_cache()
        wt = tokenizer('\n\n'.join(pd.read_parquet(CACHE / 'wikitext2/validation.parquet')['text']), return_tensors='pt').input_ids
        hold = json.loads((ROOT / 'validation/phase3_holdout.json').read_text())
        c4 = torch.load(ROOT / hold['token_path'], weights_only=True)
        record.update(validation_sha256=digest_tensor(wt), development_c4_sha256=digest_tensor(c4))
        for rho in RATIOS:
            selected = choose(lists, tile_cap(rho))
            pure = choose([[c for c in choices if len(c['heads']) == 12] for choices in lists], tile_cap(rho))
            assert selected['proxy'] <= pure['proxy'] + 1e-12
            model = load_model()
            for choice, block in zip(selected['choices'], model.model.decoder.layers):
                index = choice['block']
                if len(choice['heads']) < 12:
                    head_option(block, moments[f'{index}.self_attn.out_proj'].cuda(), choice['heads'])
                if choice['width'] < 3072:
                    slice_ffn(block, moments[f'{index}.fc2'].cuda(), choice['width'])
            shapes = {f'{i}.{name}': list(m.weight.shape) for i, block in enumerate(model.model.decoder.layers)
                      for name, m in block.named_modules() if isinstance(m, torch.nn.Linear)}
            tiles = sum(math.ceil(m / 128) * math.ceil(n / 128) for m, n in shapes.values())
            assert tiles == selected['decoder_tiles']
            point = {'rho': rho, 'choice': selected, 'pure_ffn_proxy_control': pure,
                     'hardware': {'decoder_tiles': tiles, 'shapes': shapes,
                        'heads_per_block': [b.self_attn.num_heads for b in model.model.decoder.layers], 'head_tiles': 2358},
                     'validation': evaluate(model, wt, 2048), 'c4_development': evaluate(model, c4.reshape(1, -1), 2048)}
            endpoint = CACHE / f'opt125_head_grid/seed{args.seed}_rho{rho}.pt'
            if endpoint.exists():
                raise RuntimeError('Preserve fine-grid endpoint')
            torch.save({'decoder_state': {n: t.detach().cpu().clone() for n, t in model.state_dict().items()
                       if n.startswith('model.decoder.layers.')}, 'choice': selected,
                       'launch_sha256': digest(launchpath)}, endpoint)
            point.update(endpoint_path=str(endpoint.relative_to(ROOT)), endpoint_sha256=digest(endpoint))
            record['points'].append(point)
            destination.write_text(json.dumps({**record, 'status': 'checkpoint'}, indent=2) + '\n')
            print('OPT125 FINE HEAD RESULT', args.seed, rho, point['validation']['ppl'], point['c4_development']['ppl'], flush=True)
            del model
            gc.collect()
            torch.cuda.empty_cache()
        record['status'] = 'completed'
    except Exception as exc:
        record.update(status='failed', error=repr(exc), traceback=traceback.format_exc())
        traceback.print_exc()
    record['finished_utc'] = datetime.now(timezone.utc).isoformat()
    destination.write_text(json.dumps(record, indent=2) + '\n')
    if record['status'] != 'completed':
        raise RuntimeError('Fine head-grid failure retained')


if __name__ == '__main__':
    main()
