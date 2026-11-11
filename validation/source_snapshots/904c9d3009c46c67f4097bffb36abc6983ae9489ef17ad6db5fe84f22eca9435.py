"""Fresh-calibration constructors composed from the audited development methods.

No data loading or model execution occurs on import. Final initializer settings
must come from the sealed main launch, never from confirmation losses.
"""
import copy
import math
import torch
from ccpack.conditional_packing import conditional_packing
from ccpack.dual_ls import row_ls_dual
from ccpack.frontier import cc_counts, graph_widths, tile_cap as cap125
from ccpack.moderate import partial_pairs
from ccpack.torch_methods import row_ls
from validation.run_opt350 import allocation as allocation350, tile_cap as cap350
from validation.run_head_ffn_baseline import head_option, choose
from validation.run_phase3 import mean_kl
from validation.run_phase4_curves import slice_ffn
from validation.run_opt import digest_tensor


def cap_for(model_folder, ratio):
    return (cap125 if model_folder == 'opt-125m' else cap350)(ratio)


@torch.no_grad()
def candidate_scores(model, calibration, moment_reader, pair_reader, *, model_folder,
                     need_cc, need_ffn, need_heads, progress):
    """Exactly the development four-document interventions and candidate grid."""
    inputs = calibration[:4]
    teacher = [model(ids[None].cuda(), use_cache=False).logits[0, :-1].cpu() for ids in inputs]
    width = model.config.ffn_dim
    hidden = model.config.hidden_size
    nheads = model.config.num_attention_heads
    assert (width, hidden, nheads) == ((3072, 768, 12) if model_folder == 'opt-125m' else (4096, 1024, 16))
    values, lists, tables = {'cc': {}, 'graph': {}}, [], []
    for index, block in enumerate(model.model.decoder.layers):
        moments = moment_reader(index)
        ffn, heads = [{'width': width, 'proxy': 0.}], [{'heads': list(range(nheads)), 'proxy': 0.}]
        if need_ffn:
            original_up, original_down = block.fc1, block.fc2
            h = moments['fc2'].cuda()
            for keep_width in range(width - 128, width // 2 - 1, -128):
                try:
                    detail = slice_ffn(block, h, keep_width)
                    score = max(0., mean_kl(model, teacher, inputs))
                    ffn.append({'width': keep_width, 'proxy': score, 'compaction': detail})
                    if keep_width == width // 2:
                        values['graph'][str(index)] = score
                finally:
                    block.fc1, block.fc2 = original_up, original_down
            del h
        if need_heads:
            h = moments['self_attn.out_proj'].cuda()
            importance = (block.self_attn.out_proj.weight.float().square() * h.diag()[None]).reshape(
                hidden, nheads, 64).sum((0, 2))
            order = torch.argsort(importance, stable=True).cpu().tolist()
            original = block.self_attn
            for removed in ([2, 4, 6] if nheads == 12 else [2, 4, 8]):
                kept = sorted(set(range(nheads)) - set(order[:removed]))
                try:
                    block.self_attn = copy.deepcopy(original)
                    detail = head_option(block, h, kept)
                    heads.append({'heads': kept, 'proxy': max(0., mean_kl(model, teacher, inputs)), 'solver': detail})
                finally:
                    block.self_attn = original
            del h
        if need_cc:
            for name in ['fc2', 'self_attn.q_proj', 'self_attn.k_proj', 'self_attn.out_proj']:
                module = block.get_submodule(name)
                weight = module.weight.detach().clone()
                h = moments[name].cuda()
                score = weight.float().abs() * h.diag().clamp_min(0).sqrt()
                _, keep = partial_pairs(score, pair_reader(index, name), weight.shape[1] // 2)
                # Preserve each model's original allocation proxy, even when
                # the later selected-support rule is OBS plus two refits.
                solver = row_ls if model_folder == 'opt-125m' else row_ls_dual
                updated = solver(weight, h, keep)
                try:
                    module.weight.copy_(updated)
                    values['cc'][f'{index}.{name}'] = max(0., mean_kl(model, teacher, inputs))
                finally:
                    module.weight.copy_(weight)
                del weight, h, score, keep, updated
        choices = [{'block': index, 'width': f['width'], 'heads': a['heads'],
                    'decoder_tiles': (hidden // 64) * len(a['heads']) + 2 * (hidden // 128) * (f['width'] // 128),
                    'proxy': f['proxy'] + a['proxy'], 'ffn_proxy': f['proxy'], 'head_proxy': a['proxy']}
                   for f in ffn for a in heads]
        lists.append(choices)
        tables.append({'block': index, 'ffn': ffn, 'heads': heads})
        progress({'completed_blocks': index + 1, 'values': values, 'lists': lists, 'tables': tables})
        del moments
    return {'values': values, 'lists': lists, 'tables': tables,
            'scoring_token_sha256': digest_tensor(inputs), 'prediction_positions': 4 * 2047}


@torch.no_grad()
def construct(model, initializer, scores, moment_reader, pair_reader, *, model_folder, progress):
    """Create one frozen initializer, returning deployment state and audits."""
    kind, ratio = initializer['kind'], initializer['budget_ratio']
    cap = cap_for(model_folder, ratio)
    assert kind in ['cc_score_ls', 'cc_batch_obs', 'ffn_quadratic', 'ffn_grid', 'heads_ffn']
    cc = kind.startswith('cc_')
    hidden, full_width, nheads = model.config.hidden_size, model.config.ffn_dim, model.config.num_attention_heads
    if cc:
        allocation = (cc_counts(cap, scores['values']['cc']) if model_folder == 'opt-125m'
                      else allocation350('cc_sensitive', ratio, scores['values']))
        choice = None
    elif kind == 'ffn_quadratic':
        widths = (graph_widths(cap, scores['values']['graph']) if model_folder == 'opt-125m' else
                  list(allocation350('graph_sensitive', ratio, scores['values']).values()))
        choice = {'choices': [{'block': i, 'width': width, 'heads': list(range(nheads))} for i, width in enumerate(widths)]}
        allocation = None
    else:
        lists = scores['lists']
        if kind == 'ffn_grid':
            lists = [[c for c in options if len(c['heads']) == nheads] for options in lists]
        choice, allocation = choose(lists, cap), None
    saved, layers = {}, []
    for index, block in enumerate(model.model.decoder.layers):
        moments = moment_reader(index)
        if cc:
            for name, module in block.named_modules():
                if not isinstance(module, torch.nn.Linear):
                    continue
                key = f'{index}.{name}'
                count = allocation[key]
                if count == module.in_features:
                    continue
                weight = module.weight.detach()
                h = moments[name].cuda()
                if kind == 'cc_batch_obs':
                    updated, keep, groups, initial, solver = conditional_packing(weight, h, pair_reader(index, name), count, 'obs_parallel')
                    assert solver['fits'] == 2
                    assert solver['anchored_after'] <= solver['anchored_before'] * (1 + 1e-7)
                    changed = int((keep != initial).sum()) // 2
                    del initial
                else:
                    groups, keep = partial_pairs(weight.float().abs() * h.diag().clamp_min(0).sqrt(), pair_reader(index, name), count)
                    if model_folder == 'opt-125m':
                        updated, solver = row_ls(weight, h, keep), {'formulation': 'original_primal_row_ls'}
                    else:
                        updated, solver = row_ls_dual(weight, h, keep, return_diagnostics=True)
                        assert solver['kept_kkt_relative_residual'] < 1e-4
                    changed = 0
                assert torch.isfinite(updated).all() and torch.all(updated[~keep] == 0)
                assert torch.all(keep.sum(1) == count)
                module.weight.copy_(updated)
                saved[key] = {'weights': updated.cpu(), 'keep': keep.cpu(), 'groups': groups, 'rotated': None}
                layers.append({'key': key, 'mask_sha256': digest_tensor(keep), 'weight_sha256': digest_tensor(updated),
                               'changed_survivors': changed, 'solver': solver, 'packed_columns': count})
                del h, keep, updated
        else:
            selected = choice['choices'][index]
            assert selected['block'] == index
            detail = {'block': index, 'choice': selected}
            if len(selected['heads']) < nheads:
                detail['head_solver'] = head_option(block, moments['self_attn.out_proj'].cuda(), selected['heads'])
            if selected['width'] < full_width:
                detail['ffn'] = slice_ffn(block, moments['fc2'].cuda(), selected['width'])
            layers.append(detail)
        progress(index + 1)
        del moments
    shapes = {f'{i}.{name}': list(module.weight.shape) for i, block in enumerate(model.model.decoder.layers)
              for name, module in block.named_modules() if isinstance(module, torch.nn.Linear)}
    tiles = sum(math.ceil(m / 128) * math.ceil((allocation[key] if cc else n) / 128)
                for key, (m, n) in shapes.items())
    assert tiles <= cap
    if cc or kind == 'ffn_quadratic':
        assert tiles == cap
    if not cc:
        saved = {'decoder_state': {name: tensor.detach().cpu().clone() for name, tensor in model.state_dict().items()
                                  if name.startswith('model.decoder.layers.')}}
    return saved, {'layers': layers, 'allocation': allocation, 'choice': choice,
                   'decoder_tiles': tiles, 'tile_cap': cap, 'decoder_shapes': shapes,
                   'heads_per_block': [b.self_attn.num_heads for b in model.model.decoder.layers],
                   'endpoint_format': 'packed_linears' if cc else 'decoder_state',
                   'support_cleanup_applied': False}
