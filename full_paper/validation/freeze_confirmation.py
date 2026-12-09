"""Freeze alpha-2 primary confirmation choices before any new holdout outcome."""
import json,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from validation.prepare_phase3 import digest

def main():
    out=ROOT/'validation/phase4_confirmation_choices.json'
    if out.exists():print('Confirmation choices already frozen');return
    curve=ROOT/'validation/results/phase4_refined_summary.json';summary=json.loads(curve.read_text());assert summary['complete']
    assert summary['coarse_ledger_sha256']==digest(ROOT/'validation/results/phase4_curves.jsonl')
    assert summary['refined_ledger_sha256']==digest(ROOT/'validation/results/phase4_refined.jsonl')
    frontier=next(x for x in summary['matched_quality_frontiers'] if x['criterion']=='both' and x['ppl_tolerance']==.1)
    hold=ROOT/'validation/phase4_confirmation.json';data=json.loads(hold.read_text());assert data['n']==128
    sampled_ids={x['document_index'] for x in data['samples']};sampled_hashes={x['text_sha256'] for x in data['samples']}
    assert len(sampled_ids)==len(sampled_hashes)==128
    for name,h in data['excluded_manifests'].items():
        p=ROOT/name;assert digest(p)==h
        old=json.loads(p.read_text())['samples']
        assert not sampled_ids&{x['document_index'] for x in old}
        assert not sampled_hashes&{x['text_sha256'] for x in old}
    record={'created_utc':datetime.now(timezone.utc).isoformat(),'calibration_seeds':[3,4],
            'choices':{m:frontier['selected'][m] for m in ['cc_sensitive','graph_sensitive']},
            'selection_rule':'For each frozen alpha-2 method, cheapest measured coarse-or-refined development point passing +10% on both datasets for every development seed. Dense fallback if none.',
            'curve_summary_sha256':digest(curve),'confirmation_manifest_sha256':digest(hold),
            'confirmation_gate':'Both fresh calibration seeds must individually have C4 PPL <=1.10 times the new dense C4 baseline. Report per-seed paired document intervals; uncertainty crossing the gate remains visible.',
            'scope':'Confirms the two primary alpha-2 pipelines only. Alpha-4/8, downstream tasks and OPT-350M initial runs remain development evidence.',
            'source_sha256':digest(Path(__file__))}
    out.write_text(json.dumps(record,indent=2));print(json.dumps(record['choices'],indent=2))

if __name__=='__main__':main()
