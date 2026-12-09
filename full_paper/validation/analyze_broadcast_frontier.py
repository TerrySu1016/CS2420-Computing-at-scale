"""Audit the completed broadcasting family before the predecode extension."""
import hashlib, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
out = ROOT / 'validation/results/broadcast_frontier_summary.json'
assert not out.exists()
sources = {}
def read(name):
    path = ROOT / name
    sources[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return json.loads(path.read_text())
schedule = read('validation/results/strong_control_schedule_v2.json')
assert schedule['status'] == 'completed'
designs = []
for cluster in [1, 4, 8]:
    for alpha in [1, 2]:
        final = read(f'validation/results/post_route_hold/k{cluster}_a{alpha}/record.json')
        label = f'k1_a{alpha}' if cluster == 1 else f'broadcast_k{cluster}_a{alpha}'
        cert = read(f'validation/results/final_netlist_certificate_v2/{label}/record.json')
        assert final['status'] == cert['status'] == 'completed'
        assert final['timing_closed'] and final['electrical_checks_passed'] and cert['certificate']['certified']
        assert cert['final_netlist_sha256'] == final['physical_netlist_sha256']
        designs.append({'id': label, 'cluster': cluster, 'alpha': alpha, 'area_um2': final['physical']['cell_area_um2']})
rows = []
for kind, length in [('prefill', 128), ('prefill', 2048), ('decode', 128), ('decode', 2048)]:
    for bw in [64, 128, 256]:
        options = {1: [], 2: []}
        for design in designs:
            for method in ['dense', 'graph_sensitive'] if design['alpha'] == 1 else ['cc_sensitive']:
                values = []
                for seed in [0, 1, 2]:
                    selected = [r for r in schedule['workloads'] if r['model'] == 'opt350' and r['method'] == method
                        and r['cluster'] == design['cluster'] and r['kind'] == kind and r['length'] == length
                        and r['input_words_per_cycle'] == bw and r['final_query_only']
                        and r['seed'] == (0 if method == 'dense' else seed)]
                    assert len(selected) == 1
                    values.append(selected[0]['cycles'] * design['area_um2'])
                options[design['alpha']].append({'design': design['id'], 'cluster': design['cluster'],
                    'method': method, 'cost': values, 'worst_seed_cost': max(values)})
        choose = lambda rr: min(rr, key=lambda r: (r['worst_seed_cost'], r['design'], r['method']))
        direct, cc = [choose(options[a]) for a in [1, 2]]
        ratio = [a / b for a, b in zip(cc['cost'], direct['cost'])]
        matched = {}
        for k in [1, 4, 8]:
            d, c = [choose([r for r in options[a] if r['cluster'] == k]) for a in [1, 2]]
            matched[str(k)] = [a / b for a, b in zip(c['cost'], d['cost'])]
        rows.append({'kind': kind, 'length': length, 'input_words_per_cycle': bw, 'direct': direct, 'cc': cc,
                     'paired_cost_ratios': ratio, 'passes_all_old_seeds': max(ratio) < 1,
                     'matched_cluster_ratios': matched, 'all_options': options})
result = {'status': 'audited', 'source_records_sha256': sources,
          'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), 'designs': designs,
          'workloads': rows, 'new_quality_evaluations': 0, 'confirmation_opened': False,
          'main_result_gate_pass': False, 'predecode_family_pending': True,
          'scope': 'Completed six-circuit broadcasting family on old 350M CC0.90/FFN0.935 quality frontier; 8x4 physical macro and 128x128 logical sensitivity.'}
out.write_text(json.dumps(result, indent=2) + '\n')
text = '# Completed broadcasting-family cost boundary\n\n'
text += 'All six circuits passed final connectivity, setup/hold and electrical checks. Both platforms choose their best eligible circuit and the direct platform may choose dense. This uses the old three-seed 350M quality frontier; the new stronger baseline grid and four predecode circuits remain pending.\n\n'
text += '| Workload | Input words/clock | Direct circuit | CC circuit | Paired cost-ratio range | All three favorable |\n|---|---:|---|---|---|---|\n'
for r in rows:
    values = r['paired_cost_ratios']
    text += f"| {r['kind']} {r['length']} | {r['input_words_per_cycle']} | {r['direct']['design']} | {r['cc']['design']} | {min(values):.6f} to {max(values):.6f} | {r['passes_all_old_seeds']} |\n"
text += '\nA comparison restricted to matching cluster size can hide a better direct design. The [full audit](results/broadcast_frontier_summary.json) preserves both matched-cluster comparisons and all alternatives. Ratios are area times logical cycles, not measured full-chip speed or energy. Unmeasured memory/global costs and geometry scaling remain limitations. This result does not decide the pending predecode or survivor-selection studies.\n'
(ROOT / 'validation/BROADCAST_FRONTIER_REPORT.md').write_text(text, encoding='utf8')
print('BROADCAST FRONTIER', sum(r['passes_all_old_seeds'] for r in rows), 'of', len(rows), 'workloads favorable', flush=True)
print('BEST ROBUST RATIO', min(max(r['paired_cost_ratios']) for r in rows), flush=True)
