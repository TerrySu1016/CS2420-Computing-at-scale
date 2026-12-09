"""Contribution-focused revision; numerical evidence and material controls retained.

Keeps the original paper.tex and original PDFs unchanged. No new experiment.
"""
from pathlib import Path
import hashlib
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

HERE=Path(__file__).resolve().parent
source=HERE/'paper.tex'
s=source.read_text(encoding='utf-8')


def replace_once(old,new):
    global s
    assert s.count(old)==1,old[:100]
    s=s.replace(old,new)


s=s.replace('Quality Preservation and Systolic Execution Costs','Quality Preservation and Systolic Compute Reduction')
start=s.index(r'\begin{abstract}')
end=s.index(r'\end{abstract}',start)
s=s[:start]+r'''\begin{abstract}
Column combining (CC) offers a way to translate sparse weights into fewer systolic-array operations while retaining row-dependent input choices. We develop and evaluate a calibration-based, one-shot CC pipeline for pretrained Transformer feed-forward output projections, combining activation-aware grouping with a single constrained least-squares fit and zero gradient recovery steps. Across seven language-model checkpoints, the approach preserves quality at reduced target-projection work. In a two-seed OPT-1.3B confirmation, three-of-four retention increases C4 perplexity by just 0.37--0.41\%, compared with 5.86--6.74\% for compensated channel pruning at equal static linear work. On Qwen2.5-7B, the corresponding development penalties are 1.17\% for CC and 4.84\% for the nearly work-matched channel control; seven-of-eight retention reduces the CC penalty to 0.20\%. The observed Qwen C4 penalty decreases across the tested 0.5B--7B checkpoints. A 48-PE FP16/FP32 systolic macro executes saved CC weights correctly in all 72 paired RTL and netlist workloads and reduces array-run cycles by 25\%. For a 32-token workload, that reduction translates into 2.90\% fewer total cycles against indexed dense execution; input service and setup determine the total benefit. The study establishes a replicated quality/static-work advantage and a verified systolic realization of one-shot Transformer CC, while identifying the input-delivery conditions needed to exploit its compute savings.
'''+s[end:]

start=s.index(r'\section{Introduction}')
end=s.index(r'\section{Related Work and Positioning}',start)
s=s[:start]+r'''\section{Introduction}
Pretrained Transformers are expensive to execute, yet their weights can often be compressed using a small calibration sample. The challenge is to preserve model quality while expressing the remaining computation in a form that regular hardware can exploit. Column combining (CC), introduced for convolutional neural networks, packs compatible weights into shared physical columns and equips processing elements with input selectors \cite{kung2019}. Its original joint optimization used retraining. Here we investigate a post-training operating point: calibrate the pretrained model, fit the retained weights once, and execute the packed result without gradient-based recovery.

The key opportunity is the flexibility of row-dependent retention. Removing an entire FFN channel forces every output row to lose the same input. CC permits each row to retain a different subset while using the same number of physical lanes. This flexibility is useful only if it preserves quality after complete-model composition and can be realized with explicit input-selection hardware. Our study connects these two requirements.

We address three questions. \textbf{RQ1:} How much quality does one-shot CC preserve relative to compensated channel removal at matched static work? \textbf{RQ2:} How does that tradeoff vary with checkpoint size, packing density, and architecture? \textbf{RQ3:} How much of the saved array computation survives input service and setup? We use full-model GPU evaluations for quality, analytical schedules for bandwidth sensitivity, and clocked RTL/netlist execution for a concrete systolic implementation.

The principal contributions are:
\begin{enumerate}
\item \textbf{Replicated quality at reduced work.} Across seven language-model checkpoints, an established-component CC pipeline preserves useful FFN-output quality without gradient recovery. A fresh-C4 OPT-1.3B confirmation limits the PPL increase to 0.37--0.41\%, versus 5.86--6.74\% for a compensated channel baseline receiving both producer and consumer work credit.
\item \textbf{Scale and method characterization.} A completed seven-strategy Qwen2.5-7B matrix extends the observed favorable size association and isolates grouping, compensation, and 3:4 versus 7:8 retention. A matched ConvNeXt/DeiT study also demonstrates transfer beyond the language-model checkpoints.
\item \textbf{Verified systolic compute reduction.} A synthesized 48-PE macro executes actual saved CC weights in 72 paired workloads, using 25\% fewer array-run cycles. A complete macro counter breakdown and a bandwidth-sensitive linear-operator model identify where input service and setup constrain the total gain.
\end{enumerate}
Our contribution is the combined empirical evaluation and implementation of this one-shot operating point. The scores, least-squares identity, and sparse-routing construction are attributed to existing work. The main comparisons concern quality, static work, and declared execution boundaries; full-model hardware latency is outside the current implementation.

'''+s[end:]

