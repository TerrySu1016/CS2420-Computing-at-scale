"""Audit coupled channel-vs-CC comparisons at equal static FFN work."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
import numpy as np
from ccpack.nm_assignment import CONTROLS
from cluster.gcp.summarize_scale import losses
from validation.cluster_scale.grouping_gate import paired_interval


def compare(cc, channel):
    if cc['status']!='completed' or channel['status']!='completed':
        raise ValueError('Completed endpoints required')
    if cc['model']!=channel['model'] or cc['model']['family']!='opt':
        raise ValueError('Matched OPT checkpoint required')
    if cc['source_sha256']!=channel['source_sha256'] or cc['data']!=channel['data']:
        raise ValueError('Scientific source or token identities differ')
    for record,width in [(cc,4),(channel,8)]:
        config=record['config']
        if tuple(config[k] for k in ('samples','length','seed','width','max_windows','smoke'))!=(128,2048,11,width,0,False):
            raise ValueError('Wrong matched-work protocol')
    if channel['config']['method']!='channel_obs_ls':
        raise ValueError('Wrong structural control')
    dense_macs=cc['dense_linear_macs_per_token_including_head']
    if dense_macs!=channel['dense_linear_macs_per_token_including_head']:
        raise ValueError('Whole-model scope mismatch')
    cc_saved=cc['projection_macs_saved_per_token']
    if cc_saved!=2*channel['projection_macs_saved_per_token']:
        raise ValueError('Coupled producer savings do not match CC')
    cc_tiles=channel_tiles=0
    for layer in channel['layers']:
        rows,cols=layer['shape']
        if rows%128 or cols%1024:
            raise ValueError('Declared exact-tile equality is not applicable')
        cc_tiles += (rows//128)*(cols//128+3*cols//4//128)
        channel_tiles += 2*(rows//128)*(7*cols//8//128)
    if cc_tiles!=channel_tiles:
        raise ValueError('Static tile budgets differ')
    rows=[]
    for method in CONTROLS:
        endpoint=cc['methods'][method]
        if endpoint['status']!='completed' or len(endpoint['layers'])!=len(channel['layers']):
            raise ValueError('Unmatched full-model endpoint')
        if any(a['index']!=b['index'] or a['shape']!=b['shape'] or a['covariance_sha256']!=b['covariance_sha256']
               for a,b in zip(endpoint['layers'],channel['layers'])):
            raise ValueError('Calibration moments/layers differ')
        for dataset in ('wikitext_validation','c4_development'):
            a,b=losses(endpoint['compressed'][dataset]),losses(channel['compressed'][dataset])
            da,db=losses(cc['dense'][dataset]),losses(channel['dense'][dataset])
            if a.shape!=b.shape or a.shape!=da.shape or da.shape!=db.shape:
                raise ValueError('Unpaired evaluation windows')
            if not np.allclose(da,db,rtol=0,atol=1e-5):
                raise ValueError('Dense numerical references disagree')
            stats=paired_interval(a,b,8 if dataset.startswith('wiki') else 1)
            rows.append(dict(model=cc['model']['model_id'],method=method,dataset=dataset,
                dense_ppl=math.exp(da.mean()),channel_ppl=math.exp(b.mean()),cc_ppl=math.exp(a.mean()),
                cc_dense_relative_percent=100*math.expm1((a-da).mean()),
                channel_dense_relative_percent=100*math.expm1((b-db).mean()),
                cc_minus_channel_nll=stats['mean_candidate_minus_control_nll'],
                cc_vs_channel_ppl_percent=100*math.expm1(stats['mean_candidate_minus_control_nll']),
                descriptive_paired_95_interval_percent=[100*math.expm1(v) for v in stats['descriptive_paired_95_interval']],
                static_ffn_tiles_both=cc_tiles,whole_model_linear_mac_saving_percent=100*cc_saved/dense_macs))
    return rows


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--cc',nargs='+',required=True)
    parser.add_argument('--channel',nargs='+',required=True)
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    if len(args.cc)!=len(args.channel):
        parser.error('Each CC record needs its matched channel record')
    rows=[]
    pairs=[]
    for a,b in zip(args.cc,args.channel):
        cc,channel=json.loads(Path(a).read_text()),json.loads(Path(b).read_text())
        rows.extend(compare(cc,channel))
        pairs.append((cc,channel))
    models=[r['model'] for r in rows[::4]]
    if len(set(models))!=len(models):
        raise ValueError('Duplicate model attempts')
    evidence={str(p):hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in args.cc+args.channel}
    pairs.sort(key=lambda pair:pair[0]['actual_parameter_count'])
    trends=[]
    for small,large in zip(pairs,pairs[1:]):
        if small[0]['data']!=large[0]['data'] or small[0]['source_sha256']!=large[0]['source_sha256']:
            raise ValueError('Cross-size contrast uses different tokens or scientific source')
        for method in CONTROLS:
            for dataset in ('wikitext_validation','c4_development'):
                gaps=[losses(cc['methods'][method]['compressed'][dataset])-losses(channel['compressed'][dataset])
                      for cc,channel in (small,large)]
                stats=paired_interval(gaps[1],gaps[0],8 if dataset.startswith('wiki') else 1)
                trends.append(dict(smaller=small[0]['model']['model_id'],larger=large[0]['model']['model_id'],
                    method=method,dataset=dataset,change_in_cc_minus_channel_nll=stats['mean_candidate_minus_control_nll'],
                    descriptive_paired_95_interval=stats['descriptive_paired_95_interval']))
    output=Path(args.output)
    output.mkdir(parents=True,exist_ok=True)
    (output/'summary.json').write_text(json.dumps(dict(rows=rows,size_gap_trends=trends,evidence_sha256=evidence,
        matched_quantity='static FFN MACs and 128-wide tile products, including coupled channel producer savings',
        hardware_speedup_measured=False,independent_confirmation=False),indent=2)+'\n')
    lines=['# Coupled-channel versus CC: matched static work', '',
        'Development experiment; one calibration seed. Every pair has identical scientific source,',
        'tokens, checkpoint and per-layer calibration covariance hashes. CC retains 75% of FC2;',
        'the compensated channel control retains 87.5% and permits coupled FC1 compaction.',
        'Both save the same static FFN work and tile products. Biases, input service, fill/drain,',
        'selector area, metadata and memory-system costs are not a latency/area match.',
        'Packed 128-column counts allow groups to straddle tile boundaries; the separate',
        'quality-frontier report also shows a conservative 126-lane group-aligned mapping.', '',
        '| Model | CC grouping | Dataset | Channel change from dense | CC change from dense | CC vs channel (95% descriptive interval) |',
        '|---|---|---|---:|---:|---:|']
    for r in rows:
        low,high=r['descriptive_paired_95_interval_percent']
        lines.append(f'| {r["model"]} | {r["method"]} | {r["dataset"]} | {r["channel_dense_relative_percent"]:+.3f}% | '
            f'{r["cc_dense_relative_percent"]:+.3f}% | {r["cc_vs_channel_ppl_percent"]:+.3f}% [{low:+.3f}, {high:+.3f}] |')
    lines += ['', 'Negative CC-versus-channel differences favor CC. Intervals resample paired',
        'WikiText blocks/C4 documents, not calibration seeds; they are descriptive, not confirmation.', '',
        '| Model | Static FFN tiles, both methods | Whole-model linear MAC saving, both methods |',
        '|---|---:|---:|']
    for r in rows[::4]:
        lines.append(f'| {r["model"]} | {r["static_ffn_tiles_both"]} | {r["whole_model_linear_mac_saving_percent"]:.3f}% |')
    lines += ['', 'The channel runner records FC2-only masked execution. The table also credits its',
        'algebraically removable FC1 rows; this is why its coupled saving is twice the raw FC2',
        'saving. An independent tiny-model compaction test passed. Reference kernels are dense.', '',
        'Quality advantages do not yet establish a new method or cost-effective hardware.',
        'Strong method-specific baselines, quality-matched cost curves, multiple calibration seeds,',
        'fresh confirmation and downstream tasks remain necessary. Preserve losing comparisons.', '']
    lines += ['## Descriptive change in the CC/channel quality gap', '',
        'Negative contrasts mean that CC gains a larger quality advantage over this channel',
        'control at the next size. This is different from claiming CC itself always has',
        'less compression loss as size grows. These post-hoc descriptions are not a new',
        'confirmation gate or a causal scaling law. Width, depth and head fraction also change.', '',
        '| Sizes | CC control | Dataset | Change in CC-minus-channel loss (nats) | Paired 95% interval |',
        '|---|---|---|---:|---:|']
    for t in trends:
        low,high=t['descriptive_paired_95_interval']
        lines.append(f'| {t["smaller"]} -> {t["larger"]} | {t["method"]} | {t["dataset"]} | '
                     f'{t["change_in_cc_minus_channel_nll"]:+.6f} | [{low:+.6f}, {high:+.6f}] |')
    (output/'REPORT.md').write_text('\n'.join(lines),encoding='utf-8')
    print(json.dumps({'models':models,'paired_comparisons':len(rows)}))


if __name__=='__main__':
    main()
