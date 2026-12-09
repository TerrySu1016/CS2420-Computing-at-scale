"""CPU-only audit of the exact saved alpha-sweep masks; no model evaluations."""
import json
import math
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import torch
from transformers import OPTForCausalLM
from ccpack.moderate import partial_pairs
from ccpack.mway import partial_mway
from validation.run_opt import CACHE, digest_tensor
from validation.run_phase3 import load_cache, module
from validation.prepare_phase3 import digest


def read_rows(path):
    return [json.loads(s) for s in path.read_text(encoding='utf8').splitlines()]


@torch.no_grad()
def main():
    path = ROOT / 'validation/results/alpha_ablation.jsonl'
    print('Waiting for the complete alpha ledger; this audit uses CPU only.', flush=True)
    while True:
        try:
            rows = [r for r in read_rows(path) if r['status'] == 'completed']
        except (FileNotFoundError, json.JSONDecodeError):
            rows = []
        if len(rows) == 6:
            break
        time.sleep(20)
    assert {(r['config']['alpha'], r['config']['rho']) for r in rows} == {
        (a, rho) for a in [2, 4, 8] for rho in [.875, .75]}
    torch.set_num_threads(2)
    meta, moments = load_cache(0)
    model = OPTForCausalLM.from_pretrained(
        CACHE / 'opt-125m', torch_dtype=torch.float16,
        local_files_only=True, attn_implementation='eager').eval()
    assert all(p.device.type == 'cpu' for p in model.parameters())
    historical_path = ROOT / 'validation/results/phase3.jsonl'
    historical = read_rows(historical_path)
    configurations = []
    for row in rows:
        alpha, rho = row['config']['alpha'], row['config']['rho']
        if alpha == 2:
            assert row['source_ledger_sha256'] == digest(historical_path)
            source = next(r for r in historical if r['status'] == 'completed'
                          and r['config'] == row['source_config'])
        else:
            source = row
        assert source['calibration_sha256'] == meta['calibration_sha256']
        expected = {r['key']: r for r in source['layers'] if 'mask_sha256' in r}
        result_layers = []
        for hw in row['hardware']['layers']:
            key = hw['key']
            m, n = hw['original_shape']
            count = hw['packed_shape'][1]
            if count == n:
                continue
            w = module(model, key).weight
            assert list(w.shape) == [m, n]
            score = w.float().abs() * moments[key].diag().clamp_min(0).sqrt()[None, :]
            if alpha == 2:
                groups, keep = partial_pairs(score, meta['pairs'][key], count)
            else:
                partition_path = CACHE / f'phase4_alpha/a{alpha}_seed0/{key}.json'
                assert digest(partition_path) == expected[key]['partition_sha256']
                partition = json.loads(partition_path.read_text())
                assert partition['moment_sha256'] == meta['moment_sha256']
                groups, keep = partial_mway(score, partition['partition'], count)
                assert groups == expected[key]['groups']
            # CPU recomputation is accepted only if it exactly matches the evaluated GPU mask.
            assert digest_tensor(keep) == expected[key]['mask_sha256'], (alpha, rho, key)
            assert sorted(c for g in groups for c in g) == list(range(n))
            assert torch.all(keep.sum(1) == count)
            histogram = Counter()
            bank_cycles = Counter()
            full_matrix_distinct = 0
            for g in groups:
                active = keep[:, g]
                assert torch.all(active.sum(1) == 1)
                full_matrix_distinct += int(active.any(0).sum())
                for start in range(0, m, 128):
                    used = [g[i] for i in active[start:start + 128].any(0).nonzero().flatten().tolist()]
                    u = len(used)
                    assert 1 <= u <= len(g) <= alpha
                    histogram[u] += 1
                    for banks in [1, 2, 4, 8]:
                        # Original-index modulo banking, one word/bank/cycle, one group in isolation.
                        counts = Counter(c % banks for c in used)
                        bank_cycles[banks] += max(counts.values())
            services = count * math.ceil(m / 128)
            assert sum(histogram.values()) == services
            words = sum(u * c for u, c in histogram.items())
            result_layers.append({
                'key': key, 'shape': [m, n], 'groups': count,
                'mask_sha256': expected[key]['mask_sha256'],
                'cpu_mask_exactly_matches_evaluated_mask': True,
                'receiver_tile_rows': 128, 'group_services': services,
                'distinct_input_count_histogram': dict(sorted(histogram.items())),
                'input_words_without_reuse_across_receiver_tiles': words,
                'full_matrix_used_input_dimensions': full_matrix_distinct,
                'original_input_dimensions': n,
                'isolated_group_modulo_bank_cycles': dict(bank_cycles),
            })
            print('Verified mask and input counts', alpha, rho, key, flush=True)
        services = sum(r['group_services'] for r in result_layers)
        words = sum(r['input_words_without_reuse_across_receiver_tiles'] for r in result_layers)
        original = sum(r['original_input_dimensions'] for r in result_layers)
        used = sum(r['full_matrix_used_input_dimensions'] for r in result_layers)
        configurations.append({
            'alpha': alpha, 'rho': rho, 'compressed_operators': len(result_layers),
            'group_services': services, 'input_words': words,
            'mean_input_words_per_packed_group_service': words / services,
            'input_dimensions_used': used, 'original_input_dimensions': original,
            'input_dimension_fraction_used': used / original,
            'isolated_modulo_bank_mean_service_cycles': {
                p: sum(r['isolated_group_modulo_bank_cycles'][p] for r in result_layers) / services
                for p in [1, 2, 4, 8]},
            'layers': result_layers,
        })
    result = {
        'complete': True, 'cpu_only': True, 'new_model_evaluations': 0,
        'configurations': configurations,
        'interpretation': 'Actual mask-derived input demand under stated isolated-group service assumptions; not array latency, DRAM traffic or a bandwidth measurement.',
        'receiver_rows': 128,
        'bank_model': 'One group in isolation, original column index modulo p banks, one word per bank per cycle, no inter-group overlap, no receiver-tile reuse.',
        'alpha_ledger_sha256': digest(path),
        'calibration_sha256': meta['calibration_sha256'],
        'moment_sha256': meta['moment_sha256'],
        'source_sha256': {str(p.relative_to(ROOT)): digest(p) for p in [
            Path(__file__), ROOT / 'ccpack/moderate.py', ROOT / 'ccpack/mway.py']},
    }
    output = ROOT / 'validation/results/input_delivery_summary.json'
    output.write_text(json.dumps(result, indent=2), encoding='utf8')
    lines = ['# Input-delivery audit of evaluated packed masks', '',
             'This is a CPU-only static audit, not a new quality experiment or a cycle simulator. '
             'Every reconstructed mask is required to match the exact hash saved by the evaluated '
             'GPU pipeline. All six declared alpha/budget configurations are included.', '',
             '## What one packed column needs', '',
             'For each 128-row receiver tile and packed column group, count the distinct original '
             'input dimensions selected by those rows. A service is one such group/tile pair. '
             'Providing one service per cycle needs that many values already available. '
             'The mean below covers compressed operators only, weighted by group services.', '',
             '| Alpha | Nominal block budget | Compressed operators | Mean input words / service | '
             'Original input dimensions still needed |', '|---|---:|---:|---:|---:|']
    for r in configurations:
        lines.append(f"| {r['alpha']} | {r['rho']:.1%} | {r['compressed_operators']} | "
                     f"{r['mean_input_words_per_packed_group_service']:.4f} | {r['input_dimension_fraction_used']:.2%} |")
    lines += ['', '## A deliberately simple bank-conflict screen', '',
              'Place original input c in bank c mod p, allow one word per bank per cycle, '
              'and serve one packed group in isolation. Its service time is the maximum '
              'number of requested words in any bank. Values below average that exact count. '
              'They are not a proposed layout or achieved timing; static permutation, replication, '
              'prefetch and concurrent physical columns would change the resource problem.', '',
              '| Alpha | Budget | 1 bank | 2 banks | 4 banks | 8 banks |',
              '|---|---:|---:|---:|---:|---:|']
    for r in configurations:
        values = ' | '.join(f"{r['isolated_modulo_bank_mean_service_cycles'][p]:.4f}" for p in [1, 2, 4, 8])
        lines.append(f"| {r['alpha']} | {r['rho']:.1%} | {values} |")
    lines += ['', '## Limits and implementation consequence', '',
              'These counts identify the input demand hidden by a packed-MAC count. They do '
              'not imply alpha-fold DRAM reads: values can be reused across receiver tiles and '
              'physical columns. Conversely, the macro\'s alpha-wide input port does not establish '
              'that an SRAM/gather network can sustain it. Inter-group bank contention and a '
              'full array schedule remain unimplemented. Group service counts are not tile-cycle '
              'counts and must not be added to the quality report\'s tile budgets.', '',
              'Channel narrowing can remove common input dimensions between coupled FFN matrices. '
              'For CC, the table explicitly checks how many dimensions remain necessary anywhere '
              'in an operator. This is an address-demand distinction, not measured memory energy.', '',
              '[Exact per-operator audit](./results/input_delivery_summary.json) | '
              '[Integrated arithmetic/broadcast measurements](./FP_BROADCAST_REPORT.md)']
    (ROOT / 'validation/INPUT_DELIVERY_REPORT.md').write_text('\n'.join(lines) + '\n', encoding='utf8')
    print('Input-delivery audit complete; no model latency claim.', flush=True)


if __name__ == '__main__':
    main()
