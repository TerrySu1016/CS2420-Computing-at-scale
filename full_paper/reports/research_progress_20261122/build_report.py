"""Build the dated research synthesis from preserved experiment records.

This report builder starts no experiments and never changes raw evidence.
Install reportlab outside the experiment environment if it is unavailable.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import sys
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CACHE = Path.home() / "AppData/Local/cc-research-cache/research-report-20261122"
DEPS = Path.home() / "AppData/Local/cc-research-cache/report-deps"
if DEPS.exists():
    sys.path.insert(0, str(DEPS))

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak,
    KeepTogether,
)
from pypdf import PdfReader

SOURCES = {
    "E1": ("Completed sequential algorithm campaign", "validation/results/gcp_sequential_20261122a/REPORT.md"),
    "E2": ("Frozen sequential pilot protocol", "validation/cluster_scale/GCP_SEQUENTIAL_PROTOCOL.md"),
    "E3": ("Two seed OPT 1.3B replication", "validation/results/gcp_replication_20261121k/REPORT.md"),
    "E4": ("Six model FFN scale characterization", "validation/results/gcp_scale_20261121/REPORT.md"),
    "E5": ("Directional coding and corrected SparseGPT comparison", "validation/results/gcp_collision_20261122a/REPORT.md"),
    "E6": ("Directional frontend physical and simulation evidence", "validation/results/collision_frontend_20261122c/result.json"),
    "E7": ("Full PIQA evaluation of OPT 1.3B", "validation/results/gcp_downstream_20261121m/REPORT.md"),
    "E8": ("Earlier frozen main study", "validation/MAIN_CONFIRMATION_REPORT.md"),
    "E9": ("Selection sharing scale recovery and allocation study", "ProposalC_Directions_Research_Decision.md"),
    "E10": ("LS aware survivor selection", "validation/LS_SELECTION_REPORT.md"),
    "E11": ("Residual routing and shared shift screens", "validation/routing_graph/STRATEGY_SCREEN_REPORT.md"),
    "E12": ("Primary source novelty audit", "validation/literature/sequential_pairing_boundary_20261122.md"),
    "E13": ("Integrated quality and hardware research update", "validation/GCP_RESEARCH_RESULT.md"),
    "E14": ("Latest collection and backup status", "validation/results/gcp_sequential_20261122a/collector-status.json"),
    "E15": ("Latest stored loss replay", "validation/results/gcp_sequential_20261122a/summary_audit.json"),
}
USED = {}


def read_json(relative):
    path = ROOT / relative
    raw = path.read_bytes()
    USED[relative] = hashlib.sha256(raw).hexdigest()
    return json.loads(raw.decode("utf-8-sig"))


def plot_figures(cache, records, scale):
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "pdf.fonttype": 42, "svg.fonttype": "none"})
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.0))
    for ax, family, names, ticks in zip(
        axes, ("opt", "qwen2"),
        (("facebook/opt-125m", "facebook/opt-1.3b", "facebook/opt-2.7b"),
         ("Qwen/Qwen2.5-0.5B", "Qwen/Qwen2.5-1.5B", "Qwen/Qwen2.5-3B")),
        (("125M", "1.3B", "2.7B"), ("0.5B", "1.5B", "3B")),
    ):
        for method, label, color, shift in (
            ("nm_ria_lsa_ls", "RIA-style + LS", "#135B83", -.035),
            ("nm_wanda_lsa_ls", "Wanda-style + LS", "#BC612F", .035),
        ):
            rows = [next(r for r in scale["rows"] if r["model"] == name
                         and r["method"] == method and r["dataset"] == "c4_development") for name in names]
            y = np.array([r["relative_ppl_percent"] for r in rows])
            ci = np.array([r["descriptive_relative_ppl_95_interval"] for r in rows])
            ax.errorbar(np.arange(3)+shift, y, yerr=np.vstack((y-ci[:, 0], ci[:, 1]-y)),
                        fmt="o-", lw=1.3, markersize=4, capsize=3, color=color, label=label)
        ax.set_xticks(range(3), ticks)
        ax.set_title("OPT / FP16" if family == "opt" else "Qwen2.5 / BF16", weight="bold")
        ax.set_ylabel("C4 PPL increase over own dense model (%)")
        ax.grid(axis="y", alpha=.18)
        ax.set_xlim(-.3, 2.3)
        ax.legend(frameon=False, fontsize=8)
    fig.tight_layout(pad=1.1, w_pad=2)
    fig.savefig(cache / "ffn_scale.png", dpi=200)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(9, 3.35), sharey=True, sharex=True)
    datasets = ("wikitext_validation", "c4_development", "ptb_validation")
    for ax, rec in zip(axes, records):
        for candidate, color, shift, label in (
            ("learned_forward", "#135B83", -.12, "Forward pairing"),
            ("learned_reverse", "#BC612F", .12, "Reverse pairing"),
        ):
            for j, dataset in enumerate(datasets):
                row = next(r for r in rec["decision"]["rows"] if r["candidate"] == candidate and r["dataset"] == dataset)
                lo, hi = [-v for v in row["paired_delta_nll_ci95"][::-1]]
                val = row["nll_gain"]
                ax.errorbar(val, j+shift, xerr=[[val-lo], [hi-val]], fmt="o", color=color,
                            markersize=4, capsize=3, label=label if j == 0 else None)
        ax.axvline(0, color="#333333", lw=.8)
        ax.axvline(.03, color="#777777", ls=":", lw=1)
        ax.set_title(rec["model"]["model_id"].split("/")[-1], weight="bold")
        ax.set_yticks(range(3), ("WikiText", "Fresh C4", "PTB"))
        ax.set_ylim(2.5, -.5)
        ax.set_xlim(-.034, .037)
        ax.set_xlabel("NLL gain over strongest same-format control\n(nats/token; positive is better)")
        ax.grid(axis="x", alpha=.15)
        ax.legend(frameon=False, fontsize=8, loc="lower right")
    fig.tight_layout(pad=1.0, w_pad=2)
    fig.savefig(cache / "algorithm_effect.png", dpi=200)
    plt.close(fig)


def validate_latest(records):
    replay = []
    for r in records:
        assert r["status"] == "completed" and len(r["methods"]) == 9
        assert r["gradient_updates"] == 0
        assert r["calibration"] == {"seed": 59, "samples": 128, "length": 2048,
                                    "propagation": "method-specific earlier blocks"}
        for name, m in r["methods"].items():
            assert m["status"] == "completed"
            for dataset, ev in m["evaluation"].items():
                mean = float(np.mean(ev["window_nll"]))
                assert abs(mean-ev["nll_nats"]) < 1e-10
                assert abs(math.exp(mean)-ev["ppl"]) < 1e-8
        controls = ("static_codes", "fixed_forward", "fixed_reverse")
        for candidate in ("learned_forward", "learned_reverse"):
            primary_pass = []
            for dataset in ("wikitext_validation", "c4_development", "ptb_validation"):
                values = {k: v["evaluation"][dataset] for k, v in r["methods"].items()}
                control = min(controls, key=lambda k: values[k]["nll_nats"])
                gain = values[control]["nll_nats"]-values[candidate]["nll_nats"]
                row = next(x for x in r["decision"]["rows"] if x["candidate"] == candidate and x["dataset"] == dataset)
                assert row["strongest_same_format_control"] == control
                assert abs(gain-row["nll_gain"]) < 1e-12
                if dataset != "ptb_validation":
                    excess = values[control]["nll_nats"]-values["dense"]["nll_nats"]
                    passed = excess > 0 and gain >= .03 and gain/excess >= .10 and values[candidate]["ppl"] <= 1.2*values["dense"]["ppl"]
                    primary_pass.append(passed)
                else:
                    passed = gain >= -.01
                    overall = all(primary_pass) and passed
                assert passed == row["gate_passed"]
            assert not overall
        assert r["decision"]["eligible"] is False and r["decision"]["selected"] is None
        replay.append({"model": r["model"]["model_id"], "methods": 9, "dataset_evaluations": 27,
                       "ppl_replayed": True, "point_gate_replayed": True,
                       "bootstrap_intervals": "retained from raw record, not recomputed here"})
    return replay


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    args = ap.parse_args()
    cache = args.cache
    cache.mkdir(parents=True, exist_ok=True)
    output = ROOT / "output/pdf/ProposalC_Research_Progress_Report_2026-11-22.pdf"
    output.parent.mkdir(parents=True, exist_ok=True)
    records = [read_json(f"validation/results/gcp_sequential_20261122a/{f}-pilot.json") for f in ("opt", "qwen")]
    scale = read_json("validation/results/gcp_scale_20261121/summary.json")
    replica = read_json("validation/results/gcp_replication_20261121k/summary.json")
    coding = read_json("validation/results/gcp_collision_20261122a/summary.json")
    hardware = read_json("validation/results/collision_frontend_20261122c/result.json")
    piqa = read_json("validation/results/gcp_downstream_20261121m/summary.json")
    collection = read_json("validation/results/gcp_sequential_20261122a/collector-status.json")
    replay = validate_latest(records)
    assert replica["gate_passed"] is True
    assert all(x["status"] == "TERMINATED" for x in collection["machines"])
    assert all(x["final_backup_exit_code"] == 0 for x in collection["backups"].values())
    for label, (_, relative) in SOURCES.items():
        USED[relative] = hashlib.sha256((ROOT / relative).read_bytes()).hexdigest()
    plot_figures(cache, records, scale)

    fontdir = Path("C:/Windows/Fonts")
    for name, file in (("Report", "arial.ttf"), ("ReportBold", "arialbd.ttf"), ("ReportItalic", "ariali.ttf")):
        pdfmetrics.registerFont(TTFont(name, str(fontdir / file)))
    pdfmetrics.registerFontFamily("Report", normal="Report", bold="ReportBold", italic="ReportItalic", boldItalic="ReportBold")
    styles = {
        "body": ParagraphStyle("body", fontName="Report", fontSize=10, leading=14.4, spaceAfter=8, textColor=colors.HexColor("#20262C")),
        "small": ParagraphStyle("small", fontName="Report", fontSize=8.6, leading=11.8, spaceAfter=6, textColor=colors.HexColor("#4A535B")),
        "h1": ParagraphStyle("h1", fontName="ReportBold", fontSize=19, leading=23, spaceAfter=14, textColor=colors.black),
        "h2": ParagraphStyle("h2", fontName="ReportBold", fontSize=12, leading=16, spaceBefore=8, spaceAfter=7, textColor=colors.black),
        "title": ParagraphStyle("title", fontName="ReportBold", fontSize=26, leading=31, spaceAfter=13, textColor=colors.black),
        "cell": ParagraphStyle("cell", fontName="Report", fontSize=8.6, leading=11.6, spaceAfter=0),
        "head": ParagraphStyle("head", fontName="ReportBold", fontSize=8.6, leading=11.4, textColor=colors.white),
        "ref": ParagraphStyle("ref", fontName="Report", fontSize=8.2, leading=10.5, spaceAfter=6, splitLongWords=True),
    }
    story = []
    section_titles = []
    width = A4[0]-96

    def p(text, style="body"):
        story.append(Paragraph(text, styles[style]))

    def h(text):
        p(text, "h2")

    def section(title):
        if story:
            story.append(PageBreak())
        section_titles.append(title)
        p(title, "h1")

    def table(headers, rows, widths, small=False):
        data = [[Paragraph(str(x), styles["head"]) for x in headers]]
        data += [[Paragraph(str(x), styles["cell"]) for x in row] for row in rows]
        t = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
        commands = [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#183E55")),
                    ("GRID", (0, 0), (-1, -1), .4, colors.HexColor("#D2DAE0")),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 7), ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                    ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]
        for i in range(2, len(data), 2):
            commands.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#F2F5F7")))
        t.setStyle(TableStyle(commands))
        story.extend([t, Spacer(1, 9)])

    def note(text):
        t = Table([[Paragraph(text, styles["body"])]], colWidths=[width])
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#EDF3F6")),
                               ("BOX", (0, 0), (-1, -1), .5, colors.HexColor("#CEDCE5")),
                               ("LEFTPADDING", (0, 0), (-1, -1), 12), ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                               ("TOPPADDING", (0, 0), (-1, -1), 10), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
        story.extend([t, Spacer(1, 10)])

    # 1
    section_titles.append("Research overview")
    p("One shot column combining<br/>for Transformers", "title")
    p("Research progress and evidence report | 22 November 2026", "small")
    p("This report summarizes the completed project evidence for discussion with the professor and for deciding the next paper direction. It covers ordinary column combining, its directional coding extension, algorithm searches, model scaling, and measured hardware limits. It is a research progress report, not a submission ready manuscript.")
    note("<b>Main conclusion</b><br/>We have reproducible evidence that calibrated packing can preserve more quality than compensated channel removal at equal static matrix work. Some larger models incur less compression damage. We have not yet demonstrated a sufficiently strong new algorithm or a net system acceleration.")
    table(["Question", "Current evidence", "Assessment"], [
        ["Can CC work without recovery training?", "OPT 1.3B retains quality at moderate FFN output compression with two fixed seeds.", "Supported in the tested scope"],
        ["Can larger models be more tolerant?", "Six model FFN study and a separate two size directional coding study.", "Encouraging descriptive trends"],
        ["Does the latest new pairing algorithm help enough?", "18 of 18 endpoints complete; both architecture pilot gates fail.", "Insufficient incremental benefit"],
        ["Do hardware savings exceed added costs?", "Component measurements expose routing costs; the earlier 144 cost ratios all exceed one.", "No demonstrated net benefit"],
        ["Are Transformers easier than CNNs?", "No matched architecture comparison with identical compensation and budgets.", "Unanswered"],
        ["Is a novel algorithm paper ready?", "Strong method specific comparisons, independent confirmation and integrated costs remain.", "Not yet"],
    ], [139, 258, width-397])
    p("The latest A100 campaign finished on 22 November at 20:52:45 UTC. Both final backup statuses report success, and all four GCP research VMs were observed stopped during the subsequent status check. This report launches no GPU work. [E1, E14]")
    p("Recommended decision: retain the positive quality findings, archive unsuccessful algorithm variants, and require a concrete new mechanism and a frozen meaningful effect threshold before another scale up. More GPU time alone will not resolve the novelty or cost gaps.")

    # 2
    section("What the project is trying to achieve")
    p("A Transformer repeatedly multiplies activation vectors by large weight matrices. Conventional channel removal deletes the same input dimension for every output row. Column combining packs several logical input columns into fewer physical columns while allowing different rows to retain different inputs. That flexibility can preserve useful weights, but each packed cell needs input selection and delivery.")
    table(["Construction", "What is retained", "Main extra cost"], [
        ["Coupled channel removal", "A common channel subset; both its producer and consumer can shrink.", "Little selection overhead; stronger structural restrictions."],
        ["Ordinary column combining", "Row dependent survivors within shared input groups.", "Selection bits, multiplexers and potentially more input words."],
        ["Directional coding extension", "One coefficient times x_i, x_j, x_i + x_j or x_i - x_j.", "Pre additions plus input selection and shared pairing metadata."],
    ], [123, 235, width-358])
    h("How one shot compensation works")
    p("For a linear map W and calibration inputs X, the compressor chooses a constrained approximation V and solves a regularized output reconstruction problem. With H = XX<super>T</super>/T and lambda = 0.01 times the mean diagonal of H, the objective is:")
    note("J(V) = ||(V - W)X||<super>2</super><sub>F</sub> / T + lambda ||V - W||<super>2</super><sub>F</sub><br/><br/>For a fixed support or code assignment, the remaining coefficients are fitted by constrained least squares. This is an analytical fit with calibration data, not gradient recovery training.")
    p("The current cloud studies use 128 calibration sequences of 2,048 tokens. One shot therefore means zero gradient updates in compression; it does not mean zero data or a single scalar weight choice. Zero shot downstream evaluation separately means that the task prompt has no demonstrations. Historical recovery experiments do use gradients and are identified separately in this report.")
    h("Answers to the professor's original questions")
    p("<b>Why might CC retain quality?</b> Row dependent supports preserve useful weights that a common channel mask discards, and LS restores local outputs. These are mechanisms built into the construction; the experiments do not prove that they fully explain all held out quality changes.")
    p("<b>Why can it work without retraining?</b> A pretrained model supplies the weights, while calibration activations supply a local reconstruction target. Moderate perturbations can be compensated analytically. Aggressive all linear compression still incurs large quality losses.")
    p("<b>Why would Transformers be easier than CNNs?</b> This remains an open empirical question. The original CNN CC work used retraining; that choice is not evidence that CNNs require it. A matched CNN and Transformer experiment is still missing. [E9, E12, E13]")

    # 3
    section("The strongest replicated positive result")
    p("At OPT 1.3B, ordinary CC retains 75% of each FFN output projection. A coupled channel baseline retains 87.5% of FFN channels and receives credit for shrinking both the producer and consumer. Their static FFN matrix work is equal. All methods receive the same per seed calibration moments and one anchored LS fit, with no gradient updates. This is a static work match, not a measured area or latency match. [E3]")
    rows = []
    for r in replica["rows"]:
        if r["dataset"] == "c4_confirmation":
            lo, hi = r["descriptive_paired_95_interval_percent"]
            rows.append([str(r["seed"]), f'{r["cc_dense_relative_percent"]:+.3f}%',
                         f'{r["matched_channel_dense_relative_percent"]:+.3f}%',
                         f'{r["cc_vs_matched_channel_percent"]:+.3f}%<br/>[{lo:+.3f}, {hi:+.3f}]'])
    table(["Calibration seed", "CC PPL change<br/>vs dense", "Channel PPL change<br/>vs dense", "CC vs channel<br/>95% paired interval"], rows, [82, 121, 137, width-340])
    p("Table 1. Fresh C4 confirmation. Both fixed seeds pass the declared +5% dense PPL limit and the minimum 1% advantage over the equal work channel control on both declared datasets. Primary C4 uses 64 new length filtered official validation documents; the WikiText test check is secondary and had been used earlier. Intervals resample documents, not calibration seeds.", "small")
    h("Model size is promising but not a universal law")
    story.append(Image(str(cache / "ffn_scale.png"), width=width, height=width/3.0))
    p("Figure 1. FFN output compression only. Both declared grouping controls are shown with descriptive 95% evaluation window intervals. Each value is relative to that model's own dense baseline. OPT uses FP16 and Qwen uses BF16. Adjacent size differences often include zero; the OPT RIA style WikiText curve is not monotone. [E4]", "small")
    p("The six completed sizes are OPT 125M, 1.3B and 2.7B, plus Qwen2.5 0.5B, 1.5B and 3B. In Qwen, both controls' WikiText and C4 point penalties decline with size. These observations motivate a trend hypothesis without establishing a causal effect of parameter count.")
    h("Downstream quality has been checked")
    p("On all 1,838 PIQA validation items, the fixed seed 23 OPT 1.3B endpoint and dense model both score 71.654%; the equal work and wider channel controls score 71.708% and 72.144%. All paired intervals cross zero. This supports reporting similar observed accuracy, not superiority or formal equivalence. [E7]")

    # 4
    section("A richer representation preserves more signal")
    p("The directional extension permits a packed coefficient to multiply a sum or difference, rather than selecting only one original input. For a pair, the effective weights are c(1,0), c(0,1), c(1,1) or c(1,-1). With signed c, this is a scaled two element ternary representation. Its algebra alone is not a new quantizer. [E5]")
    rows = []
    for model in ("facebook/opt-125m", "facebook/opt-1.3b"):
        for dataset, label in (("wikitext_validation", "WikiText"), ("c4_development", "C4 dev")):
            vals = {x["method"]: x["ppl"] for x in coding["rows"] if x["model"] == model and x["dataset"] == dataset}
            rows.append([model.split("/")[-1]+"<br/>"+label] + [f'{vals[m]:.3f}' for m in ("dense", "int8_rtn", "sparsegpt_2of4", "coded4", "coded_budget2")])
    table(["Model and corpus", "Dense", "INT8", "SparseGPT<br/>2 of 4", "Full<br/>directions", "Budgeted<br/>directions"], rows, [119, 64, 64, 86, 83, width-416])
    p("Table 2. Separate seed 11 development protocol, 128 x 2,048 calibration tokens and 32 evaluation windows per corpus. Every attention and FFN linear map is compressed; embeddings and the vocabulary head remain dense. This C4 sample comes from a historical training shard, so it must not be merged with the fresh C4 results elsewhere in this report. Lower PPL is better.", "small")
    h("The useful size trend")
    p("Full directions incur a WikiText / C4 PPL penalty of <b>+17.24% / +12.87%</b> at 125M, falling to <b>+5.43% / +7.70%</b> at 1.3B. The larger checkpoint meets the study's +10% point targets. The budgeted format, which enables rich directions for only two of four pairs, fails those quality targets at both sizes.")
    h("What the comparison establishes")
    p("The richer representation performs substantially better than the corrected SparseGPT 2:4 control at the same count of retained coefficients. It does not establish a new optimization algorithm. The 1.3B comparison still needs optimized or reordered same scope sparse controls, strong quantization methods, and fresh seed confirmation.")
    p("The original SparseGPT normalization mismatch was corrected in a separate frozen continuation. The table uses the corrected control only. Its pinned author style hooks and sequential propagation were used under this project's data protocol; these numbers are not a reproduction of the paper's published PPL.")
    h("Storage and execution remain constraints")
    p("A 16 bit coefficient plus a two bit direction code per pair costs <b>9 bits per original weight before shared metadata</b>. INT8 needs 8 bits plus row scales and remains a stronger storage and quality reference. Halving coefficient multiplications inside selected linears does not halve total model size, nonzero effective weights, activation bandwidth or end to end runtime.")
    note("The promising observation is a representation and model size effect. The remaining paper question is whether a distinctive one shot algorithm and an executable cost advantage can be added to it.")

    # 5
    section("The latest algorithm campaign is complete")
    p("The new candidate reselects each shared input pairing after propagating earlier approximation errors. It tests forward and reverse orders of eight input regions. Each region uses four row shared pairs; the search evaluates the static incumbent plus two shortlisted matchings from 105 possibilities. Directions vary by row and all coefficients receive one final constrained LS fit. [E1, E2]")
    p("The decisive controls retain their pairings but receive the same direction selection, error propagation and final refit. Thus the candidate cannot claim an algorithm gain merely because it receives compensation or a richer representation.")
    methods = [
        ("dense", "Dense"), ("int8_rtn", "INT8 reference"), ("axis_cc", "Optimized axis CC"),
        ("partition_2of4", "Optimized partition 2:4"), ("static_codes", "Static directions"),
        ("fixed_forward", "Fixed pairing forward"), ("fixed_reverse", "Fixed pairing reverse"),
        ("learned_forward", "New pairing forward"), ("learned_reverse", "New pairing reverse")]
    rows = []
    for key, name in methods:
        row = [name]
        for r in records:
            row += [f'{r["methods"][key]["evaluation"][d]["ppl"]:.4f}' for d in ("wikitext_validation", "c4_development", "ptb_validation")]
        rows.append(row)
    table(["Method", "OPT<br/>WikiText", "OPT<br/>C4", "OPT<br/>PTB", "Qwen<br/>WikiText", "Qwen<br/>C4", "Qwen<br/>PTB"], rows, [153]+[(width-153)/6]*6)
    p("Table 3. All 18 endpoints and 54 dataset evaluations, including unsuccessful variants. OPT is 125M in FP16; Qwen2.5 is 0.5B in BF16. Raw PPL must not be ranked across tokenizers or mixed with earlier protocols. [E1, E15]", "small")
    h("Shared experimental conditions")
    p("Calibration seed 59 uses 128 x 2,048 tokens and method specific propagation through earlier compressed blocks. All 72 OPT block linears or 168 Qwen block linears are processed; embeddings, norms, biases and the vocabulary head stay dense. The sparse and directional formats store half the original coefficient count. INT8 is a separate storage reference that retains the full coefficient count.")
    p("Primary evaluation uses 32 historical WikiText validation windows and 32 fresh official C4 validation documents. Secondary evaluation uses 16 processed PTB validation windows. Another 32 C4 documents remain unevaluated. This is development screening, not independent confirmation. No gradients, epochs, LoRA or recovery training were used.")
    p("The rounded pre addition reference executes with dense tensors. Its evaluation is a numerical correctness and quality test, not a sparse GPU kernel benchmark. Four focused sequential algorithm tests passed before launch.", "small")

    # 6
    section("Why the latest algorithm was not promoted")
    story.append(Image(str(cache / "algorithm_effect.png"), width=width, height=width*3.35/9))
    p("Figure 2. Positive values favor the new pairing over the strongest same format control on each corpus. Bars are descriptive 95% paired window intervals from the stored 10,000 draw bootstrap. The dotted line is the +0.03 nats primary effect threshold; PTB instead has a non regression guardrail. Intervals do not cover calibration seed variability or adaptive selection. [E1, E2]", "small")
    rows = []
    for rec in records:
        for order in ("forward", "reverse"):
            name = "learned_"+order
            gains = [next(x["nll_gain"] for x in rec["decision"]["rows"] if x["candidate"] == name and x["dataset"] == d) for d in ("wikitext_validation", "c4_development")]
            changed = sum(x.get("detail", {}).get("changed_shared_pairings", 0) for x in rec["methods"][name]["layers"])
            rows.append([rec["model"]["model_id"].split("/")[-1]+"<br/>"+order, f'{gains[0]:+.5f}', f'{gains[1]:+.5f}', f'{changed:,}', "Failed"])
    table(["Model and order", "WikiText gain<br/>nats per token", "C4 gain<br/>nats per token", "Changed<br/>pairings", "Promotion"], rows, [151, 100, 99, 77, width-427])
    p("Table 4. Incremental algorithm effects and search activity. Pairing changes are recorded relative to the static construction; their count is not a quality metric.", "small")
    h("The frozen decision rule")
    p("On both primary corpora, a candidate must gain at least 0.03 nats over the best static or fixed pairing control, recover at least 10% of its excess NLL over dense, and remain within +20% of dense PPL. PTB may regress by at most 0.01 nats. Both orders fail on both model families; no larger model was launched from this pilot.")
    p("For Qwen, forward pairing improves WikiText by only <b>0.63%</b> and PTB by <b>0.54%</b>, while C4 is <b>0.05% worse</b>. Its WikiText PPL is still 30.26% above dense. Reverse pairing is worse than the strongest control on all three corpora. OPT forward pairing gains about 0.45% on WikiText and 0.46% on C4; its WikiText paired interval includes zero.")
    p("Unlike the earlier local search, this algorithm changes thousands of pairings. The failure is therefore not simply an inactive search variable. Those changes still produce too little consistent held out quality benefit. Qwen forward construction and evaluation also take 493.8 seconds versus 375.8 seconds for fixed forward, about 31% more offline time in this run; neither figure is inference latency.")

    # 7
    section("Algorithm searches and their outcomes")
    p("The project has tested more than the latest pairing algorithm. The following record keeps positive local effects, failed quality thresholds and recovery results distinct. A missed development gate limits the tested implementation; it is not a proof that all one shot CC methods fail.")
    table(["Direction", "Observed result", "Research implication"], [
        ["Strict selector sharing and row clustering [E9]", "Tested contiguous sharing at k >= 4 fails the +10% quality gate on both small models. k = 8/16 clustering helps little.", "Selector circuit area is not proportional to 1/k. Do not use the original ideal saving as measured evidence."],
        ["Global hardware cost allocator [E9]", "All three mixed solutions choose direct hardware and the same pure graph choices in the tested family.", "No demonstrated packing benefit from this allocator."],
        ["Equal budget recovery [E9]", "Hybrid has 3.75% lower fresh C4 PPL than the stronger graph control, but is 10.019% above dense and fails the +10% limit.", "A real scoped quality lead; uses gradient training and does not meet the current one shot target."],
        ["LS aware survivor selection [E10]", "Fresh C4 improves 0.43% at 87.5% tiles and 1.29% at 75%; cached stage offline time rises roughly 18-23 times.", "Compensation aware choices help, but useful novelty and efficiency remain unresolved."],
        ["Conditional direction recoding [E5]", "Local NMSE gains are 0.022% / 0.038% at 125M / 350M; the 5% gate fails.", "Keep as a control; do not credit representation gains to this component."],
        ["Shared sum or difference polarity [E5]", "Local NMSE is 9.28% / 3.79% worse at 125M / 350M.", "The cheaper format is not promoted."],
        ["Full residual direction updates [E11]", "Local NMSE improves 4.20% / 3.68% against strongest controls. Joint routing accepts zero pairing changes.", "Better local control, but below the 10% per model gate and not a whole model quality result."],
        ["Joint shared shift and pairing [E11]", "Local NMSE improves 1.69% at 125M but worsens 2.23% at 350M against strong controls.", "Extra scaling hardware has no consistent measured quality payoff."],
    ], [119, 207, width-326])
    p("The residual and shift wave comprises 36 new layer endpoints, three FC2 probes per model, reused development documents, nine focused tests and a payload/source audit. These local reconstruction results cannot be substituted for PPL or downstream accuracy. [E11]", "small")
    p("Earlier low cost recovery, mask, budget and graph refinements are retained in the repository. The original toy model evidence and early apparent wins are historical motivation; the stronger controls and completed studies summarized here determine current claims.")

    # 8
    section("Hardware costs still determine whether CC pays")
    p("Quality at equal coefficient count is only the first part of the project. A useful systolic implementation must also pay for input delivery, selection, pre additions, metadata, tile padding and the unchanged vocabulary projection. Fewer multiplications alone is not a measured speedup.")
    rows = []
    for r in hardware["records"]:
        base = next(x for x in hardware["records"] if x["rows"] == r["rows"] and x["name"] == "ordinary_2of4")
        area = r["physical"]["cell_area_um2"]
        premium = 100*(area/base["physical"]["cell_area_um2"]-1)
        rows.append([str(r["rows"]), r["name"].replace("_", " "), f'{area:,.1f}', f'{premium:+.1f}%', f'{float(r["physical"]["worst_slack_ns"]):.3f}'])
    table(["Receiver<br/>rows", "Frontend", "Cell area<br/>square microns", "Area increase", "Setup slack<br/>at 5 ns"], rows, [70, 141, 109, 90, width-410])
    p("Table 5. Separate FP16 frontend study using Yosys, OpenROAD and the Nangate45 typical library. All six circuits complete 768 cycle RTL and mapped checks; global route estimates have positive setup slack at 5 ns. MACs, input permutation, SRAM, CTS, complete array timing and BF16 arithmetic are excluded. No full hold or final netlist functional certificate is claimed. [E5, E6]", "small")
    h("The cheap variant does not yet solve the tradeoff")
    p("At 128 rows, the full direction frontend adds 30.1% cell area over the ordinary frontend. The budgeted format reduces this to 8.4%, but its model quality fails. These are frontend area premiums, not whole chip premiums. Their amortization depends on the frontend's share of the integrated design.")
    h("The earlier systems result remains negative")
    p("The frozen small model study completed 20 model endpoints, 60 PPL evaluations, 60 full task evaluations and 144 declared area times modeled cycle comparisons. Every actual cost ratio exceeds one. The quality qualified secondary 125M comparison still costs 0.91-1.16% more at the selected short prefill workload. This is a cross scale cost sensitivity with measured cell area, not a whole chip latency or energy measurement. [E8]")
    p("The later FFN study finds only 2.920%, 3.493% and 6.042% conservative tile savings at the +5% quality frontier for OPT 125M, 1.3B and 2.7B. A full packed tile may request 168 original input words instead of 128. At a +10% quality allowance, the wider quality margin no longer gives the same advantage over the eligible channel control. [E13]")
    note("The next systems claim needs a common integrated direct and CC implementation with identical arithmetic, interfaces and workload. Component area, logical tile counts and reference GPU timings must not be multiplied into a claimed measured speedup.")

    # 9
    section("Novelty boundaries and publication readiness")
    p("A positive benchmark and a novel algorithm are different requirements. The current candidate has a precise experimental distinction: shared pairings are chosen from a compensated conditional target under a fixed small dictionary. Its measured benefit is too small and inconsistent to support the desired main contribution. Historical uniqueness has also not been established. [E12]")
    priors = [
        ["<link href='https://arxiv.org/abs/1811.04770' color='#135B83'>CNN column combining<br/>Kung and colleagues</link>", "Row dependent packing and systolic execution with retraining.", "Attribute the CC primitive; do not infer that CNN one shot compression is impossible."],
        ["Pool and Yu<br/>RIA<br/><link href='https://papers.neurips.cc/paper_files/paper/2025/file/1d3fe3adb016edebc4fa615c25d22cb0-Paper-Conference.pdf' color='#135B83'>PermLLM</link>", "Channel reordering, activation aware grouping and learned permutations.", "Permutation or grouping alone is not the proposed novelty. A RIA style component is not a full reproduction."],
        ["<link href='https://arxiv.org/html/2402.15319v2' color='#135B83'>GPTVQ</link>", "Curvature aware vector coding, sequential error compensation and continuous refits.", "LS, Hessian weighting and error propagation are established components."],
        ["<link href='https://proceedings.mlr.press/v235/egiazarian24a.html' color='#135B83'>AQLM</link> and <link href='https://aclanthology.org/2024.emnlp-main.467/' color='#135B83'>VPTQ</link>", "Input adaptive additive or second order vector quantization.", "Compare feasible representations, preprocessing, precision and deployment costs explicitly."],
        ["<link href='https://arxiv.org/html/2611.20384v1' color='#135B83'>JointQ preprint</link>", "Joint discrete and continuous optimization under coupled curvature information.", "The audit inspected abstract and section structure; detailed equivalence and comparison remain open."],
        ["<link href='https://arxiv.org/html/2206.09557v4' color='#135B83'>LUT GEMM</link>", "Reuse of signed activation combinations before scales are applied.", "Precomputed sums and differences alone do not establish a new execution idea."],
        ["VENOM<br/>Tile Wise Sparsity<br/>HSP", "Vector or tile structure and mixed pruning are relevant existing directions.", "Selector sharing and mixed allocation require direct technical boundaries, not a first of its kind claim."],
    ]
    table(["Prior work", "Known overlap", "Consequence for our claim"], priors, [116, 182, width-298])
    p("Scope of this literature summary: it consolidates the repository's existing primary source audits rather than claiming a new systematic literature review or full reproduction. The latest audit read GPTVQ algorithms and appendix, PermLLM sections 3-4 and VPTQ sections 3.2/4; AQLM was checked at abstract level. Older boundaries and references remain linked in the source reports. [E5, E9, E11, E12]", "small")
    h("The honest paper position")
    p("The existing evidence can support a scoped empirical feasibility and cost boundary study. A method centered paper still needs a distinctive mechanism with a meaningful same format improvement, independent replication, recommended setting baselines, task evaluation and matched execution costs. No venue acceptance or publication readiness is implied by the amount of completed experimentation.")

    # 10
    section("Decisions and next research gates")
    p("The immediate decision is to stop promoting the current sequential pairing variants. Their failures are informative and preserved. The ordinary CC quality result and the richer representation's descriptive size trend remain valid within their own protocols; neither retroactively makes a failed algorithm successful.")
    h("First identify an error source that a new method can change")
    p("Use saved calibration and endpoint records to locate where residual error persists after LS, whether it is concentrated in a small set of inputs or blocks, and whether a deployable additional degree of freedom addresses that error. Distinguish objective improvement on calibration data from held out quality. Freeze a mathematical hypothesis and an adapted strong control before implementing a new candidate.")
    h("Screen at fixed representation and cost")
    p("A new search rule should beat controls with identical code choices, propagation and refitting. A new representation should separately pay for its metadata, pre additions and input service. Preserve a meaningful effect threshold, guardrails and all unsuccessful endpoints; do not lower the threshold after inspecting the result. No automatic larger model sweep is justified by the current pilot.")
    h("Confirm a successful candidate before making a paper claim")
    p("Freeze the recipe, then evaluate fresh calibration seeds and untouched confirmation data. Keep common token and precision protocols within each model family. Include complete downstream tasks, recommended setting SparseGPT, RIA and SliceGPT where applicable, and a strong quantization comparison. A proposed stronger replication target is at least three fixed calibration seeds and two architectures; this is a future plan, not completed evidence.")
    h("Require an integrated cost comparison")
    p("Compare direct, sparse and packed execution with the same arithmetic, SRAM service, input bandwidth, tile dimensions and output head policy. Report quality versus area, cycles and their declared joint metric. The full directional format's higher frontend area and the weaker quality of the budgeted format are the central engineering conflict to resolve.")
    h("Use GPU resources only at the relevant gate")
    p("The last campaign used separate A100 80 GB and 40 GB workers. Its recorded pilot research runtimes were about 10.9 minutes for OPT and 42.6 minutes for Qwen, excluding broader VM provisioning and backup time. Both backups succeeded; all GCP research VMs were verified stopped. No invoice based cost or credit coverage is asserted. [E14]")
    p("Existing saved data can support the next diagnostic step locally. Restart one bounded worker for a worthwhile small model screen, and use a second worker or larger checkpoint only after the prespecified gate passes. The CLI currently requires reauthentication; final Qwen results were recovered through the authenticated browser and matched to the cloud object's MD5. There is no need to rent more GPUs for this report.")
    note("Useful questions for the professor: Which input broadcast and alpha way selection assumptions match the original CC design? Which frontend costs can realistically be amortized? Does the group have unpublished Transformer CC work? What matched CNN baseline would make the architecture question testable?")

    # 11
    section("Evidence ledger and reproducibility limits")
    p("This report rebuilds the latest PPL values from every stored evaluation window and independently replays its point promotion conditions. All 18 endpoints are complete and both family decisions fail. Bootstrap intervals are taken from the recorded experiment analysis; they were not recomputed for this PDF. A successful replay does not replace a clean environment rerun.", "small")
    p("The final Qwen raw JSON matches its authenticated GCS object's MD5. The OPT campaign has a completed 576 object inventory check. The Qwen endpoint object inventory remains pending; this report does not claim all large tensor payloads were independently downloaded and hash verified. Earlier campaigns retain their separate audit scope. GPU stop and backup statements are timestamped observations, not promises of continuous monitoring.", "small")
    for label, (title, relative) in SOURCES.items():
        p(f'<b>[{label}] {escape(title)}</b><br/>{escape(relative)}', "ref")
    p("Paths are relative to the project repository. Numeric tables use the associated preserved JSON records. The build manifest records input SHA256 values, the report builder identity and the final PDF hash. Original proposals, records and manuscripts are not overwritten. Sources from different calibration, precision or corpus protocols are never pooled into a single result.", "small")

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Report", 8)
        canvas.setFillColor(colors.HexColor("#63717B"))
        canvas.drawString(48, A4[1]-27, "PROPOSAL C  /  RESEARCH PROGRESS")
        canvas.setStrokeColor(colors.HexColor("#D8DFE4"))
        canvas.line(48, 37, A4[0]-48, 37)
        canvas.drawString(48, 24, "22 November 2026  |  Evidence synthesis")
        canvas.drawRightString(A4[0]-48, 24, str(doc.page))
        canvas.restoreState()

    doc = SimpleDocTemplate(str(output), pagesize=A4, rightMargin=48, leftMargin=48,
                            topMargin=48, bottomMargin=50,
                            title="One shot column combining for Transformers Research progress report",
                            author="Proposal C research project", subject="Completed results, limitations and research decisions")
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    reader = PdfReader(output)
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert len(reader.pages) == len(section_titles), (len(reader.pages), len(section_titles))
    assert "15.8833" in text and "23.7076" in text and "31.7425" in text
    normalized_text = " ".join(text.split())
    assert "10.019%" in normalized_text and "No venue acceptance" in normalized_text
    assert "jk=" not in text and "passcode" not in text.lower()
    manifest = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "report": str(output.relative_to(ROOT)), "pages": len(reader.pages),
        "sections": section_titles,
        "report_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
        "builder_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "input_sha256": USED, "latest_numerical_replay": replay,
        "large_payload_audit": "Qwen endpoint object inventory pending; no new tensor download audit",
        "new_experiments_launched": False, "visual_review": "pending",
        "render_cache": str(cache),
    }
    manifest_path = Path(__file__).parent / "build_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2)+"\n", encoding="utf-8")
    (cache / "extracted.txt").write_text(text, encoding="utf-8")
    print(json.dumps({"pdf": str(output), "pages": len(reader.pages), "sha256": manifest["report_sha256"], "bytes": output.stat().st_size}))


if __name__ == "__main__":
    main()