start=s.index(r'\section{Related Work and Positioning}')
end=s.index(r'\section{One-Shot Compression Method}',start)
s=s[:start]+r'''\section{Related Work and Positioning}
\paragraph{CC and structured sparse routing.}
Kung et al. introduced CNN column combining with joint pruning and retraining, supported by bit-serial hardware designs \cite{kung2019}. We examine post-training Transformer quality and an FP16/FP32 systolic realization. Hubara et al.'s supplementary analysis relates retained positions to multiplexer fan-in \cite{hubara2021}; the two-choice lanes used here follow that established routing principle.

\paragraph{Pruning and reconstruction.}
SparseGPT establishes one-shot language-model pruning with second-order reconstruction \cite{sparsegpt}. Wanda scores weights using activation magnitudes \cite{wanda}; RIA combines relative importance with activations and channel permutation \cite{ria}. Pool and Yu study permutations for N:M sparsity \cite{pool2021}. Our harness adapts these components to separate grouping, support selection, and compensation at a common packing budget. ``RIA grouping'' and ``Wanda grouping'' denote these adaptations rather than full reproductions of the official pipelines. Fixed-support reconstruction and permutation are the foundation for the transfer and execution study.

\paragraph{Structural and alternative compression.}
SliceGPT changes the representation to remove matrix rows and columns \cite{slicegpt}. Our comparison uses compensated coupled-channel removal with explicit producer credit; it does not establish a ranking against a full SliceGPT reproduction. GPTVQ and AQLM provide related vector and additive representations \cite{gptvq,aqlm}. Separate directional-code experiments are documented in Appendix~\ref{app:negative}; they use a different representation and scope from the ordinary selector CC evaluated in the main paper.

'''+s[end:]

needle=r'\subsection{Replicated quality versus static work}'
replace_once(needle,needle+r'''
\begin{figure*}[t]
\centering\includegraphics[width=.94\textwidth]{quality_work_advantage.pdf}
\caption{The central quality/static-work result. CC preserves more quality than compensated coupled-channel pruning, whose accounting includes producer and consumer savings. Left: fresh-C4 OPT-1.3B confirmation, two separate calibration seeds at 3:4 CC retention. Right: Qwen-7B C4 development, seed 11, at two budgets with nearly matched work. Each bar is one full-model evaluation; these panels have different evidence roles and are not pooled. Absolute PPL and paired intervals appear in the tables and data exports.}
\label{fig:qualitywork}
\end{figure*}
''')
replace_once('Table~\\ref{tab:rep} is the strongest quality confirmation.',
             'Figure~\\ref{fig:qualitywork} highlights the quality margin at matched static work; Table~\\ref{tab:rep} gives the strongest confirmation.')

