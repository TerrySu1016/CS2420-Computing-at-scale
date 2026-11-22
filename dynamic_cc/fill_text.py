"""Prose for the report (numbers taken from results/*.csv via make_report.ctx; checked by hand)."""
T = {}
T['SUMMARY'] = """
<div class="box">
<ul>
<li><b>What we tested.</b> A new form of column combining that uses ReLU activation sparsity instead of weight pruning:
groups of α fc2 inputs share one array line, and each token sends only the input that fired. Run on OPT-125M, 1.3B and 6.7B
on a free Colab T4, against the team's static CC + repair, 2:4 sparsity + repair, and two weaker groupings, with 3 calibration seeds
on 125M and 1.3B.</li>
<li><b>Main result.</b> At <b>75% of array cells</b> (fc2 at α=4), dynamic CC stays within <b>+0.7% / +0.1% / +0.2%</b> of dense perplexity
on OPT-125M / 1.3B / 6.7B (29.01, 15.15, 11.13 vs 28.80, 15.13, 11.11), with zero-shot accuracy unchanged within noise (125M, 1.3B).
At the same cell count, static CC + repair is +63% / +120%. 2:4 + repair is +5.2% / +2.6% while using <i>more</i> cells (83%).
Every dynamic CC setting with co-firing groups passes the team's +10% gate, up to α=8 (70.8% cells: +3.1% / +1.5% / +1.0%).</li>
<li><b>Grouping matters.</b> Packing neurons that rarely fire together drops about 3× fewer nonzero inputs than random or fixed blocks
(OPT-1.3B, α=4: 3.2% vs 9.1%). Fixed blocks are the closest prior work, S2TA-style. At α=8 on OPT-125M this is the difference between passing (+3.1%) and failing (+11%) the gate.</li>
<li><b>Honest limits.</b> (1) Dynamic CC keeps every weight: it saves array cells, multipliers and compute energy, <b>not weight memory</b>,
so it does not speed up memory-bound batch-1 decoding. (2) It only applies where inputs are exact zeros (ReLU fc2). The attention projections
still need static methods, and adding static pairs there breaks the gate (+42% at 62.5% cells). (3) Cell area and speed are first-order estimates
(about 1.31× prefill at α=4), not RTL.</li>
<li><b>Recommendation.</b> Use dynamic CC on fc2 as the project's main positive result, framed as "compute cells, not memory".
Pair it with dense or carefully allocated attention, and synthesize one dynamic cell with the team's Nangate45 flow before the final report.</li>
</ul></div>"""

T['FIRE'] = """We measured it on C4: on average only <b>6.1% / 3.9% / 3.2%</b> of fc2 inputs are nonzero on a token in OPT-125M / 1.3B / 6.7B
(per-layer range 0.2% to 9.4%; the early layers of OPT-6.7B fire below 1%)."""

T['RESULTS_TEXT'] = """
<ul>
<li><b>Dynamic CC with co-firing groups is nearly free up to α=4</b> on all three models. Seed-to-seed spread is tiny (±0.02 PPL),
and the cost shrinks with model size (α=8: +3.1% → +1.5% → +1.0%), because larger OPTs fire fewer neurons per token.</li>
<li><b>Static CC + repair</b> (the team's method, applied uniformly to fc2) passes nothing at these cell counts: +12.8% / +13.0% already at α=2,
and it collapses at α=8. This matches the team's earlier finding that one-shot static CC needs careful per-layer allocation to stay under the gate.
For reference, the team's best tuned allocation reached 35.70 PPL (+24%) at its 75% weight budget on OPT-125M. Note that budget counts stored weights, while ours counts cells.</li>
<li><b>2:4 + repair</b> is the strongest static baseline (+5.2% / +2.6% at 83% cells), but dynamic CC at α=4 is better and uses fewer cells (75%).</li>
<li><b>Same rule, worse groups:</b> random and fixed-block groupings lose 2–4× more quality than co-firing groups at every α.</li>
</ul>"""

