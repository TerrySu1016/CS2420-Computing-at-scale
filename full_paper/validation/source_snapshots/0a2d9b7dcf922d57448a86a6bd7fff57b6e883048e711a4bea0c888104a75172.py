"""Paired document inference for a predeclared finalist, conditional on pipelines."""
import hashlib,json,math
from datetime import datetime
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
LAUNCH=ROOT/'validation/directions_confirmation_launch.json'
LEDGER=ROOT/'validation/results/directions_confirmation.jsonl'

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    launch=json.loads(LAUNCH.read_text());rows=[json.loads(x) for x in LEDGER.read_text().splitlines()]
    by={r['id']:r for r in rows if r['status']=='completed'}
    assert set(by)=={p['id'] for p in launch['plans']}
    for r in by.values():
        assert r['launch_sha256']==sha(LAUNCH)
        assert r['confirmation_token_sha256']==launch['confirmation_token_sha256']
        assert datetime.fromisoformat(r['started_utc'])>datetime.fromisoformat(launch['created_utc'])
        q=r['confirmation'];x=np.asarray(q['window_nll'])
        assert x.shape==(64,) and q['scored_tokens']==64*2047 and np.isfinite(x).all()
        assert math.isclose(math.exp(x.mean()),q['ppl'],rel_tol=1e-10)
    rng=np.random.default_rng(242068);draws=rng.integers(0,64,size=(20000,64))
    comparisons=[]
    for c in launch['comparisons']:
        assert len(c['candidate_ids'])==len(c['baseline_ids'])
        a=np.array([by[i]['confirmation']['window_nll'] for i in c['candidate_ids']])
        b=np.array([by[i]['confirmation']['window_nll'] for i in c['baseline_ids']])
        differences=a-b;document_delta=differences.mean(0)
        ci=np.exp(np.quantile(document_delta[draws].mean(1),[.025,.975]))
        margin=float(c.get('ratio_margin',1.));assert margin>0
        pipeline_ratios=np.exp(differences.mean(1))
        comparisons.append({**c,'paired_ppl_ratio':float(np.exp(document_delta.mean())),
            'conditional_document_ci95':ci.tolist(),'per_pipeline_ppl_ratios':pipeline_ratios.tolist(),
            'candidate_wins_all_pipelines':bool((differences.mean(1)<0).all()),
            'interval_upper_below_one':bool(ci[1]<1),
            'ratio_margin':margin,'interval_upper_below_margin':bool(ci[1]<margin),
            'all_pipeline_point_ratios_below_margin':bool((pipeline_ratios<margin).all()),
            'scope':'20,000 paired document resamples of pipeline-averaged NLL differences. Conditional on these fixed calibration/training pipelines; no future-seed or across-model population coverage.'})
    primary=[c for c in comparisons if c.get('primary',False)];assert primary
    primary_pass=all(c['interval_upper_below_margin'] and c['all_pipeline_point_ratios_below_margin'] for c in primary)
    summary={'complete':True,'selected_direction':launch['selected_direction'],'selection_reason':launch['selection_reason'],
             'all_primary_criteria_pass':all(c['interval_upper_below_margin'] and c['all_pipeline_point_ratios_below_margin'] for c in primary),
             'development_quality_gate_both_within_10pct':launch.get('development_quality_gate_both_within_10pct'),
             'usable_75pct_result_demonstrated':primary_pass and launch.get('development_quality_gate_both_within_10pct',False),
             'launch_sha256':sha(LAUNCH),'ledger_sha256':sha(LEDGER),'comparisons':comparisons,
             'ppl':{i:r['confirmation']['ppl'] for i,r in by.items()},
             'retained_failures':[r for r in rows if r['status']!='completed'],'analysis_source_sha256':sha(Path(__file__))}
    lines=['# Reserved-document confirmation','',
           f"Selected direction: **{launch['selected_direction']}**. {launch['selection_reason']}",'',
           'The candidate, comparator, cost assumptions and primary comparison were frozen after the complete four-direction development screen and before this document evaluation.',
           'The 64 C4 documents are disjoint from known calibration, recovery, development and previous confirmation documents by document ID and full-text hash. This is not a semantic near-duplicate audit.','',
           '| Frozen model | Fresh C4 PPL |','|---|---:|']
    for i,r in by.items():lines.append(f"| {i} | {r['confirmation']['ppl']:.5f} |")
    lines+=['','| Comparison | Primary | PPL ratio | Frozen ratio limit | Paired 95% document CI | All pipeline point ratios below limit |',
            '|---|---|---:|---:|---|---|']
    for c in comparisons:
        lo,hi=c['conditional_document_ci95']
        lines.append(f"| {c['label']} | {c.get('primary',False)} | {c['paired_ppl_ratio']:.5f} | {c['ratio_margin']:.5f} | [{lo:.5f}, {hi:.5f}] | {c['all_pipeline_point_ratios_below_margin']} |")
    lines+=['','Ratios below one favor the candidate. Intervals use paired documents and average fixed-pipeline NLL differences before resampling; models or repeated seeds are not treated as independent documents.',
            'Only the predeclared primary criterion or criteria constitute confirmation; every declared primary criterion must pass. A limit of 1 tests an improvement; a larger frozen ratio limit is a quality tolerance. Other comparisons provide context. These intervals do not establish performance on other model families, future calibration seeds or real hardware.',
            'Fresh C4 is the independent quality check. WT results in the development report were consulted during direction selection and remain development evidence.',
            f"Original development quality gate (both datasets within +10%): {launch.get('development_quality_gate_both_within_10pct')}. Usable 75% result under all declared gates: {summary['usable_75pct_result_demonstrated']}.",
            'A passing fresh-document comparison does not erase a failed development quality gate. A passing quality result must still be interpreted under the measured macro and execution-cost assumptions in the hardware report; it is not measured model acceleration.','',
            '[Frozen comparison](directions_confirmation_launch.json) | [Machine-readable statistics](results/directions_confirmation_summary.json) | [Full development screen](DIRECTIONS_SCREEN_REPORT.md)','']
    (ROOT/'validation/results/directions_confirmation_summary.json').write_text(json.dumps(summary,indent=2))
    (ROOT/'validation/DIRECTIONS_CONFIRMATION_REPORT.md').write_text('\n'.join(lines),encoding='utf8')
    print(json.dumps({'complete':True,'direction':launch['selected_direction'],'comparisons':comparisons}))

if __name__=='__main__':main()