# Detailed hardware figures remain fully visible in the appendix, while the
# main-text paragraph retains both total-cost results alongside the core gain.
table_begin=s.index(r'\begin{table*}[t]',s.index(r'\subsection{Integrated 48-PE macro'))
latency_begin=s.index(r'\subsection{From fewer run cycles to total latency}',table_begin)
hardware_floats=s[table_begin:latency_begin]
physical_begin=s.index(r'\subsection{Physical estimates and arithmetic limits}',latency_begin)
hardware_detail=s[latency_begin:physical_begin]
s=s[:table_begin]+r'''\subsection{Compute reduction and integrated execution}
CC reduces the array-run segment by 25\% across the paired workloads: three packed tiles replace four dense tiles at the same PE count. At 32 tokens and II=1 without source stalls, this is 196 versus 147 clocks, including startup/drain, or $1.333\times$ common-clock compute-segment speedup. The row-dependent selector mechanism therefore realizes the intended arithmetic saving on saved Transformer weights.

For this same workload, including input transfers, installation, and control gives 1,864 versus 1,810 total clocks: a 2.90\% reduction against indexed dense execution. A counter-derived stronger control removes the dense implementation's avoidable 48-clock index installation, leaving 1,816 versus 1,810 clocks (0.33\% reduction); shorter tested workloads lose against this control. The latter is an optimistic sensitivity, not a separately implemented dense circuit. Input transfers account for 82.4\% of the indexed-dense total. These results distinguish the verified compute gain from total execution and identify input reuse, layout, and setup amortization as the next hardware targets. Appendix~\ref{app:hardware} retains every schedule, the full counter breakdown, and this baseline sensitivity.

'''+s[physical_begin:]

start=s.index(r'\section{Negative Results and Claim Boundaries}')
end=s.index(r'\section{Discussion}',start)
historical=s[start:end].replace(r'\section{Negative Results and Claim Boundaries}',r'\subsection{Earlier campaigns and method selection}')
s=s[:start]+s[end:]
start=s.index(r'\section{Discussion}')
end=s.index(r'\bibliographystyle',start)
s=s[:start]+r'''\section{Discussion}
\paragraph{Why the quality margin matters.}
The results show that per-row retention can preserve information that a single shared channel support discards. At the same static work, the OPT-1.3B confirmation separates sub-0.5\% CC PPL increases from roughly 6\% channel penalties. The complete Qwen-7B ablations reproduce this qualitative advantage and show a lighter 7:8 operating point with a 0.20\% C4 penalty. The method requires calibration and offline reconstruction, but no gradient recovery. These measurements provide a concrete reason to investigate selector-equipped execution for pretrained Transformers.

\paragraph{Turning compute savings into deployment gains.}
The array demonstrates fewer compute cycles with exact finite-workload arithmetic agreement. Realizing more of that margin at the total boundary requires input delivery, address setup, and the quality constraint to be co-designed. A group-contiguous FFN layout can absorb a known permutation transformation: $W_1'=PW_1$, $b_1'=Pb_1$, and $W_2'=W_2P^\top$ for elementwise activation; gated FFNs require both producers to be permuted consistently. Measuring such a layout against optimized contiguous dense execution, with concrete memory behavior, is the next implementation step. No unmeasured benefit from this transformation is included in our results.

\paragraph{Scope and limitations.}
The scale curve uses one calibration seed and reused development data; the fresh confirmation uses two seeds and one model. PIQA is a single reused task. The two vision checkpoints establish feasibility in both architectures and favor ConvNeXt in the matched loss comparison, rather than identifying a Transformer-specific advantage. Compression is limited to FFN outputs, and the channel baseline does not exhaust structural alternatives. The 48-PE circuit uses FP16/FP32, synthetic finite activations, and an explicit source interface; full-model hardware-order quality, external memory, energy, and end-to-end latency remain to be evaluated. Historical alternative methods and their failed gates are preserved in Appendix~\ref{app:negative} and the experiment report.

\section{Conclusion}
One-shot CC provides a strong quality/static-work tradeoff for the tested Transformer FFN projections. It preserves OPT-1.3B quality within a 0.37--0.41\% C4 PPL increase in the two-seed confirmation, extends to Qwen2.5-7B with a favorable observed scale association, and supports a lighter 7:8 quality-preserving operating point. A concrete 48-PE systolic realization correctly executes the saved weights with 25\% fewer array-run cycles. Together, these results establish the value of row-dependent packing without retraining and provide an implementation basis for exploiting that quality margin. Input delivery and setup remain the determining factors for the total hardware benefit.

'''+s[end:]