T['LM_TEXT'] = """<p>Zero-shot accuracy follows perplexity. Dynamic CC is within about ±0.7 points of dense on every task at α=2–8
(mean 44.9 vs 44.8 on 125M; 58.9 vs 58.4 on 1.3B; {{LM67}}). Static CC at α=4 loses 2.5 points (125M) and 4.5 points (1.3B), and 2:4 loses 0.6 points on both.
OPT-125M uses the full test sets. OPT-1.3B uses the first 1,000 examples per task, to fit the free GPU time (standard error about ±1.4 to 1.6 points).</p>"""

T['CONF_TEXT'] = """<p>With co-firing groups, a group has two or more active inputs on only 3–4% of the tokens where it is active at α=4,
and the inputs that do get dropped are small: under 1% of the |x|·‖w‖ energy on 1.3B and 6.7B. Random and fixed-block groups conflict 2–3.5× more often.
Serializing conflicts instead of dropping them would be exact but expensive. In a 128-line tile running in lockstep, any conflict on any line stalls the whole tile,
which costs 28–36% extra cycles at α=4. Dropping is therefore the right default, and the quality numbers above already include it.</p>"""

T['FULL_TEXT'] = """<p>fc2 is one third of the linear-layer cells, so fc2 alone can reach at most about 71% of cells. To go lower, we also paired the attention
projections with static CC + repair. That breaks the gate for both fc2 variants: 62.5% cells gives +42% PPL even with dynamic fc2. Still, dynamic fc2 roughly halves the damage
compared with static fc2 (+42% vs +139% on 125M; +42% vs +257% on 1.3B). Attention inputs are dense LayerNorm outputs with no exact zeros, so the dynamic trick does not
apply there. <b>The whole-model target below about 70% cells therefore depends on a better attention method</b>, for example the team's sensitivity-based tile allocation,
which we did not reimplement here.</p>"""

T['HW_TEXT'] = """
<ul>
<li><b>Area.</b> A dynamic cell stores α weights and picks one with a tag. Our estimate is +5.6% / +12.6% / +29.6% cell area for α=2/4/8, versus +4.1% / +8.3% / +19.4%
for a static CC cell (the team's measured selector). Even so, fc2 at α=4 needs only 0.25 × 1.126 ≈ 28% of the dense fc2 array area, and the whole linear-layer array about 76%.</li>
<li><b>Input delivery (Kung's question).</b> Static CC must route α inputs to every cell. Dynamic CC sends <b>one value plus a log₂α-bit tag</b> per line per token.
The per-group "pick the active input" logic sits once at the array edge and is shared by all columns of that line.</li>
<li><b>Speed.</b> Prefill and batched execution, which are compute-bound, improve in proportion to cells: an estimated 1.31× at α=4 and 1.38× at α=8 on a 128×128 array.
That includes the α× longer weight fill per fold, and drops to 1.27× / 1.32× if conflicts are serialized. Unlike GPU activation-sparsity methods, it should not degrade
with batching, because each token picks its own input inside the array (not yet tested in simulation).</li>
<li><b>Memory.</b> Stored weights stay at 100%, so weight traffic per token is unchanged and batch-1 decode, which is limited by memory bandwidth, gets <b>no</b> speedup.
Static CC and 2:4 do shrink weight memory. This is the main trade-off to state clearly in the report.</li>
</ul>"""

