"""Summarize all available endpoints; missing methods never become wins."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--directory', required=True)
    args = parser.parse_args()
    root = Path(args.directory)
    lines = ['# Sequential shared-pair coding: A100 development evidence', '',
        'Generated from raw records on '+datetime.now(timezone.utc).isoformat()+'.', '',
        'This is a new seed-59, three-domain development screen. All block linears are compressed; '
        'embeddings, vocabulary head, norms and biases stay dense. No gradient recovery is used. '
        'OPT uses FP16 and Qwen BF16. Cross-tokenizer PPL values must not be ranked against one another.', '',
        'The [frozen protocol](../../cluster_scale/GCP_SEQUENTIAL_PROTOCOL.md) defines all gates before outcomes. '
        'Two candidates must beat the strongest same-format static/fixed-sequential controls. '
        'Ordinary CC, optimized 2:4 and INT8 remain visible as separate comparisons.', '']
    audit = {'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), 'records': []}
    for family in ('opt', 'qwen'):
        for stage in ('pilot', 'scale'):
            path = root/f'{family}-{stage}.json'
            if not path.exists():
                continue
            record = json.loads(path.read_text())
            lines += [f'## {record["model"]["model_id"]}: {stage}', '',
                f'Recorded state: **{record["status"]}**. Source manifest: `{record["source_manifest_sha256"]}`.', '',
                '| Method | State | WikiText PPL | Fresh C4 PPL | PTB PPL | Seconds | Changed shared pairings |',
                '|---|---|---:|---:|---:|---:|---:|']
            for method, item in record['methods'].items():
                ev = item['evaluation']
                values = []
                for dataset in ('wikitext_validation', 'c4_development', 'ptb_validation'):
                    if dataset not in ev:
                        values.append('pending')
                        continue
                    value = ev[dataset]
                    recomputed = math.exp(sum(value['window_nll'])/len(value['window_nll']))
                    if not math.isclose(value['ppl'], recomputed, rel_tol=1e-12):
                        raise RuntimeError('PPL differs from raw windows')
                    values.append(f'{recomputed:.4f}')
                changed = sum(layer['detail'].get('changed_shared_pairings', 0) for layer in item['layers'])
                seconds = f'{item["seconds"]:.1f}' if 'seconds' in item else 'running'
                lines.append(f'| {method} | {item["status"]} | '+ ' | '.join(values)+f' | {seconds} | {changed} |')
            gate = record.get('decision', {})
            lines += ['', f'Frozen promotion gate: **{gate.get("eligible", "pending")}**; selected candidate: '
                      f'**{gate.get("selected") or "none"}**.', '']
            if gate.get('rows'):
                lines += ['| Candidate | Dataset | Strongest same-format control | NLL gain | Excess NLL reduction | Paired delta NLL 95% CI | Gate |',
                          '|---|---|---|---:|---:|---|---|']
                for row in gate['rows']:
                    reduction = row['excess_nll_reduction']
                    reduction = f'{reduction:.1%}' if reduction is not None else 'undefined'
                    ci = row['paired_delta_nll_ci95']
                    lines.append(f'| {row["candidate"]} | {row["dataset"]} | {row["strongest_same_format_control"]} | '
                        f'{row["nll_gain"]:.5f} | {reduction} | [{ci[0]:.5f}, {ci[1]:.5f}] | {row["gate_passed"]} |')
            lines += ['', f'[Raw window losses, layer timing and endpoint hashes]({path.name}).', '']
            audit['records'].append({'file': path.name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                'state': record['status'], 'ppl_recomputed_from_all_available_windows': True,
                'completed_methods': [k for k, v in record['methods'].items() if v['status'] == 'completed'],
                'reserved_c4_evaluated': record['data']['reserved_c4_evaluated']})
    lines += ['## Interpretation limits', '',
        'These paired window intervals describe development variation; they are not calibration-seed '
        'confidence intervals and do not correct for selecting between candidate orders. Three evaluation '
        'domains do not replace fresh calibration replication or downstream-task evaluation.', '',
        'Shared pairing changes demonstrate an active algorithmic variable, not useful novelty by themselves. '
        'Error propagation, vector quantization and constrained LS have prior art. Same-format improvement '
        'must survive independent confirmation and direct prior-work comparison.', '',
        'The coded reference executes rounded pre-adds but is not a sparse GPU kernel. Half the coefficients '
        'does not mean half the effective nonzero weights, total model storage, latency or energy. '
        'No new complete-array area/timing or BF16 hardware evidence was measured in this campaign.', '',
        'The [paper working draft](../../../ProposalC_Algorithm_Paper_Working_Draft.md) keeps historical '
        'representation gains separate from this new algorithm test. Failed and unfinished methods remain in this report.', '']
    if (root/'figures/algorithm_contribution.png').exists():
        lines += ['## Figures', '',
            '[All-method quality comparison (PDF)](figures/quality_comparison.pdf)', '',
            '[Algorithm contribution with paired intervals (PDF)](figures/algorithm_contribution.pdf)', '',
            '![Algorithm contribution](figures/algorithm_contribution.png)', '']
    (root/'REPORT.md').write_text('\n'.join(lines), encoding='utf-8')
    (root/'summary_audit.json').write_text(json.dumps(audit, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({'records': len(audit['records']), 'report': str(root/'REPORT.md')}))


if __name__ == '__main__':
    main()
