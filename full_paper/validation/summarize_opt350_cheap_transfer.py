"""Audit every declared transfer seed before deciding whether quality passes."""
import json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from validation.prepare_phase3 import digest
from validation.provenance import snapshot


def main():
    path=ROOT/'validation/results/opt350_cheap_transfer.jsonl'
    raw=list(map(json.loads,path.read_text().splitlines()))
    assert len(raw)==3 and all(r['status']=='completed' for r in raw)
    assert {r['config']['seed'] for r in raw}=={0,1,2}
    launchpath=ROOT/'validation/opt350_cheap_transfer_launch.json';launch=json.loads(launchpath.read_text())
    for p,sha in {**launch['source_sha256'],**launch['asset_sha256']}.items():assert digest(ROOT/p)==sha,p
    densepath=ROOT/'validation/results/opt350_phase4.jsonl'
    dense=next(r for r in map(json.loads,densepath.read_text().splitlines()) if r['status']=='completed' and r['config']['recipe']=='dense')
    reference={'validation':dense['validation']['ppl'],'c4_development':dense['c4_heldout']['ppl']}
    rows=[]
    for r in sorted(raw,key=lambda r:r['config']['seed']):
        assert r['launch_sha256']==digest(launchpath) and not r['gradient_recovery']
        assert digest(ROOT/r['endpoint_path'])==r['endpoint_sha256']
        assert len(r['parent_initial_mask_checks'])==len(r['layers'])==24
        ratios={k:r[k]['ppl']/reference[k] for k in reference}
        for k in reference:assert abs(math.log(r[k]['ppl'])-sum(r[k]['window_nll'])/len(r[k]['window_nll']))<2e-7
        rows.append({'seed':r['config']['seed'],'quality':{k:r[k]['ppl'] for k in reference},'dense_ratios':ratios,
            'relative_to_original_cc':{k:r[k]['ppl']/r['parent_quality'][k]['ppl'] for k in reference},
            'quality_gate_pass':max(ratios.values())<=1.1,'compression_seconds':r['compression_seconds'],
            'endpoint_path':r['endpoint_path'],'endpoint_sha256':r['endpoint_sha256']})
    passed=all(r['quality_gate_pass'] for r in rows)
    summary={'status':'audited','source_sha256':snapshot([Path(__file__)]),'ledger_sha256':digest(path),
        'launch_sha256':digest(launchpath),'dense_ledger_sha256':digest(densepath),'dense_reference':reference,
        'rows':rows,'all_three_seed_quality_gate_pass':passed,'confirmation_opened':False,'main_result_gate_pass':False}
    (ROOT/'validation/results/opt350_cheap_transfer_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    text='# OPT-350M: no-gradient OBS survivor transfer\n\n'
    text+='All three declared development seeds completed and passed provenance/endpoint audit. The allocations, group split decisions, damping and exact LS rule are fixed; the surviving member of each combined pair uses inverse-Hessian saliency. This is a transfer of established methods, not a new pruning algorithm.\n\n'
    text+='| Seed | WT PPL | C4 PPL | WT/original CC | C4/original CC | Both within dense +10% |\n|---:|---:|---:|---:|---:|---|\n'
    for r in rows:
        text+=f"| {r['seed']} | {r['quality']['validation']:.5f} | {r['quality']['c4_development']:.5f} | {r['relative_to_original_cc']['validation']:.6f} | {r['relative_to_original_cc']['c4_development']:.6f} | {r['quality_gate_pass']} |\n"
    text+=f'\nThe all-three-seed development quality gate is **{passed}**. '
    text+='This uses the old development seeds and text. A pass requires stronger structural controls, exact updated workload costs and a separately frozen independent confirmation before a main-result claim. The OPT-350M normalization and embedding projections differ from OPT-125M, so a transfer difference is not caused by model size alone.\n\n'
    text+='[Frozen protocol](OPT350_CHEAP_SELECTION_TRANSFER_PROTOCOL.md) | [Launch](opt350_cheap_transfer_launch.json) | [Raw results](results/opt350_cheap_transfer.jsonl) | [Audit](results/opt350_cheap_transfer_summary.json)\n'
    (ROOT/'validation/OPT350_CHEAP_TRANSFER_REPORT.md').write_text(text,encoding='utf8')
    print('OPT350 TRANSFER AUDIT',passed,flush=True)


if __name__=='__main__':main()