T['LIMITS'] = """<ul>
<li><b>Not a memory saving.</b> The comparison is at equal array cells. At equal stored weights, dynamic CC saves nothing.</li>
<li><b>ReLU only.</b> OPT has exact zeros at fc2. Modern SwiGLU models (Llama, Qwen) do not. They would need ReLU-fied checkpoints (e.g., ProSparse-Llama-2-7B, about 89% zeros) or activation thresholding (TEAL/CATS-style). Untested.</li>
<li><b>Hardware is estimated.</b> The cell area adds register cost to the team's measured selector, and cycles use the SCALE-Sim fold model. There is no RTL, no power numbers, and no edge-logic design yet.</li>
<li><b>Baseline settings.</b> RIA groups were computed without RIA's LSA refinement (too slow on a T4). OPT-1.3B static baselines used the team's fixed-mask OBS repair instead of exact row LS. Static CC was applied uniformly, not with the team's tuned per-layer allocation. All of these could make the static numbers somewhat pessimistic. The team's own tuned 75% result (35.70) is quoted for reference.</li>
<li><b>Coverage.</b> OPT-6.7B: 1 seed, 64 calibration windows, dynamic CC only. Zero-shot on 1.3B used 1,000 examples per task. The 6.7B zero-shot run did not finish before the free Colab session ended. lm-eval 0.4.13 (the team pinned 0.4.4, which no longer loads these datasets on current Colab). Calibration is dense (non-sequential), as in the team pipeline.</li>
<li><b>Novelty.</b> The closest prior work is S2TA (HPCA 2022): per-block activation top-k, fixed contiguous blocks, fine-tuned CNNs. LLM activation-sparsity methods (Deja Vu, TEAL, CATS) target GPUs and CPUs, and the team's literature note lists activation-routing work (arXiv 2602.06183). We found no prior work that packs co-firing-disjoint neurons onto shared systolic lines without retraining, but a deeper search is needed before claiming it.</li>
</ul>"""

T['NEXT'] = """<ol>
<li><b>Monday slides:</b> Figure 1 + Table 1 headline (three models at 75% cells) + the memory caveat. These alone answer "what is new" and "how do inputs reach the cell".</li>
<li><b>Whole model:</b> combine dynamic fc2 (α=4–8) with the team's sensitivity-allocated attention CC and compare at matched cells against the team's 30.23 / 35.70 points.</li>
<li><b>Hardware:</b> synthesize one dynamic cell (α weights + tag mux) and the edge selector with the existing Nangate45 flow. Replace the estimates in Table 5.</li>
<li><b>Generality:</b> one SwiGLU model with ReLU-fication or thresholding (e.g., ProSparse-Llama-2-7B) on Colab.</li>
<li><b>Rigor:</b> official C4-validation PPL and full zero-shot sets for 1.3B/6.7B, plus 2 more 6.7B seeds if GPU time allows.</li>
</ol>"""

T['TEAM_TEXT'] = """<p>The team's best static recipes pass the gate only with about <b>87.5% or more of the cells</b>
(OPT-125M 30.23, OPT-350M 24.72, OPT-1.3B 15.30) and fail at 75% (35.70, +24%; 29.73, +30%). Dynamic CC passes at 75% and 70.8% of cells on
every model we ran. On OPT-1.3B, the team's fc2-only static CC at 87.5–90% is about as good as dynamic CC (+1.1% / −1.3%). <b>The gain from dynamic CC
is in the more compressed regime, not at mild compression.</b> The team's frozen main study (Nov 11) also found that static CC passes the gates at 82–87.5%
but costs 0.6–3.6% more than a structured-pruning control once selector and routing costs are counted. That whole-workload cost comparison has not been redone
for dynamic CC.</p>"""

