"""Reprice the unchanged historical three-seed frontiers with new circuits.

No model is rebuilt, no quality point is added and no old report is overwritten.
This is development cost sensitivity, not a new independent confirmation.
"""
import hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from validation.hardware_cost_profiles import measured_profiles

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    path=ROOT/'validation/results/compaction_followup_summary.json'
    old=json.loads(path.read_text());assert old['complete']
    evidence=measured_profiles(ROOT);base=evidence['selected_implementations'][0]['area_um2']
    circuits=[r for r in evidence['all_measurements'] if r['alpha']==2 and r['k']==1 and r['eligible']]
    rows=[]
    for point in old['payoff_screen']:
        if point['method'] not in ['cc_compact','hybrid_compact']:continue
        for circuit in circuits:
            area=1. if point['dense_fallback'] else circuit['area_um2']/base
            packed=point['tiles']+point['unchanged_linear_tiles']
            graph=point['graph_tiles']+point['unchanged_linear_tiles']
            margin=graph-area*packed
            rows.append({**{k:point[k] for k in ['model','method','threshold','rho','graph_rho','dense_fallback']},
                'circuit':circuit['family'],'area_ratio':area,'candidate_full_tiles':packed,
                'graph_full_tiles':graph,'max_tolerated_area_ratio':graph/packed,
                'cost_reduction_fraction':1-area*packed/graph,'conditional_headroom_ratio':graph/(area*packed),
                'unchanged_work_break_even':margin/(area-1) if area>1 else None})
    result={'complete':True,'historical_summary_sha256':sha(path),'hardware_profiles':evidence,'comparisons':rows,
        'source_sha256':sha(Path(__file__)),
        'scope':'Unchanged development frontiers; all three seeds must meet each quality gate on both datasets. New cost measurements only. No extra quality evaluations or independent confirmation.'}
    (ROOT/'validation/results/historical_cost_transfer.json').write_text(json.dumps(result,indent=2))
    lines=['# Historical quality frontiers under the new circuit measurements','',
        'This table changes only the circuit cost assigned to previously measured three-seed quality frontiers. It adds no new model-quality evidence. Earlier reports remain historical snapshots.',
        'Every calibration seed must pass both development datasets at the stated threshold. The strongest previously measured mild channel controls are included. These are finite-grid frontiers, not continuous optima.',
        'Both 32-receiver implementations use the same strongest valid direct-input area as denominator. A dense fallback provisions direct hardware.','',
        '| Model | Method | PPL gate | Circuit | Candidate / graph budget | Full tiles, candidate / graph | Area ratio | Modeled cost reduction |',
        '|---|---|---:|---|---|---|---:|---:|']
    for r in rows:
        lines.append(f"| {r['model']} | {r['method']} | +{r['threshold']-1:.0%} | {r['circuit']} | {r['rho']:.1%} / {r['graph_rho']:.1%} | {r['candidate_full_tiles']} / {r['graph_full_tiles']} | {r['area_ratio']:.6f} | {r['cost_reduction_fraction']:.2%} |")
    lines+=['','Positive cost reduction is conditional on the global area-times-static-linear-work model. It does not establish measured acceleration, identical PPL, or independent quality confirmation.',
        'The machine-readable table also reports the maximum tolerable area ratio and a break-even bound for additional unchanged work. A negative bound already fails with zero omitted work.',
        '[Original quality evidence](COMPACTION_FOLLOWUP_REPORT.md) | [New circuit measurements](PREDECODE_CONTROL_REPORT.md) | [Cost interpretation](DIRECTIONS_COST_INTERPRETATION.md) | [Raw transfer calculation](results/historical_cost_transfer.json)','']
    (ROOT/'validation/HISTORICAL_COST_TRANSFER.md').write_text('\n'.join(lines),encoding='utf8')
    print(json.dumps({'complete':True,'comparisons':rows}))

if __name__=='__main__':main()
