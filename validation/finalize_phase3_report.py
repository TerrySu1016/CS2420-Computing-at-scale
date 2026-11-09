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
    lines=['## 中文速览','',
           '**本轮已完成 40 组完整模型验证：原定 34 组，加上 6 组真正缩小 FFN 的强删通道对照。** 使用三个校准种子、完整 WikiText 验证集和一组新 C4 留出文档。PPL 越低越好。','',
           f'- **细粒度保留的对照已补齐。** 均匀叠列加 LS 在验证集的 {cc_wins["validation"]}/6 个配对、新 C4 的 {cc_wins["c4_heldout"]}/6 个配对中胜过同列数的逐矩阵删通道加 LS。这个对照隔离支持结构的限制，但仍包含各自的选择算法，不能代表全部结构化剪枝方法。',
           f'- **整块预算确实节省了模型中的计算块。** 87.5% 预算从 4,968 降到 4,536；75% 从 4,176 降到 3,888。逐层敏感性分配在验证集的 {allocation_wins["validation"]}/6、新 C4 的 {allocation_wins["c4_heldout"]}/6 个配对中进一步胜过固定分配。质量是否合格仍按下面的每种子门槛判断。']
    for rho in [.875,.75]:
        a=get('tile_sensitive_cc',rho);b=get('graph_channel',rho)
        gains=[100*(1-x/y) for x,y in zip(a['c4_heldout']['ppl'],b['c4_heldout']['ppl'])]
        lines.append(f'- **{rho:.1%} 预算的强基线比较：** 逐层分配 CC 的验证集 PPL 为 {interval(a["validation"]["ppl"])}，真正缩小 FFN 的基线为 {interval(b["validation"]["ppl"])}；新 C4 的配对 PPL 改善为 {interval(gains)}%（正数表示 CC 更好）。CC 在验证集 / C4 分别有 **{a["validation"]["gate_passes"]}/3、{a["c4_heldout"]["gate_passes"]}/3** 个种子通过 10% 门槛。')
    lines+=['- **还没有测得硬件加速。** 加入词表输出后，两预算的理想解码工作量比只有 1.094 和 1.207，尚未扣除输入选择、路由和其他算子。α=4/8 只完成了明确假设下的选择器分析。',
            f'- **质量与速度的联合目标尚未达到。** 同时在两个数据集、三个种子上通过 10% 质量门槛，并达到至少 1.2 倍理想解码工作量比的配置有 **{len(s["joint_quality_and_ideal_decode_target_recipes"])} 组**。87.5% 的质量进展不能替代实际硬件验证；75% 虽有更大的理想节省，质量仍不合格。',
            '- **新意边界已收紧。** RIA 分组、LS、逐层分配和分块本身均有相关先例；新的硬件文献核查又找到 HSP、PATCH、SASP 等直接相关工作。候选贡献需要落在实际输入网络下经验证的质量—资源收益。',
            f'- **本轮不用租 GPU。** 所有任务由本机 RTX 3060 Laptop 6 GB 完成；完整模型运行中最高记录的已分配显存为 **{s["peak_model_run_allocated_MiB"]:.1f} MiB**。25 项基础测试和完整结果一致性核验均通过。',
            '', '这轮没有证明“Transformer 比 CNN 更容易”；无需梯度恢复的机制和视觉限制继续引用第二阶段证据。研究有了可核查的比较结果，但完整论文仍缺硬件实证、更多模型和适用的强先例对照。','',
            '完整数值见[全部结果表](./PHASE3_RESULT_TABLES.md)，原始记录与图表均在本目录。','',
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