# ---------------- 11/22 update: measured hardware, conflict rules, team comparison ----------------
T['SUMMARY'] = """
<div class="box">
<ul>
<li><b>What we tested.</b> A new form of column combining that uses ReLU activation sparsity instead of weight pruning:
groups of α fc2 inputs share one array line, and each token sends only the input that fired. Run on OPT-125M, 1.3B and 6.7B
on a free Colab T4, against the team's static CC + repair, 2:4 sparsity + repair and two weaker groupings, with 3 calibration seeds
on 125M and 1.3B. <b>New today:</b> the cell and its edge logic were built in RTL and pushed through the team's own Nangate45 flow.</li>
<li><b>Quality.</b> At <b>75% of array cells</b> (fc2 at α=4), dynamic CC stays within <b>+0.7% / +0.1% / +0.2%</b> of dense perplexity
on OPT-125M / 1.3B / 6.7B (29.01, 15.15, 11.13 vs 28.80, 15.13, 11.11), with zero-shot accuracy unchanged within noise (125M, 1.3B).
At the same cell count, static CC + repair is +63% / +120%. 2:4 + repair is +5.2% / +2.6% while using more cells (83%).
The team's best tuned static recipe needs about 87.5% of cells to pass the +10% gate (35.70 PPL, +24%, at 75% on OPT-125M).
Dynamic CC passes up to α=8 (70.8% of cells) on every model.</li>
<li><b>Hardware, measured.</b> With the same tools, library and FMA as the team's study (our run reproduces their static-cell areas exactly),
the <b>dynamic cell is slightly smaller than the static cell</b>: +3.3% / +7.4% / +17.3% post-route area over a plain PE at α=2/4/8, vs
+4.2% / +8.2% / +19.4% for static CC. Its clock is the same at α=2 and 4, and 3% slower at α=8. It needs 16+log₂α activation wires per cell instead of 16α.
The edge selector is cheap if it keeps the largest |x|: 0.4–1.7k µm² per line (+0.1–0.3% per cell on a 128-wide array), meeting 5 ns.
That cheap rule is <b>as accurate as the exact |x|·‖w‖ rule</b> (OPT-125M, 3 seeds).</li>
<li><b>Honest limits.</b> (1) Dynamic CC keeps every weight: it saves array cells and compute, <b>not weight memory</b>,
so memory-bound batch-1 decoding gets no faster. (2) It only applies where inputs are exact zeros (ReLU fc2). The attention projections
still need static methods, and adding static pairs there breaks the gate (+42% at 62.5% cells). (3) Hardware is measured per cell; array-level
wiring, power and a full-workload cost comparison are not done.</li>
<li><b>Recommendation.</b> Make dynamic CC on fc2, with the cheap |x| selector, the project's main positive result, framed as "fewer and no-larger
cells for the FFN, not less memory". Next: attention allocation and an array-level cost comparison against the team's structured-pruning control.</li>
</ul></div>"""

T['PHYS_NOTE'] = """Post-route numbers use native OpenROAD 26Q3 (nixpkgs; the team used 26Q2) with the team's unchanged physical flow (5 ns, global-route RC, ideal clock).
It reproduces their static cells within 0.1% (e.g. α=2: 5160 vs 5157 µm²). "Period needed" = 5 ns − register-to-register slack."""

T['HWM_TEXT'] = """<ul>
<li><b>The new cell is not bigger.</b> Both cells hold the same number of flip-flops (16α + 80 + log₂α). The static cell registers α incoming activations and one weight;
the dynamic cell registers one activation and α weights, and its mux picks a stored weight instead of an incoming activation. Measured, the dynamic cell comes out 0.5–1.9%
smaller than the static cell at every α (mapped and post-route), with the same timing at α=2/4 and 0.2 ns slower at α=8. Neither meets 5 ns; the shared FP16 FMA is the
bottleneck, exactly as in the team's study.</li>
<li><b>Input delivery, measured from the RTL (Kung's question).</b> Per cycle a static cell needs 16α activation bits from its neighbour (64 at α=4); a dynamic cell needs 16 + log₂α (18 at α=4),
3.6× fewer. The weight-load path is wider (α weights per cell), but it is used only when a new weight fold is loaded, and the cycle model below already charges α× longer loads.</li>
<li><b>Edge logic.</b> One selector per array line, shared by every column of that line. The exact rule needs α FP16 multipliers (3.3k–13.3k µm² per line, and it misses 5 ns at α=8).
The cheap rule is only magnitude comparators: 0.42k / 0.84k / 1.74k µm² per line, meeting 5 ns with ≥1.2 ns slack. That is +0.07% / +0.13% / +0.27% of a plain PE per cell on a
128-column array, or 4× that on a 32-column array.</li>
</ul>"""

T['RULE_TEXT'] = """<p>Keeping the largest |x| is as good as keeping the largest |x|·‖w‖. The differences are within seed noise and, if anything, favour |x| at α=4 and 8.
Because its selector is about 8× smaller and much faster (Table 6), <b>the cheap rule is the one to build</b>. {{FIRST_TEXT}}</p>"""

