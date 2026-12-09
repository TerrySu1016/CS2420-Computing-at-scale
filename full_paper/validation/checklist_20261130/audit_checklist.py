"""Trace the team's minimum experiment checklist to actual numerical records."""

from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import statistics
import subprocess

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'validation/results/checklist_20261130'
SOURCES = {}


def read(relative):
    path = ROOT / relative
    data = path.read_bytes()
    SOURCES[relative] = {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
    return data.decode('utf-8')


def load(relative):
    return json.loads(read(relative))


def ledger(relative):
    return [json.loads(line) for line in read(relative).splitlines() if line.strip()]


def metric(value):
    assert value['window_nll'] and all(math.isfinite(x) for x in value['window_nll'])
    nll = statistics.mean(value['window_nll'])
    assert math.isclose(math.exp(nll), value['ppl'], rel_tol=1e-10)
    assert math.isclose(nll, value['nll_nats'], rel_tol=1e-10)
    return value['ppl']


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    original125 = ledger('validation/results/phase3.jsonl')
    original350 = ledger('validation/results/opt350_phase4.jsonl')
    dense = {125: next(r for r in original125 if r['config']['recipe'] == 'dense'),
             350: next(r for r in original350 if r['config']['recipe'] == 'dense')}
    inputs = [
        (125, 'validation/results/phase4_curves.jsonl'),
        (125, 'validation/results/phase4_refined.jsonl'),
        (350, 'validation/results/opt350_phase4.jsonl'),
        (350, 'validation/results/opt350_refined.jsonl'),
    ]
    new_ledger = 'validation/results/checklist_20261130/opt350_cc_completion.jsonl'
    if (ROOT / new_ledger).exists():
        inputs.append((350, new_ledger))
    records = {}
    failures = []
    for size, path in inputs:
        for index, row in enumerate(ledger(path), 1):
            if row['status'] != 'completed':
                failures.append({'path': path, 'line': index, 'config': row['config'], 'status': row['status']})
                continue
            cfg = row['config']
            if cfg['recipe'] == 'dense':
                continue
            for field in ['validation_sha256', 'heldout_sha256']:
                assert row[field] == dense[size][field], (path, field)
            result = {
                'model': f'OPT-{size}M', 'method': cfg['recipe'], 'seed': cfg['seed'],
                'requested_block_tile_retention': cfg['rho'],
                'actual_block_tiles': row['hardware']['tiles'],
                'dense_block_tiles': row['hardware']['dense_tiles'],
                'unchanged_linear_tiles': 2358 if size == 125 else 1636,
                'scope': 'Transformer-block linear tile budget, including selected attention projections',
                'record_type': row.get('record_type', 'model_evaluation'),
                'source': path, 'source_line': index,
                'new_completion': path == new_ledger,
                'calibration_sha256': row['calibration_sha256'],
                'compression_seconds': row.get('compression_seconds'),
            }
            for field, label in [('validation', 'wt'), ('c4_heldout', 'c4')]:
                result[label + '_ppl'] = metric(row[field])
                result[label + '_dense_ppl'] = metric(dense[size][field])
                result[label + '_increase_percent'] = 100 * (result[label + '_ppl'] / result[label + '_dense_ppl'] - 1)
                result[label + '_window_count'] = len(row[field]['window_nll'])
            result['passes_both_10_percent'] = all(result[k + '_increase_percent'] <= 10 for k in ('wt', 'c4'))
            result['whole_linear_tile_saving_percent'] = 100 * (
                1 - (result['actual_block_tiles'] + result['unchanged_linear_tiles']) /
                (result['dense_block_tiles'] + result['unchanged_linear_tiles']))
            key = (size, cfg['recipe'], cfg['rho'], cfg['seed'])
            if key in records:
                old = records[key]
                assert all(math.isclose(old[x], result[x], rel_tol=1e-10) for x in ['wt_ppl', 'c4_ppl'])
                assert old['calibration_sha256'] == result['calibration_sha256']
                continue
            records[key] = result
    endpoints = sorted(records.values(), key=lambda r: (r['model'], r['method'], r['requested_block_tile_retention'], r['seed']))
    groups = defaultdict(list)
    for row in endpoints:
        groups[(row['model'], row['method'], row['requested_block_tile_retention'])].append(row)
    budgets = []
    for (model, method, rho), rows in sorted(groups.items()):
        assert len({r['actual_block_tiles'] for r in rows}) == 1
        budgets.append({
            'model': model, 'method': method, 'requested_block_tile_retention': rho,
            'actual_block_tiles': rows[0]['actual_block_tiles'],
            'actual_block_tile_retention': rows[0]['actual_block_tiles'] / rows[0]['dense_block_tiles'],
            'seeds': sorted(r['seed'] for r in rows),
            'wt_mean_ppl': statistics.mean(r['wt_ppl'] for r in rows),
            'c4_mean_ppl': statistics.mean(r['c4_ppl'] for r in rows),
            'wt_mean_increase_percent': statistics.mean(r['wt_increase_percent'] for r in rows),
            'c4_mean_increase_percent': statistics.mean(r['c4_increase_percent'] for r in rows),
            'passing_seeds': [r['seed'] for r in rows if r['passes_both_10_percent']],
            'all_three_seeds_pass': len(rows) == 3 and all(r['passes_both_10_percent'] for r in rows),
        })

    replication = []
    for seed in (23, 37):
        row = load(f'validation/results/gcp_replication_20261121k/seed-{seed}.json')
        assert row['status'] == 'completed' and row['gradient_updates'] == 0
        for method, item in row['methods'].items():
            assert item['status'] == 'completed'
            for dataset, values in item['compressed'].items():
                compressed, baseline = metric(values), metric(row['dense'][dataset])
                replication.append({'model': 'OPT-1.3B', 'seed': seed, 'method': method,
                                    'dataset': dataset, 'dense_ppl': baseline, 'ppl': compressed,
                                    'increase_percent': 100 * (compressed / baseline - 1),
                                    'scope': 'CC retains 75% of FC2 only; other model projections stay dense.'})

    hardware_dir = 'validation/results/buffered_systolic_final_20261124/'
    hardware = load(hardware_dir + 'summary.json')
    cycles = load(hardware_dir + 'cycles.json')
    assert hashlib.sha256((ROOT / (hardware_dir + 'cycles.json')).read_bytes()).hexdigest() == hardware['cycles_sha256']
    components = ['initial_psum_cycles', 'map_cycles', 'weight_cycles', 'fill_control_cycles',
                  'source_word_cycles', 'source_stall_cycles', 'run_cycles', 'output_cycles']
    for row in cycles:
        assert sum(row[k] for k in components) == row['total_cycles']
        n, ii, stall = row['tokens'], row['issue_interval'], row['source_stall_cycles']
        expected = 50*n + (117 if row['cc'] else 140) + (3 if row['cc'] else 4)*(n-1)*ii + stall
        assert expected == row['total_cycles']
    for pair in hardware['pairs']:
        assert math.isclose(pair['cc_run_cycles'] / pair['dense_run_cycles'], 0.75)
    example = next(r for r in hardware['pairs'] if r['seed'] == 23 and r['layer'] == 0
                   and r['tokens'] == 32 and r['issue_interval'] == 1 and not r['source_stalls'])
    for record in hardware['physical']:
        assert record['rtl'] == record['mapped_simulation'] == record['post_physical_simulation'] == 'passed'
        assert float(record['physical']['worst_slack_ns']) >= 0
        assert float(record['physical']['hold_slack_ns']) >= 0
    assert hardware['both_setup_and_hold_nonnegative']

    # Search code, prose and filenames rather than binary caches/model payloads.
    # Matches alone cannot identify LC: the requested algorithm needs its source.
    tracked = subprocess.check_output(['git', 'ls-files'], cwd=ROOT, text=True).splitlines()
    search = {'tracked_file_count': len(tracked),
              'available_remote_branches': subprocess.check_output(['git', 'branch', '-r'], cwd=ROOT, text=True).splitlines(),
              'lc_implementation_identified': False,
              'c_definition_identified': False,
              'note': 'Search covered local code/reports and fetched origin main/dynamic-cc branches. Obtain team LC source before execution.'}
    lc_definition = load('validation/results/checklist_20261130/lc_slide_definition.json')
    search.update(lc_family_definition_identified=True, c_meaning_identified=True,
                  exact_team_implementation_identified=False,
                  related_implementations=lc_definition['related_existing_code'],
                  note='The supplied team slides define LC; exact c-search settings and team run source remain unresolved.')
    search.pop('lc_implementation_identified', None)
    search.pop('c_definition_identified', None)
    completed350 = sorted(r['seed'] for r in endpoints if r['model'] == 'OPT-350M'
                          and r['method'] == 'cc_sensitive' and r['requested_block_tile_retention'] == .75)
    completed350_description = ('CC seeds 0/1/2 completed; seeds 1/2 were added in this completion.'
                                if completed350 == [0, 1, 2] else f'Completed CC seeds: {completed350}; missing seeds are being completed.')
    requirements = [
        {'id': 'R1', 'request': 'OPT-125M LC versus CC at 75%, three seeds', 'status': 'partial',
         'available': 'CC seeds 0/1/2 at a 75% block-tile budget; compensated channel controls also exist.',
         'missing': 'LC source and three LC endpoints; verify intended 75% scope before reuse.'},
        {'id': 'R2', 'request': 'c grids 11/21/41/81 versus a refined search, OPT-125M 75%, seed 0',
         'status': 'missing', 'available': 'No identifiable c-search experiment.',
         'missing': 'Domain/sharing granularity of c, exact search objective and five matched search endpoints.'},
        {'id': 'R3', 'request': 'OPT-350M LC versus CC at 75%, three seeds for report', 'status': 'partial',
         'available': completed350_description,
         'missing': 'LC integration and three LC endpoints; align budget/scope to LC.'},
        {'id': 'R4', 'request': 'OPT-1.3B evaluation', 'status': 'partial_for_lc_cc',
         'available': 'Completed CC/channel fresh-C4 comparison on seeds 23/37 at 75% FC2 retention.',
         'missing': 'LC and common-scope size comparison; FC2-only 75% is not 75% of block tiles.'},
        {'id': 'R5', 'request': 'Compare different tile usage reductions', 'status': 'complete_for_existing_cc_partial_for_lc',
         'available': 'OPT-125M 13 retained-budget levels with three seeds; OPT-350M 75/85/87.5/90% CC points.',
         'missing': 'LC budget curve under an explicitly matched tile and whole-linear denominator.'},
        {'id': 'R6', 'request': 'Concrete cost analysis using the correct hardware', 'status': 'complete_for_implemented_cc_partial_for_lc',
         'available': '72 paired 48-PE systolic workloads with RTL, mapped and physical estimates; full cost components retained.',
         'missing': 'LC-specific mixed-stream arithmetic, c storage, input delivery and mapping.'},
    ]
    c_protocol = {
        'status': 'lc_mechanism_defined_exact_search_settings_pending', 'model': 'OPT-125M', 'seed': 0,
        'requested_retention': 0.75, 'grid_sizes': [11, 21, 41, 81],
        'required_before_run': ['LC source/version or an explicitly declared reference protocol', 'c search domain', 'c shared granularity',
                                'calibration objective', 'operator scope and budget denominator'],
        'fair_comparison': 'Identical grouping, calibration, compensation, precision and evaluation tokens; only the c search changes.',
        'refined_reference': 'Select a refinement suited to the actual objective; retain endpoints and candidate breakpoints if nonsmooth. No claim of global optimality without proof.',
        'record': ['selected c and selection objective', 'objective evaluations',
                   'search seconds with synchronized GPU timing', 'complete compression seconds including calibration/grouping/fitting',
                   'WT and C4 PPL', 'actual tiles and metadata bytes'],
        'objective_gap_percent': '100*(J_grid-J_refined)/J_refined; also report absolute gap, undefined relative gap when reference is zero.',
        'search_fraction_percent': '100*search_seconds/complete_compression_seconds, using the same measured run.',
        'decision': 'Do not assert X% closeness or <0.1% time without measurement. Choose on calibration/development data; preserve all comparisons.',
    }
    asset_replay = load('validation/results/checklist_20261130/model_asset_replay.json')
    assert asset_replay['status'] == 'passed' and len(asset_replay['files']) == 9
    result = {'checked_utc': datetime.now(timezone.utc).isoformat(), 'requirements': requirements,
              'source_records': SOURCES, 'search': search, 'endpoints': endpoints,
              'budget_summary': budgets, 'opt13b_existing': replication, 'failed_attempts': failures,
              'hardware_replay': {'paired_workloads': len(hardware['pairs']), 'component_records': len(cycles),
                                  'all_component_sums_and_schedule_formulas_pass': True,
                                  'both_setup_and_hold_nonnegative': True, 'example_32_tokens': example},
              'c_search_protocol': c_protocol,
              'lc_slide_definition': lc_definition,
              'opt350_asset_replay': asset_replay,
              'resources': {'local_gpu': 'RTX 3060 Laptop, 6 GB, CUDA available',
                            'gcp_live_access': 'Reauthentication required on 2026-11-30; no new cloud instance started.'}}
    (OUT / 'audit.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    (OUT / 'c_search_protocol.json').write_text(json.dumps(c_protocol, indent=2) + '\n', encoding='utf-8')

    lines = ['# Team Experiment Checklist Audit', '',
             'The existing CC studies cover multiple seeds, model sizes, budget levels and a concrete systolic implementation. '
             'The supplied team slides now define LC as Linear-Combination Column Combining: each cell selects x_a, x_b, x_a+c*x_b or x_a-c*x_b, followed by a constrained LS weight refit. '
             'The exact team implementation and c-search settings remain unresolved. Related fixed-c and restricted shared-c code already exists; it must not be counted as the same experiment.', '',
             '## LC definition from the supplied slides', '',
             'Pages 3 and 4 specify row-dependent four-stream selection, one packed weight per cell, and an offline constrained LS refit on 128 calibration sequences. '
             'The coefficient c controls the input mixture; LS refits the stored weight. The slides do not specify the sharing granularity, search interval or objective for c.', '',
             '[The existing four-stream forward reference](../ccpack/coded_linear.py) covers c=1. '
             '[The shared-shift implementation](../ccpack/shared_shift_codes.py) supports c in {0.25, 0.5, 1, 2, 4} per pair with restricted grouping. '
             'These are reusable components, not a reproduction of the slides\' GPT-2 results. '
             'The [slide review](results/checklist_20261130/lc_slide_definition.json) records the source hash and remaining settings.', '',
             'Page 3 reports 3,456 to 2,736 tiles, which is a 20.83% reduction. Its separate 75% tile-work / 25% MAC-saving wording needs a clarified denominator or corrected counts. '
             'A 4:1 selector area estimate alone also does not include producing and delivering the two mixed streams.', '',
             '## Checklist', '', '| Request | Current coverage | Remaining work |', '|---|---|---|']
    for req in requirements:
        lines.append(f"| {req['request']} | {req['available']} | {req['missing']} |")
    lines += ['', '## CC at the 75 percent block tile budget', '',
              'These are the existing sensitivity-allocated partial-pair CC protocol, with anchored LS and no gradient recovery. '
              'The +10% gate applies separately to both datasets for every seed. The C4 sample is the existing development holdout. '
              'This table is ready to join with LC only after its scope, tokens and retention definition match.', '',
              '| Model | Seed | WT PPL | WT increase | C4 PPL | C4 increase | Both within +10% | Evidence |',
              '|---|---:|---:|---:|---:|---:|---|---|']
    for row in endpoints:
        if row['method'] == 'cc_sensitive' and row['requested_block_tile_retention'] == .75:
            source = row['source'].removeprefix('validation/')
            lines.append(f"| {row['model']} | {row['seed']} | {row['wt_ppl']:.4f} | {row['wt_increase_percent']:+.2f}% | "
                         f"{row['c4_ppl']:.4f} | {row['c4_increase_percent']:+.2f}% | {row['passes_both_10_percent']} | "
                         f"[{'New completion' if row['new_completion'] else 'Existing record'}]({source}) |")
    lines += ['', '## Existing budget curves', '',
              'Means are over the listed calibration seeds; individual endpoints and pass/fail results remain in the JSON audit. '
              'Requested budgets are rounded down to executable 128-by-128 blocks. The language head and embedding projections remain in whole-linear work accounting.', '',
              '| Model | Requested retention | Actual block tiles | Seeds | Mean WT increase | Mean C4 increase | All three pass |',
              '|---|---:|---:|---|---:|---:|---|']
    for b in budgets:
        if b['method'] != 'cc_sensitive':
            continue
        lines.append(f"| {b['model']} | {100*b['requested_block_tile_retention']:.3f}% | {b['actual_block_tiles']} | "
                     f"{','.join(map(str,b['seeds']))} | {b['wt_mean_increase_percent']:+.2f}% | "
                     f"{b['c4_mean_increase_percent']:+.2f}% | {b['all_three_seeds_pass']} |")
    lines += ['', '## OPT 1.3B scope and existing result', '',
              'The [two-seed replication](results/gcp_replication_20261121k/REPORT.md) retains 75% of FC2 only. '
              'On fresh C4 documents, CC PPL increases 0.410% and 0.369%; equal-static-work coupled channel controls increase 5.863% and 6.744%. '
              'This is completed evidence for one-shot CC, but it is not the all-block 75% budget above and it does not include LC. '
              'The same-scope size comparison must be rerun if the team intends 75% of block tiles for all three checkpoints.', '',
              'At the older 75% block-tile budget, OPT-125M uses 3,888 block tiles plus 2,358 unchanged language-head tiles, '
              'versus 5,184 + 2,358 dense tiles: a 17.18% whole-linear tile saving. OPT-350M uses 13,824 + 1,636, '
              'versus 18,432 + 1,636: a 22.96% saving. These static tile counts precede input/routing/setup costs and exclude non-linear operators.', '',
              '## Hardware cost coverage', '',
              'The [integrated 48-PE experiment](results/buffered_systolic_final_20261124/REPORT.md) provides RTL, mapped-netlist and post-physical functional checks, '
              'and Nangate45 global-routing area/timing estimates. All 72 paired workloads and 144 component sums were rechecked. '
              'This architecture implements row-dependent CC input selection; it does not yet integrate the LC mixed-stream operation.', '',
              '| 32 tokens, II=1, no source stalls | Indexed dense | CC |',
              '|---|---:|---:|',
              f"| Array-run cycles | {example['dense_run_cycles']} | {example['cc_run_cycles']} |",
              f"| Total cycles | {example['dense_cycles']} | {example['cc_cycles']} |",
              f"| Counter-derived dense control without index installation | {example['optimistic_dense_no_index_install_cycles']} | {example['cc_cycles']} |", '',
              'The array-run reduction is 25%; the integrated reduction is 2.90% against indexed dense and 0.33% against the counter-derived control. '
              'The latter is not a separately implemented circuit. Area and timing are implementation estimates, not silicon measurements. '
              'For LC, the cost analysis must include its actual arithmetic, coefficient/control storage, input delivery and packing before claiming matched hardware cost.', '',
              '## Completing the c search and LC comparisons', '',
              'The [search protocol](results/checklist_20261130/c_search_protocol.json) fixes the requested 11/21/41/81 grids and seed 0. '
              'Its remaining inputs are the exact LC implementation/protocol, c search domain, sharing granularity and scope. '
              'The refined reference must match the objective; a single local optimizer run does not establish a global optimum. '
              'Report calibration objective gap, held-out PPL and synchronized search time as a fraction of the complete compression time. '
              'The suggested “within X% and under 0.1%” sentence is a hypothesis, not an existing result.', '',
              'Once the implementation is supplied: run OPT-125M LC/CC seeds 0/1/2, perform the c comparison, '
              'then complete OPT-350M LC/CC seeds 0/1/2, a common-scope OPT-1.3B endpoint and the LC budget curve. '
              'Freeze the definition before reusing these CC endpoints. Preserve failures and do not select only the best seed.', '',
              '## Reproduction and resources', '',
              'The new [completion runner](checklist_20261130/run_cc_completion.py) verifies cached moments and writes a separate append-only ledger. '
              'The [launch record](results/checklist_20261130/launch.json) contains source/cache hashes, logs and per-job time limits. '
              'All 48 per-layer moment files for the two new seeds and all nine pinned OPT-350M model/tokenizer files passed hash checks. '
              'The local RTX 3060 6 GB supports these 350M completions. Cloud credentials require reauthentication; no new GCP machine was started.', '',
              'Rebuild this audit with `python validation/checklist_20261130/audit_checklist.py`. '
              'The [machine-readable audit](results/checklist_20261130/audit.json) records source hashes, every budget/seed endpoint and outstanding requirements.', '']
    (ROOT / 'validation/CHECKLIST_20261130.md').write_text('\n'.join(lines), encoding='utf-8')
    if completed350 == [0, 1, 2]:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        fig, axes = plt.subplots(1, 2, figsize=(9, 3.9), sharey=True)
        for ax, model in zip(axes, ['OPT-125M', 'OPT-350M']):
            selected = sorted([b for b in budgets if b['model'] == model and b['method'] == 'cc_sensitive'],
                              key=lambda b: b['actual_block_tile_retention'])
            assert all(b['seeds'] == [0, 1, 2] for b in selected)
            x = [100*b['actual_block_tile_retention'] for b in selected]
            for dataset, color, label in [('wt', '#0072B2', 'WikiText-2 validation'), ('c4', '#D55E00', 'C4 development')]:
                mean = [b[dataset + '_mean_increase_percent'] for b in selected]
                low, high = [], []
                for b in selected:
                    values = [r[dataset + '_increase_percent'] for r in endpoints if r['model'] == model
                              and r['method'] == 'cc_sensitive'
                              and r['requested_block_tile_retention'] == b['requested_block_tile_retention']]
                    low.append(min(values)); high.append(max(values))
                ax.plot(x, mean, '-o', color=color, label=label, markersize=3, linewidth=1.5)
                ax.fill_between(x, low, high, color=color, alpha=.18)
            ax.axhline(10, color='#555555', linestyle='--', linewidth=1, label='+10% gate')
            ax.set_title(model); ax.set_xlabel('Actual block tiles retained (%)')
            ax.set_xlim(74, 96); ax.grid(alpha=.18)
            ax.spines[['top', 'right']].set_visible(False)
        axes[0].set_ylabel('PPL increase over dense (%)')
        axes[1].legend(fontsize=8, loc='upper right')
        fig.suptitle('Existing CC budget curves: mean and seed range (0, 1, 2)', fontsize=11)
        fig.tight_layout(); fig.savefig(OUT / 'cc_budget_curves.png', dpi=180); plt.close(fig)
        report = ROOT / 'validation/CHECKLIST_20261130.md'
        text = report.read_text(encoding='utf-8')
        text = text.replace('## OPT 1.3B scope and existing result',
            '![CC budget curves](results/checklist_20261130/cc_budget_curves.png)\n\n'
            'Lines show means and shading shows the minimum-to-maximum range across three calibration seeds, not confidence intervals. '
            'The dashed line is the per-dataset +10% gate. This is existing CC evidence, not an LC comparison.\n\n'
            '## OPT 1.3B scope and existing result')
        report.write_text(text, encoding='utf-8')
    print(json.dumps({'endpoints_audited': len(endpoints), 'budget_method_groups': len(budgets),
                      'new_completed_seeds': [r['seed'] for r in endpoints if r['new_completion']],
                      'hardware_pairs': len(hardware['pairs']), 'lc_status': 'mechanism_defined_exact_reproduction_settings_pending'}))


if __name__ == '__main__':
    main()
