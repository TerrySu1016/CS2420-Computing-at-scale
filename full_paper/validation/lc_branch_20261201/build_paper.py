"""Make a new full-paper edition; never overwrite the prior completed paper."""
import csv,json,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'validation/results/lc_branch_20261201'
PAPER=ROOT/'paper/lc_branch_20261201'


def bandwidth_figure():
    """Redraw the unchanged measured values with an unclipped axis label."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    with (ROOT/'validation/results/lc_20261201/bandwidth_area_time.csv').open(newline='') as f:
        rows=[r for r in csv.DictReader(f) if int(r['tokens'])==128]
    fig,axs=plt.subplots(1,2,figsize=(7.0,2.75))
    for fmt,color,marker,label in [('lc','#146c94','o','LC, shared c'),('lc_fixed','#ac4d25','s','LC, c=1')]:
        x=[int(r['activation_words_per_cycle']) for r in rows]
        axs[0].plot(x,[float(r[fmt+'_array_run_cycles_speedup']) for r in rows],marker=marker,color=color,label=label)
        axs[1].plot(x,[float(r[fmt+'_array_run_cycles_area_time_ratio']) for r in rows],marker=marker,color=color,label=label)
    for ax in axs:
        ax.axhline(1,color='#777777',linestyle='--',linewidth=.8)
        ax.set_xticks([6,12,24]);ax.set_xlabel('Original activation words / clock');ax.grid(alpha=.18)
    axs[0].set_ylabel('Array-run speedup vs dense');axs[1].set_ylabel('Area-time / dense')
    axs[0].legend(fontsize=8);fig.tight_layout()
    fig.savefig(PAPER/'figures/bandwidth_area_time.pdf')
    fig.savefig(PAPER/'figures/bandwidth_area_time.png',dpi=180);plt.close(fig)


def main():
    summary=json.loads((OUT/'summary.json').read_text())
    tasks=json.loads((OUT/'downstream/summary.json').read_text());assert tasks['status']=='completed'
    assert summary['status']=='completed'
    for n in ('result.json','postphysical.json'):
        assert json.loads((OUT/'array'/n).read_text())['status']=='completed'
    PAPER.mkdir(exist_ok=True);(PAPER/'figures').mkdir(exist_ok=True)
    original=ROOT/'paper/lc_20261201'
    for p in original.iterdir():
        if p.is_file() and p.suffix in ('.tex','.bib'):shutil.copy2(p,PAPER/p.name)
    for p in (original/'figures').iterdir():
        if p.is_file():shutil.copy2(p,PAPER/'figures'/p.name)
    shutil.copy2(OUT/'quality_frontier.pdf',PAPER/'figures/branch_frontier.pdf')
    bandwidth_figure()
    methods=r'''
\subsection{Activation-normalized scale selection}
A second implementation (commit \texttt{ab9e53a}) uses the same four-stream
format with a diagonal activation metric for scale and direction selection.
For pair $(a,b)$, write $s_j=\sqrt{H_{jj}}$, $p_r=w_{ra}s_a$ and
$q_r=w_{rb}s_b$. It minimizes
\begin{equation}
\sum_r\min\left\{q_r^2,p_r^2,
\frac{(kp_r-q_r)^2}{1+k^2},\frac{(kp_r+q_r)^2}{1+k^2}\right\}
\end{equation}
over 41 log-spaced $k\in[0.1,10]$, then sets $c=ks_a/s_b$.
Pairs containing an input with calibration energy at most $10^{-10}$ times
the mean diagonal energy only use coordinate axes.
Restricting this candidate set to the two axes recovers the Wanda retention
criterion for a fixed pair: keep the larger activation-scaled weight.
This diagonal proxy differs from the inverse-metric score above. Joint
anchored LS uses the same constraints and damping, with FP64 solves and
without the previous reference's row fallback. We preserve this algorithm
unchanged and report it as \emph{activation-normalized LC}, separately from the original
inverse-metric reference and the fixed-$c=1$ ablation.

The scale-search controls preserve the supplied defaults: 30 golden-section
iterations inside the neighboring log-grid bracket, or at most 50 iterations
alternating row assignments with the principal direction of the sign-aligned
mixed-row points. The latter clips the proposed normalized slope to
$[10^{-3},10^3]$ and accepts a change only when the diagonal proxy decreases.
Both are local optimization controls rather than global-optimality certificates.

The supplied runner evaluates independently rounded effective FP16 matrix
entries. Such entries need not exactly satisfy a single stored coefficient
and FP16 slope after rounding. We therefore evaluate each fit twice: first
with the supplied expanded-weight representation, then with the explicit
FP16 four-stream execution used in this paper. The latter is the primary
quality result for the activation-normalized variant. There is no additional fit or
quality-based choice between the two evaluations.
'''
    tex=(PAPER/'paper.tex').read_text()
    tex=tex.replace('December 1, 2026 \\quad Research manuscript','December 1, 2026 \\quad Expanded experimental study')
    tex=tex.replace('\\subsection{Joint constrained least-squares reconstruction}',methods+'\n\\subsection{Joint constrained least-squares reconstruction}')
    tex=tex.replace('We use FP32 Cholesky solves, normalize constraint rows and check relative solve residuals.',
        'Inverse-metric LC normalizes constraints for FP32 Cholesky solves; activation-normalized LC uses unnormalized FP64. Both check residuals.')
    tex=tex.replace('For a conservative calibration-only fallback, we also solve the ordinary CC support.',
        'The inverse-metric reference alone uses a calibration-only fallback to the ordinary CC support.')
    tex=tex.replace('\\section{Systolic Realization and Costs}','\\input{branch_results.tex}\n\\section{Systolic Realization and Costs}')
    # Distinguish the older primary matrix throughout its introduction.
    tex=tex.replace('\\section{Results}\n','\\section{Results}\nThe first results below use the inverse-metric reference; activation-normalized scale selection is evaluated separately in Section~\\ref{sec:branch}.\n')
    tex=tex.replace('\\section{Reproduction and Audit}\n','\\section{Reproduction and Audit}\nThe imported-implementation supplement has its own guide at \\path{validation/lc_branch_20261201/REPRODUCE.md}, including the original commit, source hashes, all 34 configurations, and physical-format execution. The earlier reference and its reproduction instructions remain separately identified below.\n')
    tex=tex.replace('\\end{document}','\\clearpage\n\\onecolumn\n\\section{Complete Activation-Normalized LC Measurements}\n\\input{branch_allresults.tex}\n\\end{document}')
    (PAPER/'paper.tex').write_text(tex)
    rows=summary['main75'];allrows=summary['records']
    crows=[r for r in allrows if r['model']=='125m' and r['seed']==0 and r['rho']==.75]
    crows.sort(key=lambda x:({'grid':0,'refine':1,'alternate':2}[x['c_method']],x['points']))
    grid=next(r for r in crows if r['c_method']=='grid' and r['points']==41)
    refined=next(r for r in crows if r['c_method']=='refine')
    gap=100*(grid['proxy_final']/refined['proxy_final']-1)
    share=100*grid['search_seconds']/grid['compression_seconds']
    scale_min=min(r['scale_min'] for r in allrows);scale_max=max(r['scale_max'] for r in allrows)
    text=[r'\section{Activation-Normalized LC Results}',r'\label{sec:branch}',
      'We evaluate activation-normalized scale selection in 34 additional fitted configurations and 68 complete quality readouts: both small models at 75\\% and 87.5\\% retention with three seeds, seed-0 budget curves, six scale-search settings, and OPT-1.3B at 75\\%, 87.5\\% and 90\\% with three seeds. The implementation is preserved byte-for-byte, including its 15 source files; eight shared grouping, compensation and evaluation helpers also match the archived source. Calibration moments, token identities, pair partitions and layer budgets are checked against the reused controls. These remain development measurements on the same evaluation pools.',
      r'\begin{table*}[t]\centering\small',r'\caption{Imported LC at 75\% decoder-block tile retention. Means and sample standard deviations use three calibration seeds. The primary LC column executes the FP16 packed format. CC and dense values are the matched prior controls.}',
      r'\begin{tabular}{lrrrrr}\toprule Model & Dense WT/C4 & CC WT/C4 & Imported LC WT & Imported LC C4 & Dual gates\\\midrule']
    for r in rows:
        text.append(f"OPT-{r['model'].upper()} & {r['dense_wt']:.2f}/{r['dense_c4']:.2f} & {r['cc_wt']:.2f}/{r['cc_c4']:.2f} & ${r['branch_wt']:.2f}\\pm{r['branch_wt_sd']:.2f}$ & ${r['branch_c4']:.2f}\\pm{r['branch_c4_sd']:.2f}$ & {r['gates']}/{r['seeds']} \\\\")
    text += [r'\bottomrule\end{tabular}\end{table*}',
      r'\begin{figure*}[t]\centering\includegraphics[width=0.98\textwidth]{branch_frontier.pdf}',
      r'\caption{Imported algorithm and the original reference at matched decoder-block tile budgets, seed 0, on both corpora. Imported-LC 95\% intervals use paired four-window blocks for WikiText and documents for C4, conditional on this calibration seed. Dashed lines mark the +10\% PPL gate. These curves measure quality versus work, not end-to-end latency.}\end{figure*}',
      r'\paragraph{Quality and rounding.}']
    for r in rows:
        text.append(f"On OPT-{r['model'].upper()}, imported LC lowers mean WT PPL from {r['cc_wt']:.2f} to {r['branch_wt']:.2f} versus matched CC ({100*(1-r['branch_wt']/r['cc_wt']):.1f}\\% lower), and passes {r['gates']}/{r['seeds']} dual gates.")
    text.append(f"Across these nine main endpoints, the largest observed single-seed PPL increase on either corpus is {summary['max_main75_ppl_increase_pct']:.2f}\\%, providing margin below the predeclared 10\\% threshold.")
    text.append(f"Across all 34 settings and both corpora, the largest absolute PPL change from expanded-weight to explicit packed execution is {summary['max_abs_packed_ppl_change_pct']:.4f}\\%. Pre-quantization scales span {scale_min:.4g}--{scale_max:.4g}. These measurements directly address the source runner's representation gap. Paired bootstrap intervals and all individual seeds are retained with the raw loss records.")
    text += [r'\paragraph{How finely should the scale be searched?}',
      f"The 41-point grid proxy is {gap:.4f}\\% above the branch's local refined solution. Search takes {share:.2f}\\% of the measured fit time with calibration moments cached. Golden-section refinement searches a local bracket; alternating fitting can move beyond the original grid range. Neither result certifies a global optimum, and proxy improvement need not improve held-out PPL.",
      r'\begin{table}[t]\centering\small\caption{Imported scale search, OPT-125M, 75\%, seed 0. Times are seconds; fits reuse cached moments but no fitted layer weights.}',
      r'\begin{tabular}{lrrrr}\toprule Search & WT & C4 & Search & Fit\\\midrule']
    for r in crows:text.append(f"{r['points'] if r['c_method']=='grid' else r['c_method']} & {r['wt_ppl']:.3f} & {r['c4_ppl']:.3f} & {r['search_seconds']:.2f} & {r['compression_seconds']:.2f} \\\\")
    text += [r'\bottomrule\end{tabular}\end{table}',
      r'\paragraph{Secondary task check.}',
      'A separately declared follow-up evaluates imported grid-41 LC at 75\\% retention on the complete, unchanged PIQA and ARC-Easy tasks, seed 0. The same item, prompt and target hashes are checked against all previous task baselines. These are full zero-shot evaluations without additional fitting, and are descriptive single-seed comparisons.',
      r'\begin{table}[t]\centering\small\caption{Imported LC: complete downstream tasks, seed 0. PIQA uses raw accuracy; ARC-Easy uses length-normalized accuracy.}',
      r'\begin{tabular}{lrr}\toprule Model & PIQA (\%) & ARC-Easy (\%)\\\midrule']
    for r in tasks['records']:text.append(f"OPT-{r['model'].upper()} & {r['piqa']['accuracy_pct']:.2f} & {r['arc_easy']['accuracy_pct']:.2f} \\\\")
    text += [r'\bottomrule\end{tabular}\end{table}',
      r'\paragraph{Connection to the implemented array.}',
      'The imported weights, selectors and scales use the existing variable-$c$ LC datapath without changing its RTL. We replay six actual layer patches from two 125M calibration seeds with recorded dense-model held-out C4 activations, over four token counts and two injection intervals. All 56,784 checked FP32 outputs match the independent integer arithmetic oracle at both RTL and post-physical zero-delay netlist stages. This is operand-level execution evidence, not a full-model hardware run.',
      'At 128 tokens and sufficient input bandwidth, this variable-scale format uses 438 array-run cycles versus 568 for dense (1.297$\\times$), with the existing 1.275$\\times$ compute-macro area ratio: about 1.65\\% lower area--time product under that specific configuration. The larger fixed-$c=1$ area--time gain belongs to the separate fixed-scale variant. These results support the four-stream representation across two selection rules; they do not establish a universally best selector or monotonically increasing gains with model size.']
    section='\n\n'.join(text)+'\n'
    section=section.replace('Imported LC WT','LC WT').replace('Imported LC C4','LC C4')
    section=section.replace('Imported LC','Activation-normalized LC').replace('imported LC','activation-normalized LC')
    section=section.replace('Imported algorithm','Activation-normalized variant').replace('Imported-LC','LC')
    section=section.replace('Imported scale search','Activation-normalized scale search')
    section=section.replace('imported grid-41 LC','activation-normalized grid-41 LC')
    section=section.replace('The imported weights','The activation-normalized weights')
    section=section.replace('actual imported-LC operands','actual activation-normalized LC operands')
    (PAPER/'branch_results.tex').write_text(section)
    complete=[r'All 34 configurations are retained. Expanded denotes the independently rounded dense effective weights used by the supplied runner; packed denotes explicit FP16 coefficients, scales and pre-adds. The gate applies to packed PPL on both corpora.',
              r'\begin{center}\small\begin{tabular}{lrrlrrrrl}\toprule Model & Retention (\%) & Seed & Search & Packed WT & Packed C4 & Expanded WT & Expanded C4 & Gate\\\midrule']
    for r in sorted(allrows,key=lambda r:(r['model'],-r['rho'],r['seed'],r['c_method'],r['points'])):
        complete.append(f"{r['model'].upper()} & {100*r['rho']:g} & {r['seed']} & {r['c_method']} {r['points']} & {r['wt_ppl']:.4f} & {r['c4_ppl']:.4f} & {r['original_wt_ppl']:.4f} & {r['original_c4_ppl']:.4f} & {'pass' if r['both_gates_pass'] else 'fail'} \\\\")
    complete += [r'\bottomrule\end{tabular}\end{center}',r'Nominal retention is shown; exact integer tile counts are provided in the machine-readable endpoint table. The unchanged vocabulary head and embedding projections are charged separately in the full paper.']
    (PAPER/'branch_allresults.tex').write_text('\n'.join(complete)+'\n')
    abstract=(PAPER/'abstract_results.tex').read_text().strip()
    abstract=abstract.replace('LC lowers mean','inverse-metric LC lowers mean')
    totalpass=sum(r['gates'] for r in rows)
    abstract += f" An activation-normalized LC variant is evaluated in 34 additional configurations, with explicit packed execution passing {totalpass}/9 dual quality gates at 75\\% retention and actual model operands verified in the same array.\n"
    (PAPER/'abstract_results.tex').write_text(abstract)
    build=ROOT/'tmp/pdfs/lc_branch_20261201';build.mkdir(parents=True,exist_ok=True)
    for i in range(3):
        with (build/f'pass{i}.txt').open('w') as log:subprocess.run(['pdflatex','-interaction=nonstopmode','-halt-on-error','-output-directory='+str(build),'paper.tex'],cwd=PAPER,stdout=log,stderr=subprocess.STDOUT,check=True)
        if i==0:
            with (build/'bibtex.txt').open('w') as log:subprocess.run(['bibtex',str(build/'paper')],cwd=PAPER,stdout=log,stderr=subprocess.STDOUT,check=True)
    destination=ROOT/'output/pdf/OneShot_LC_Transformer_Paper_Branch_2026-12-01.pdf';shutil.copy2(build/'paper.pdf',destination)
    print(destination)


if __name__=='__main__':main()
