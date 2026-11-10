"""Insert verified outcomes into the phase-3 methods/limitations report."""
import hashlib,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];V=ROOT/'validation';R=V/'results'


def main():
    s=json.loads((R/'phase3_summary.json').read_text());v=json.loads((R/'phase3_consistency.json').read_text())
    assert s['complete_model_runs']==v['complete_model_runs']==40 and v['passed']
    for name in ['quality_vs_tile_work','aligned_budget_quality','sensitivity_allocations','calibration_association']:
        for ext in ['png','pdf']:assert (V/'figures/phase3'/(name+'.'+ext)).stat().st_size>0
    for name,key in [('phase3.jsonl','ledger_sha256'),('phase3_graph_channel.jsonl','graph_ledger_sha256')]:
        assert hashlib.sha256((R/name).read_bytes()).hexdigest()==s[key]==v[key]
    def get(recipe,rho):return next(q for q in s['series'] if q['recipe']==recipe and q['rho']==rho)
    def interval(values):return f'{min(values):.2f}–{max(values):.2f}'
    cc_wins={split:sum(a<b for rho in [.875,.75] for a,b in zip(get('uniform_cc',rho)[split]['ppl'],get('uniform_channel',rho)[split]['ppl'])) for split in ['validation','c4_heldout']}
    allocation_wins={split:sum(a<b for rho in [.875,.75] for a,b in zip(get('tile_sensitive_cc',rho)[split]['ppl'],get('tile_family_cc',rho)[split]['ppl'])) for split in ['validation','c4_heldout']}
    lines=['## Overview','',
           '**This round completed 40 full-model validations: the original 34 plus 6 strong channel-pruning controls that physically reduce FFN width.** The experiments use three calibration seeds, the full WikiText validation set, and fresh held-out C4 documents. Lower PPL is better.','',
           f"""- **The fine-grained retention comparison is complete.** Uniform CC + LS beats matched-column per-matrix channel pruning + LS in {cc_wins['validation']}/6 validation pairs and {cc_wins['c4_heldout']}/6 fresh-C4 pairs. This comparison isolates support-structure restrictions, while still including the respective selection algorithms; it does not represent every structured-pruning method.""",
           f"""- **Tile-aligned budgets reduce actual model tile counts.** The 87.5% budget decreases from 4,968 to 4,536 tiles, and 75% from 4,176 to 3,888. Per-layer sensitivity allocation further beats fixed allocation in {allocation_wins['validation']}/6 validation pairs and {allocation_wins['c4_heldout']}/6 fresh-C4 pairs. Quality remains subject to the per-seed gates below."""]
    for rho in [.875,.75]:
        a=get('tile_sensitive_cc',rho);b=get('graph_channel',rho)
        gains=[100*(1-x/y) for x,y in zip(a['c4_heldout']['ppl'],b['c4_heldout']['ppl'])]
        lines.append(f"""- **Strong-baseline comparison at the {rho:.1%} budget:** per-layer allocated CC gives validation PPL {interval(a['validation']['ppl'])}, versus {interval(b['validation']['ppl'])} for the physically narrowed FFN baseline. Paired fresh-C4 PPL improvement is {interval(gains)}% (positive means CC is better). CC passes the 10% gate for **{a['validation']['gate_passes']}/3 and {a['c4_heldout']['gate_passes']}/3** seeds on validation and C4, respectively.""")
    lines+=['- **Hardware acceleration has not been measured.** Including the vocabulary output layer gives ideal decoding work ratios of only 1.094 and 1.207 at the two budgets, before input selection, routing, and other operators. The alpha=4/8 results are selector analyses under explicit assumptions only.',
            f"""- **The combined quality-and-speed target remains unmet.** **{len(s['joint_quality_and_ideal_decode_target_recipes'])} configurations** pass the 10% quality gate on both datasets for all three seeds while attaining at least a 1.2x ideal decoding work ratio. Quality progress at 87.5% does not replace hardware validation; the larger ideal savings at 75% still fail the quality requirement.""",
            '- **Novelty boundaries are narrower.** RIA grouping, LS, per-layer allocation, and tiling all have precedents. Further hardware-literature review identified directly relevant HSP, PATCH, and SASP work. Candidate contributions need validated quality/resource benefits under an actual input network.',
            f"""- **No GPU rental was needed.** All tasks ran on the local RTX 3060 Laptop 6 GB; the highest recorded allocation during full-model runs was **{s['peak_model_run_allocated_MiB']:.1f} MiB**. All 25 foundational tests and full-result consistency checks passed.""",
            '', 'This round does not prove that Transformers are easier than CNNs. The gradient-free recovery mechanism and vision limitations continue to rely on phase-two evidence. The research now has auditable comparisons, but a full paper still needs hardware measurements, more models, and appropriate strong prior-work baselines.','',
            'Complete values appear in the [full result tables](./PHASE3_RESULT_TABLES.md); raw records and figures are in this directory.','',
            '## 0. Recorded outcomes','',
            f'Dense PPL: **{s["dense"]["validation"]:.6f}** on WikiText-2 validation and **{s["dense"]["c4_heldout"]:.6f}** on the new C4 document sample. The following means summarize three calibration/pipeline seeds; the accompanying pass counts preserve the per-seed quality gate.','',
            '| Global value retention | Recipe | Block tiles | Mean WT PPL | WT passes / 3 | Mean C4 PPL | C4 passes / 3 |',
            '|---:|---|---:|---:|---:|---:|---:|']
    names={'uniform_channel':'Shared-input-channel + LS','uniform_cc':'Uniform CC + LS','tile_family_cc':'Tile-family CC + LS','tile_sensitive_cc':'Tile-sensitive CC + LS','graph_channel':'Graph-sliced FFN + LS'}
    for q in s['series']:
        lines.append(f'| {q["rho"]:.1%} | {names[q["recipe"]]} | {q["tiles"]:,} | {q["validation"]["mean_ppl"]:.4f} | {q["validation"]["gate_passes"]} | {q["c4_heldout"]["mean_ppl"]:.4f} | {q["c4_heldout"]["gate_passes"]} |')
    lines+=['','At 75%, graph-sliced FFN and aligned CC have identical value budgets and 3,888 block tiles. At 87.5%, graph-sliced FFN matches value slots but uses 4,608 tiles versus 4,536 for aligned CC. It removes runtime gathers and narrows activations, whereas CC needs selectors and original inputs. Neither comparison establishes equal physical area or latency.','',
            '| SliceGPT width | Actual block tiles | Mean WT PPL | Mean C4 PPL | Stored parameters |',
            '|---:|---:|---:|---:|---:|']
    for q in s['slicegpt']:
        lines.append(f'| {q["dimension"]} | {q["tiles"]:,} | {sum(q["validation_ppl"])/3:.4f} | {sum(q["c4_heldout_ppl"])/3:.4f} | {q["parameters"][0]:,} |')
    lines+=['','These SliceGPT costs include its shortcut matrices and final width restoration; the head is unsliced. They characterize the recorded common-data settings, not an optimized SliceGPT frontier.','',
            f'**Joint target check:** {len(s["joint_quality_and_ideal_decode_target_recipes"])} recorded recipe/budget settings pass the 10% quality gate on both datasets in all three seeds while also reaching an ideal decode-with-head work ratio of at least 1.2. This is only an optimistic screening condition; no setting has a validated physical 1.2x end-to-end speed result.','',
            '![Allocation and graph-consistent baseline quality](./figures/phase3/aligned_budget_quality.png)','',
            '![Quality against actual tile work](./figures/phase3/quality_vs_tile_work.png)','',
            '![Sensitivity-derived integer allocations](./figures/phase3/sensitivity_allocations.png)','',
            'Secondary Spearman correlations, one per calibration seed, are **'+', '.join(f'{q["spearman_rho"]:.4f}' for q in s['secondary_calibration_correlation'])+'**, each from six CC recipe/budget points. Their small-sample and scope confounding limits are described below.','',
            f'All **40** model evaluations and the **25** foundational tests passed execution/integrity checks; {s["failed_attempts"]} failed model attempts are retained. Passing execution checks is distinct from passing the quality gate. Per-window losses, paired conditional intervals and preparation/solve costs are in the [tables](./PHASE3_RESULT_TABLES.md) and [machine-readable summary](./results/phase3_summary.json).']
    path=V/'PHASE3_REPORT.md';text=path.read_text(encoding='utf-8')
    section='<!-- BEGIN_VERIFIED_RESULTS -->\n'+'\n'.join(lines)+'\n<!-- END_VERIFIED_RESULTS -->'
    if '<!-- FINAL_RESULTS -->' in text:text=text.replace('<!-- FINAL_RESULTS -->',section)
    else:text=re.sub(r'<!-- BEGIN_VERIFIED_RESULTS -->.*?<!-- END_VERIFIED_RESULTS -->',lambda _:section,text,flags=re.S)
    text=re.sub(r'\*\*Status:\*\*[^\n]*','**Status:** completed and verified: 34 original model evaluations, six graph-sliced controls, and 25 passing foundational tests.  ',text,count=1)
    path.write_text(text,encoding='utf-8');print('Finalized',path)


if __name__=='__main__':main()