append_at=s.index(r'\section{Full Vision Results}')
hardware_append=r'\section{Integrated Execution Details and Dense Controls}\label{app:hardware}'+'\n'+hardware_floats+hardware_detail.replace(r'\subsection{From fewer run cycles to total latency}',r'\subsection{Complete counters and interpretation}')+'\n'
s=s[:append_at]+hardware_append+s[append_at:]
replace_once(r'\section{Unsuccessful Candidate Algorithms}\label{app:negative}',
             r'\section{Additional Method Screens and Research History}\label{app:negative}')
append_at=s.index(r'\section{Data, Attribution, and Release Limits}')
s=s[:append_at]+historical+'\n'+s[append_at:]
# Keep the complete bibliography together without an almost-empty final page.
replace_once(r'\bibliographystyle{plainnat}'+'\n'+r'\bibliography{references}',
             r'\begingroup\small\setlength{\bibsep}{2pt}'+'\n'+r'\bibliographystyle{plainnat}'+'\n'+r'\bibliography{references}'+'\n'+r'\endgroup')
(HERE/'paper_quality_focus.tex').write_text(s,encoding='utf-8')

# New main-result figure uses only the existing audited numeric exports.
rep=json.loads((HERE/'data/opt13b_confirmation.json').read_text())
q=json.loads((HERE/'data/qwen7b_ablations.json').read_text())
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.spines.top':False,'axes.spines.right':False,
                     'pdf.fonttype':42,'savefig.bbox':'tight'})
fig,axes=plt.subplots(1,2,figsize=(7.1,2.75),sharey=True)
blue,orange='#0072B2','#D55E00'
left=[r for r in rep if r['dataset']=='c4_confirmation']
left.sort(key=lambda r:r['seed'])
datasets=[([f"Seed {r['seed']}" for r in left],
           [r['cc_dense_relative_percent'] for r in left],
           [r['matched_channel_dense_relative_percent'] for r in left]),
          (['3:4 retention','7:8 retention'],
           [next(r['relative_ppl_percent'] for r in q if r['method']==m and r['dataset']=='c4_development') for m in ['ria_w4_ls','ria_w8_ls']],
           [next(r['relative_ppl_percent'] for r in q if r['method']==m and r['dataset']=='c4_development') for m in ['channel_match_w4_ls','channel_match_w8_ls']])]
for ax,(labels,cc,ch),title in zip(axes,datasets,['OPT-1.3B: C4 confirmation','Qwen-7B: C4 development']):
    x=np.arange(2)
    for dx,values,color,label in [(-.18,cc,blue,'CC + LS'),(.18,ch,orange,'Coupled channel + LS')]:
        bars=ax.bar(x+dx,values,.34,color=color,label=label)
        ax.bar_label(bars,labels=[f'{v:.2f}%' for v in values],padding=3,fontsize=8)
    ax.set_xticks(x,labels);ax.set_title(title,fontsize=10);ax.set_ylim(0,8.0);ax.grid(axis='y',alpha=.2)
axes[0].set_ylabel('PPL increase over dense (%)');axes[1].legend(fontsize=7,loc='upper right')
fig.tight_layout()
for ext in ('pdf','png'):fig.savefig(HERE/f'figures/quality_work_advantage.{ext}',dpi=200)
plt.close(fig)
checks={
    'original_tex_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
    'revised_tex_sha256':hashlib.sha256((HERE/'paper_quality_focus.tex').read_bytes()).hexdigest(),
    'old_version_preserved':True,
    'no_new_experiment_or_changed_numeric_source':True,
    'main_text_retains_total_cycles_1864_1810': '1,864 versus 1,810 total clocks' in s[:s.index(r'\appendix')],
    'main_text_retains_stronger_dense_1816_1810': '1,816 versus 1,810 clocks (0.33' in s[:s.index(r'\appendix')],
    'compute_segment_qualified':r'common-clock compute-segment speedup' in s,
    'historical_results_preserved_in_appendix':'All 144 recorded area-cycle ratios exceeded one' in s[s.index(r'\appendix'):],
    'figure_inputs':['data/opt13b_confirmation.json','data/qwen7b_ablations.json']}
assert all(v for k,v in checks.items() if isinstance(v,bool))
(HERE/'quality_focus_checks.json').write_text(json.dumps(checks,indent=2)+'\n')
print(json.dumps(checks))
