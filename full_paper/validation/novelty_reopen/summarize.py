"""Audit and describe the three bounded development studies without main claims."""
import json
import math
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from validation.prepare_phase3 import digest
from validation.novelty_reopen.run_row_exception_screen import decide as row_decide
from validation.novelty_reopen.run_chain_screen import decide as chain_decide
from validation.novelty_reopen.run_chain_models import decision as model_decide

HERE = Path(__file__).resolve().parent


def main():
    results, launches = {}, {}
    for name in ['row_exception', 'chain', 'chain_models']:
        launch_path = HERE/f'{name}_launch.json'
        result_path = HERE/f'{name}_result.json'
        launch, result = json.loads(launch_path.read_text()), json.loads(result_path.read_text())
        assert result['status'] == 'completed'
        assert result['launch_sha256'] == digest(launch_path)
        for p, sha in {**launch['source_sha256'], **launch['asset_sha256']}.items():
            assert digest(ROOT/p) == sha, p
        for record in result['records']:
            if 'endpoint_path' in record:
                assert digest(ROOT/record['endpoint_path']) == record['endpoint_sha256']
        launches[name], results[name] = launch, result
    row, chain, models = [results[k] for k in ['row_exception', 'chain', 'chain_models']]
    assert launches['chain']['parent_launch_sha256'] == digest(HERE/'row_exception_launch.json')
    assert launches['chain_models']['parent_launch_sha256'] == digest(HERE/'chain_launch.json')
    assert launches['chain_models']['screen_result_sha256'] == digest(HERE/'chain_result.json')
    assert row_decide(row['records'], launches['row_exception']['gate']) == row['decision']
    assert chain_decide(chain['records'], launches['chain']['gate']) == chain['decision']
    assert model_decide(models['records'], launches['chain_models']) == models['decision']
    assert [len(row['records']), len(chain['records']), len(models['records'])] == [6, 6, 8]
    assert sum(len(r['fits']) for r in row['records']) == 30
    assert sum(len(r['fits']) for r in chain['records']) == 24
    assert sum(f.get('packed_reference_passed', False) for r in chain['records'] for f in r['fits']) == 18
    for record in models['records']:
        for dataset in ['wikitext_validation', 'c4_development']:
            item = record[dataset]
            assert all(math.isfinite(x) for x in item['window_nll'])
            assert abs(math.exp(sum(item['window_nll'])/len(item['window_nll'])) - item['ppl']) < 1e-10
    # The old independent main result is preserved byte for byte.
    main_path = ROOT/'validation/results/main_confirmation_analysis.json'
    assert digest(main_path) == '9cdef53c83e637b430dab13f4f21c1ea35cbb625af694ebbdec60537e0b37597'

    doc = [
        '# One-shot CC for Transformers: reopened mechanism experiments', '',
        'Date: 2026-11-11 local time. These are new development experiments, not a revision of the completed independent main study.', '',
        '## Current decision', '',
        f"Whole-model development usefulness gate passed: **{models['decision']['development_usefulness_gate_passed']}**. "
        'The fixed-row exception restriction failed. Overlapping four-input candidate chains passed the local screen and received the prespecified full-model follow-up. '
        'No novel-method claim, equal-area advantage, independent confirmation or paper main result has been established.', '',
        'The current nested grouping must not be promoted as a main method: fixed contiguous 3:4 wins on OPT-350M WikiText validation. '
        'Both three-of-four variants improve over the old partial-pair CC. Retain them as stronger controls; '
        'the tested new grouping has not shown a consistent advantage over that established-format baseline.', '',
        '## What changed', '',
        'Original partial pair CC permits deletion from selected pairs while other inputs remain singletons. '
        'The new diagnostic groups one original pair with two original singletons and permits deleting any one of the four inputs in each output row. '
        'Three overlapping candidate lanes, (a,b), (b,c), (c,d), execute that support with maximum fan-in two. '
        'This is the established 3-of-4 retained format under a RIA-derived permutation, not a new generic sparsity format. '
        'All full-model compressed weights are constructed from calibration statistics with two LS fits and zero gradient updates.', '',
        'For the full models, only FC2 is compressed, uniformly across every decoder block. '
        '75% retained FC2 columns removes 8.333% of decoder static-linear MACs; it does not remove 25% of whole-model work. '
        'The reference evaluates sparse weights using dense GEMMs, not an accelerated GPU kernel.', '',
        '## Full-model results', '',
        'One calibration pipeline, existing development data. PPL is lower-is-better. '
        'WikiText-2 uses VALIDATION (122 full 2048-token windows); C4 uses the old 64-document project development sample, not official validation or fresh confirmation.', '',
        '| Model | Dataset | Dense | Original pair CC | Nested chain | Fixed contiguous 3:4 | Chain vs original PPL |',
        '|---|---|---:|---:|---:|---:|---:|']
    for row0 in models['decision']['rows']:
        p = row0['ppl']
        doc.append(f"| {row0['model']} | {row0['dataset']} | {p['dense']:.6f} | {p['disjoint_obs_two']:.6f} | "
                   f"{p['nested_chain_two']:.6f} | {p['contiguous_three_four']:.6f} | {(row0['candidate_over_original_cc']-1)*100:+.3f}% |")
    doc += ['', 'Declared gate: lower PPL than both original CC and fixed contiguous 3:4, and within +10% of dense, on both datasets in both models. '
            'All outcomes are retained; the gate was frozen before these PPL evaluations.', '',
            '| Model | Dataset | Chain / dense | Chain / contiguous | Gate |', '|---|---|---:|---:|---|']
    for r in models['decision']['rows']:
        doc.append(f"| {r['model']} | {r['dataset']} | {r['candidate_over_dense']:.6f} | {r['candidate_over_contiguous']:.6f} | {'Pass' if r['pass'] else 'Fail'} |")
    doc += ['', '![Full-model development perplexity](validation/novelty_reopen/full_model_ppl.png)', '',
            '## Earlier local gates', '',
            '| Model | FC2 block | Exception candidate / independent NMSE | Shared-gap recovery | Chain / original two-fit CC NMSE |',
            '|---|---:|---:|---:|---:|']
    for a, b in zip(row['decision']['rows'], chain['decision']['rows']):
        assert (a['model'], a['block']) == (b['model'], b['block'])
        doc.append(f"| {a['model']} | {a['block']} | {a['candidate_over_independent']:.6f} | {a['gap_closed']*100:.2f}% | {b['nested_two_over_disjoint']:.6f} |")
    doc += ['', 'The two local experiments use different retained-column budgets: 62.5% for exceptions and 75% for chains. '
            'Do not directly rank their absolute NMSE as if they used the same budget. '
            'Exceptions were allowed in two of eight rows; all six probes failed both the gap-recovery and 1.25x NMSE limits. '
            'The chain geometric-mean NMSE ratios were ' + ', '.join(f"{m}: {v:.6f}" for m, v in chain['decision']['geomean_ratios'].items()) + '.', '',
            '## Novelty and hardware boundary', '',
            '- VENOM already studies vector-level candidate sets and row-level choices. Tile-wise hybrid sparsity already includes exceptions. Thanos already protects important rows.',
            '- Hubara et al., NeurIPS 2021, Supplement A.5 already explains the selector fan-in bound. The chain identity cannot be claimed as new.',
            '- Three chain lanes can make active selections versus one paired lane plus two singletons in the original four-input comparison. '
            'Deletion metadata is two bits per row/block versus one original pair choice. Four unique inputs feed six lane endpoints, requiring actual reuse/fanout support. '
            'These logical counts do not measure whole-circuit area, nor imply three times the provisioned mux area when the platform already has muxes in every PE.',
            '- Fixed contiguous 3:4 is one control. Same-format RIA/Pool--Yu permutation and strong coupled head/FFN controls are still needed. '
            'An improvement over the old pair implementation alone is not a novel pruning method or a matched-cost win.', '',
            'The research target worth evaluating next is calibration-driven candidate-graph construction under measured input-delivery and metadata budgets. '
            'The current nested chain is a useful special-case probe, not yet a demonstrated general method. '
            'A defensible story would require showing that graph flexibility buys enough quality to compensate its actual cost at equal final model quality.', '',
            '## Resources, verification and next gates', '',
            'All experiments used the local RTX 3060 Laptop 6 GB. No GPU rental, recovery training or external submission occurred. '
            f"Maximum recorded allocated GPU memory across all three studies: {max(r['peak_allocated_MiB'] for r in models['records'] + row['model_resources'] + chain['model_resources']):.1f} MiB. "
            'Physical circuit work is the immediate missing resource for a hardware-profitability claim.', '',
            'Completed: 30 exception candidate evaluations, 24 chain candidate evaluations (78 local LS solves in total), '
            'eight full models and 16 full PPL evaluations. '
            'Seven targeted unit tests cover independent analytical solves, support constraints, greedy endpoints, exhaustive route cases and refit rollback. '
            'Eighteen real-layer packed-reference cases passed. Stored full-model NLL reproduces reported PPL. '
            'Frozen source/assets and endpoint hashes were checked; the old independent main-analysis hash is unchanged.', '',
            'Before a paper main result: stronger same-format permutation controls; executable input layout and measured area/timing; '
            'quality-matched coupled structural controls; multiple calibration seeds and another architecture; '
            'then a new frozen confirmation dataset and downstream tasks. Do not reuse these development results as that confirmation.', '',
            '## Reproduction and evidence', '',
            '- [Row exception protocol](validation/novelty_reopen/PROTOCOL.md), [launch](validation/novelty_reopen/row_exception_launch.json), [raw result](validation/novelty_reopen/row_exception_result.json).',
            '- [Chain local protocol](validation/novelty_reopen/CHAIN_PROTOCOL.md), [launch](validation/novelty_reopen/chain_launch.json), [raw result](validation/novelty_reopen/chain_result.json).',
            '- [Whole-model protocol](validation/novelty_reopen/CHAIN_MODEL_PROTOCOL.md), [launch](validation/novelty_reopen/chain_models_launch.json), [raw result](validation/novelty_reopen/chain_models_result.json).',
            '- [Resolved primary-source checks](validation/novelty_reopen/PRIOR_ART_UPDATE.md).',
            '- [Concrete candidate-graph method hypothesis and next gates](validation/novelty_reopen/CANDIDATE_GRAPH_PLAN.md).',
            '- [Row selection implementation](ccpack/row_exception.py), [chain implementation](ccpack/chain_cc.py).', '',
            'Each runner takes `freeze` then `run` and intentionally refuses to overwrite existing launches/results. '
            'Restoring excluded model/calibration caches is necessary for fresh execution; all input identities are in the launches. '
            'The summary command audits existing results and redraws their figure without evaluating or selecting new models.', '']
    # Avoid duplicate hand-copied numerical tables: the manuscript is generated from receipts.
    (ROOT/'ProposalC_OneShot_Reopen.md').write_text('\n'.join(doc), encoding='utf-8')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    plt.rcParams.update({'font.size': 10, 'svg.fonttype': 'none'})
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), sharey=False)
    methods = launches['chain_models']['methods']
    labels = ['Dense', 'Original pair CC', 'Nested chain', 'Contiguous 3:4']
    for ax, model in zip(axes, launches['chain_models']['models']):
        rows = {r['method']: r for r in models['records'] if r['model'] == model}
        x = np.arange(2)
        for i, (method, label) in enumerate(zip(methods, labels)):
            vals = [rows[method][d]['ppl'] for d in ['wikitext_validation', 'c4_development']]
            bars = ax.bar(x+(i-1.5)*0.20, vals, width=0.18, label=label)
            ax.bar_label(bars, fmt='%.2f', fontsize=8, rotation=90, padding=3)
        ax.set_xticks(x, ['WikiText-2 validation', 'C4 development'])
        ax.set_title(model.upper())
        ax.set_ylabel('Perplexity (lower is better)')
        ax.set_ylim(0, max(r[d]['ppl'] for r in rows.values() for d in ['wikitext_validation', 'c4_development'])*1.19)
        ax.spines[['top', 'right']].set_visible(False)
    fig.legend(*axes[0].get_legend_handles_labels(), loc='upper center', ncol=4, frameon=False)
    fig.text(0.5, 0.015, 'Development only: one calibration seed; all FC2 layers retain 75% columns. No measured net hardware gain.', ha='center', fontsize=9)
    fig.tight_layout(rect=(0, 0.055, 1, 0.90))
    for suffix in ['png', 'svg']:
        fig.savefig(HERE/f'full_model_ppl.{suffix}', dpi=170)
    plt.close(fig)
    audit = {'status': 'passed', 'raw_result_sha256': {k: digest(HERE/f'{k}_result.json') for k in results},
             'source_sha256': digest(Path(__file__)), 'main_confirmation_sha256_unchanged': digest(main_path),
             'unit_tests_reported_passed': 7, 'real_layer_chain_checks_passed': 18,
             'exception_candidate_evaluations': 30, 'chain_candidate_evaluations': 24,
             'local_ls_solves': sum(f['ls_fits'] for r in row['records'] for f in r['fits'])
                                + sum(f['diagnostics']['fits'] for r in chain['records'] for f in r['fits']),
             'full_models': 8,
             'ppl_evaluations': 16, 'decisions_recomputed': 3,
             'report_sha256': digest(ROOT/'ProposalC_OneShot_Reopen.md'),
             'figure_sha256': {s: digest(HERE/f'full_model_ppl.{s}') for s in ['png', 'svg']}}
    (HERE/'audit.json').write_text(json.dumps(audit, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(audit, indent=2))


if __name__ == '__main__':
    main()