T['HW_TEXT'] = """<ul>
<li><b>Area.</b> With measured cells, fc2 at α=4 needs 25% of the dense fc2 cells at 1.075× the area each (cell plus shared cheap selector), about 27% of the dense fc2 array area.
The whole linear-layer array comes to about 76%. That is essentially the same area as static CC at the same α (Table 8), which loses 60–120% perplexity there.</li>
<li><b>Speed.</b> Prefill and batched execution are compute-bound and improve in proportion to cells: an estimated 1.31× at α=4 and 1.38× at α=8 on a 128×128 array, including
the α× longer weight fill per fold. That drops to 1.28× / 1.34× if conflicts are serialized. Because each token selects its own input inside the array, this should not degrade
with batching (not yet tested in simulation). The measured cells run at the same clock as static CC cells at α=2–4.</li>
<li><b>Memory.</b> Stored weights stay at 100%, so weight traffic per token is unchanged and batch-1 decode, which is limited by memory bandwidth, gets <b>no</b> speedup.
Static CC and 2:4 do shrink weight memory. This is the main trade-off to state clearly.</li>
</ul>"""

T['LIMITS'] = """<ul>
<li><b>Not a memory saving.</b> The comparison is at equal array cells. At equal stored weights, dynamic CC saves nothing.</li>
<li><b>ReLU only.</b> OPT has exact zeros at fc2. Modern SwiGLU models (Llama, Qwen) do not, and would need ReLU-fied checkpoints (e.g., ProSparse-Llama-2-7B, about 89% zeros) or activation thresholding. Untested.</li>
<li><b>Hardware scope.</b> The cell and edge selector are synthesized, gate-level verified and placed/routed (single blocks, as in the team's study). There is no full array, clock tree, power, SRAM or weight-reload controller yet, and the whole-array speedups still come from the SCALE-Sim fold model.</li>
<li><b>Baseline settings.</b> RIA groups were computed without RIA's LSA refinement (too slow on a T4). OPT-1.3B static baselines used the team's fixed-mask OBS repair instead of exact row LS. Static CC was applied uniformly, not with the team's tuned per-layer allocation, which is why the team's own tuned results (Table 5) are listed separately.</li>
<li><b>Coverage.</b> OPT-6.7B: 1 seed, 64 calibration windows, dynamic CC only, no zero-shot (the free Colab session ended). Zero-shot on 1.3B used 1,000 examples per task. lm-eval 0.4.13 (the team pinned 0.4.4, which no longer loads these datasets). The conflict-rule study is OPT-125M only.</li>
<li><b>Novelty.</b> The closest prior work is S2TA (HPCA 2022): per-block activation top-k, fixed contiguous blocks, fine-tuned CNNs. LLM activation-sparsity methods (Deja Vu, TEAL, CATS) target GPUs and CPUs, and the team's literature note lists activation-routing work (arXiv 2602.06183). We found no prior work that packs co-firing-disjoint neurons onto shared systolic lines without retraining, but a deeper search is needed before claiming it.</li>
</ul>"""

T['NEXT'] = """<ol>
<li><b>Monday slides:</b> Figure 1, Table 1 (three models at 75% cells), Table 6 (measured cell), and the memory caveat.</li>
<li><b>Whole model:</b> combine dynamic fc2 (α=4–8) with the team's sensitivity-allocated attention CC and compare at matched cells against the team's 30.23 / 35.70 points.</li>
<li><b>Array-level cost:</b> rerun the team's connected-tile and workload-cost study (MAIN_COST_COMPONENTS) with the dynamic cell and cheap selector, against their structured-pruning control.</li>
<li><b>Generality:</b> one SwiGLU model with ReLU-fication or thresholding, plus the cheap rule on OPT-1.3B/6.7B.</li>
<li><b>Rigor:</b> official C4-validation PPL, full zero-shot sets for 1.3B/6.7B, and more 6.7B seeds when GPU time allows.</li>
</ol>"""

if __name__ == '__main__':
    import sys
    src, dst = sys.argv[1], sys.argv[2]
    lm67 = sys.argv[3] if len(sys.argv) > 3 else 'OPT-6.7B pending'
    first_text = sys.argv[4] if len(sys.argv) > 4 else ''
    html = open(src).read()
    for k, v in T.items():
        html = html.replace('{{' + k + '}}', v.replace('{{LM67}}', lm67).replace('{{FIRST_TEXT}}', first_text))
    open(dst, 'w').write(html)
