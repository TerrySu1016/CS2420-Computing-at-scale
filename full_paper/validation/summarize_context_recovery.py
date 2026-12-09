"""Apply the predeclared context pilot gate after both complete trajectories."""
import json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

def main():
    path=ROOT/'validation/results/context_recovery.jsonl'
    raw=list(map(json.loads,path.read_text().splitlines()))
    complete=[r for r in raw if r['status']=='completed']
    assert len(complete)==2 and not any(r['status']=='failed' for r in raw)
    by={r['config']['context']:r for r in complete};assert set(by)=={512,2048}
    launch_path=ROOT/'validation/context_recovery_launch.json';launch=json.loads(launch_path.read_text())
    for p,sha in {**launch['source_sha256'],**launch['asset_sha256']}.items():assert digest(ROOT/p)==sha,p
    dense={'validation':28.8028297551,'c4_development':23.2695885065};rows=[];chosen=None;effects=[]
    assert len({r['training_token_sha256'] for r in complete})==1
    assert by[512]['mask_sha256']==by[2048]['mask_sha256']
    for context,r in by.items():
        assert r['optimizer_updates']==1024 and r['skipped_updates']==0
        assert r['launch_sha256']==digest(launch_path)
        assert [e['updates'] for e in r['endpoints']]==[256,1024]
        for e in r['endpoints']:
            assert digest(ROOT/e['endpoint_path'])==e['endpoint_sha256']
            assert digest(ROOT/e['training_state_path'])==e['training_state_sha256']
            assert e['prediction_positions']==e['updates']*4088 and e['input_tokens']==e['updates']*4096
            assert e['mask_preserved'] and e['frozen_parameters_unchanged']
            assert next(x['endpoint'] for x in raw if x['status']=='checkpoint' and x['config']==r['config'] and x['endpoint']['updates']==e['updates'])==e
            ratios={k:e['after'][k]['ppl']/dense[k] for k in dense}
            rows.append({'context':context,'updates':e['updates'],'input_tokens':e['input_tokens'],
                'quality':{k:e['after'][k]['ppl'] for k in dense},'dense_ratios':ratios,
                'quality_gate_pass':max(ratios.values())<=1.1,
                'geometric_mean_ppl':math.exp(sum(math.log(e['after'][k]['ppl']) for k in dense)/2),
                'training_seconds':e['training_seconds_including_teacher'],'endpoint_sha256':e['endpoint_sha256']})
    for step in [256,1024]:
        pair={r['context']:r for r in rows if r['updates']==step}
        ratio=pair[2048]['geometric_mean_ppl']/pair[512]['geometric_mean_ppl']
        effects.append({'updates':step,'long_to_short_gm_ppl_ratio':ratio,'descriptive_context_effect_at_least_1pct':ratio<=.99})
        eligible=[r for r in pair.values() if r['quality_gate_pass']]
        if eligible and chosen is None:chosen=min(eligible,key=lambda r:r['geometric_mean_ppl'])
    summary={'status':'audited','source_sha256':snapshot([Path(__file__)]),'ledger_sha256':digest(path),
        'launch_sha256':digest(launch_path),'rows':rows,'context_effects':effects,
        'selected_for_equal_control_branch':chosen,'confirmation_opened':False,'main_result_gate_pass':False,
        'next_required_controls':['graph_fine','graph_kl','graph_heads','slice512'] if chosen else []}
    (ROOT/'validation/results/context_recovery_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    lines=['# Matched-text context recovery pilot','',
        'Both complete trajectories and their deployment/continuation states passed audit. Long and short arms use identical token values, prediction targets, initial masks and update counts. Quality is development evidence.','',
        '| Context | Tokens | WT PPL | C4 PPL | Quality gate | Training seconds |','|---|---:|---:|---:|---|---:|']
    for r in sorted(rows,key=lambda r:(r['updates'],r['context'])):
        lines.append(f"| {r['context']} | {r['input_tokens']:,} | {r['quality']['validation']:.5f} | {r['quality']['c4_development']:.5f} | {r['quality_gate_pass']} | {r['training_seconds']:.1f} |")
    lines+=['','## Predeclared branch','',json.dumps(chosen,indent=2) if chosen else 'Neither pilot passed both +10% quality limits; this context test closes without promoting a candidate.',
        '', 'A selected pilot requires equal-context, equal-target recovery of all four structural controls before a superiority claim. This pilot alone does not establish a paper main result. It neither opens confirmation data nor alters the hardware service assumptions.',
        '', 'The new short arm controls for the new training corpus. Comparisons against the earlier short-context study also change training documents. Attention computation and measured training time differ between contexts despite equal tokens, targets and optimizer updates. The long/short comparison includes both attention history and positional context.',
        '', '[Protocol](CONTEXT_RECOVERY_PROTOCOL.md) | [Data](context_recovery_data.json) | [Numerical audit](results/context_recovery_summary.json)']
    (ROOT/'validation/CONTEXT_RECOVERY_REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
    print('CONTEXT PILOT DECISION',chosen,flush=True)

if __name__=='__main__':main()
