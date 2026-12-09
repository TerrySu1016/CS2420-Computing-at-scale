"""Recompute every frozen replication criterion from raw paired window losses."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
import numpy as np
from cluster.gcp.summarize_scale import losses
from validation.cluster_scale.grouping_gate import paired_interval

METHODS=('nm_ria_lsa_ls','channel_obs_w8_ls','channel_obs_w16_ls')
DATASETS=('c4_confirmation','wikitext_test')


def analyze(records):
    if sorted(r['config']['seed'] for r in records)!=[23,37]:
        raise ValueError('Both fixed calibration seeds are required exactly once')
    reference=records[0]
    rows=[]
    for record in records:
        if record['status']!='completed':
            raise ValueError('Incomplete execution is neither pass nor fail')
        if any(record[k]!=reference[k] for k in ('model','source_sha256','auxiliary_source_sha256','data_manifest_sha256','data')):
            raise ValueError('Scientific identities differ across calibration seeds')
        c=record['config']
        if (c['samples'],c['length'],c['dtype'])!=(128,2048,'float16') or record['gradient_updates']!=0:
            raise ValueError('Frozen fitting/precision protocol changed')
        if record['model']['model_id']!='facebook/opt-1.3b':
            raise ValueError('Different checkpoint than the declared replication')
        method_layers=record['methods'][METHODS[0]]['layers']
        if len(method_layers)!=24:
            raise ValueError('Incomplete OPT-1.3B layer coverage')
        for method in METHODS:
            entry=record['methods'][method]
            width=4 if method==METHODS[0] else 8 if method==METHODS[1] else 16
            if entry['status']!='completed' or len(entry['layers'])!=24:
                raise ValueError('Incomplete method endpoint')
            for index,(layer,other) in enumerate(zip(entry['layers'],method_layers)):
                if layer['index']!=index or layer['shape']!=[2048,8192] or layer['input_tokens']!=128*2048:
                    raise ValueError('Layer dimensions or calibration count changed')
                if layer['covariance_sha256']!=other['covariance_sha256'] or layer['fits']!=1:
                    raise ValueError('Unpaired moments or additional fitting')
                if layer['width']!=width or layer['retained_per_row']!=8192*(width-1)//width:
                    raise ValueError('Support budget changed')
        seed_pass=True
        for dataset in DATASETS:
            dense=losses(record['dense'][dataset])
            cc,channel,wider=(losses(record['methods'][m]['compressed'][dataset]) for m in METHODS)
            if not dense.shape==cc.shape==channel.shape==wider.shape:
                raise ValueError('Unpaired evaluation windows')
            if dataset=='c4_confirmation' and len(dense)!=64:
                raise ValueError('Wrong primary document count')
            stats=paired_interval(cc,channel,8 if dataset=='wikitext_test' else 1)
            ratio=math.exp(float((cc-channel).mean()))
            dense_ratio=math.exp(float((cc-dense).mean()))
            passed=dense_ratio<=1.05 and ratio<=.99
            stored=record['seed_gate']['checks'][dataset]
            if not math.isclose(stored['cc_dense_ratio'],dense_ratio,abs_tol=1e-10) or not math.isclose(stored['cc_matched_channel_ratio'],ratio,abs_tol=1e-10):
                raise ValueError('Stored gate does not reproduce')
            if stored['quality_passed']!=(dense_ratio<=1.05) or stored['matched_advantage_passed']!=(ratio<=.99):
                raise ValueError('Stored criterion booleans differ')
            seed_pass &= passed
            rows.append(dict(seed=c['seed'],dataset=dataset,dense_ppl=math.exp(dense.mean()),
                cc_ppl=math.exp(cc.mean()),matched_channel_ppl=math.exp(channel.mean()),wider_channel_ppl=math.exp(wider.mean()),
                cc_dense_relative_percent=100*(dense_ratio-1),
                matched_channel_dense_relative_percent=100*math.expm1(float((channel-dense).mean())),
                wider_channel_dense_relative_percent=100*math.expm1(float((wider-dense).mean())),
                cc_vs_matched_channel_percent=100*(ratio-1),
                descriptive_paired_95_interval_percent=[100*math.expm1(v) for v in stats['descriptive_paired_95_interval']],
                required_conditions_passed=passed))
        if seed_pass!=record['seed_gate']['passed']:
            raise ValueError('Stored per-seed gate differs')
    if not np.allclose(losses(records[0]['dense']['c4_confirmation']),losses(records[1]['dense']['c4_confirmation']),rtol=0,atol=1e-5):
        raise ValueError('Dense references differ')
    return dict(rows=rows,gate_passed=all(r['required_conditions_passed'] for r in rows),
        calibration_seed_count=2,fresh_c4_validation_documents=64,
        historical_wikitext_test=True,hardware_speedup_measured=False,algorithmic_novelty_established=False)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--records',nargs=2,required=True)
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    summary=analyze([json.loads(Path(p).read_text()) for p in args.records])
    summary['evidence_sha256']={Path(p).as_posix():hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in args.records}
    output=Path(args.output)
    output.mkdir(parents=True,exist_ok=True)
    (output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    lines=['# Fixed two-seed replication: OPT-1.3B', '',
        f'Frozen replication gate: **{"PASSED" if summary["gate_passed"] else "FAILED"}**.', '',
        'Both seed 23 and seed 37 must retain PPL within +5% of dense and beat the',
        'equal-work channel control by at least 1% on both datasets. No seed or',
        'threshold was changed after outcomes. This checks an established CC construction;',
        'it does not turn LS or RIA grouping into a novel algorithm.', '',
        '| Seed | Dataset | Dense PPL | CC change | Equal-work channel change | Wider channel change | CC vs equal-work channel (descriptive 95% interval) |',
        '|---|---|---:|---:|---:|---:|---:|']
    for r in summary['rows']:
        low,high=r['descriptive_paired_95_interval_percent']
        lines.append(f'| {r["seed"]} | {r["dataset"]} | {r["dense_ppl"]:.4f} | {r["cc_dense_relative_percent"]:+.3f}% | '
            f'{r["matched_channel_dense_relative_percent"]:+.3f}% | {r["wider_channel_dense_relative_percent"]:+.3f}% | '
            f'{r["cc_vs_matched_channel_percent"]:+.3f}% [{low:+.3f}, {high:+.3f}] |')
    lines += ['', 'CC retains 75% of each FC2 projection. Equal-work channel removal retains',
        '87.5% and receives credit for the coupled FC1 compaction; the secondary wider',
        'control retains 93.75%. All methods use identical per-seed dense moments,',
        'one anchored LS fit and zero gradient updates. Each performs dense GEMMs',
        'for numerical evaluation; no hardware timing was measured.', '',
        'The 64 primary C4 documents come from the official validation split, after',
        'the previously used prefix, with stored document-hash exclusions. They are',
        'length filtered and do not represent the complete C4 validation distribution.',
        'WikiText test is secondary and has been used in earlier project phases.',
        'Calibration draws share a training pool and can overlap. Intervals resample',
        'paired evaluation documents/blocks, not the two calibration seeds.', '',
        'This replication improves the evidence for the quality/work tradeoff. Strong',
        'method-specific baselines, downstream tasks, full input-delivery cost and',
        'novelty remain separate requirements for a publication claim.', '']
    (output/'REPORT.md').write_text('\n'.join(lines),encoding='utf-8')
    print(json.dumps({'gate_passed':summary['gate_passed'],'paired_comparisons':len(summary['rows'])}))


if __name__=='__main__':
    main()
