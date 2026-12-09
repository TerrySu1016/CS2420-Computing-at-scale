"""Regenerate the final report figures and tables from frozen measurements.

Run from any directory. No GPU or model download is required.
"""
import csv
import hashlib
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RESULTS = ROOT / "validation/results/lc_20261201"
FIG = HERE / "figures"
FIG.mkdir(exist_ok=True)
summary = json.loads((RESULTS / "summary.json").read_text())
supp = json.loads((RESULTS / "supplement.json").read_text())
models = ("125m", "350m", "1.3b")
labels = ("125M", "350M", "1.3B")
colors = {"cc": "#C26B33", "lc": "#2278A4", "fixed": "#15816D"}
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8,
                     "axes.labelsize": 8, "axes.titlesize": 8,
                     "xtick.labelsize": 7.5, "ytick.labelsize": 7.5,
                     "pdf.fonttype": 42, "ps.fonttype": 42,
                     "axes.spines.top": False, "axes.spines.right": False})


def records(model, method):
    if method == "dense":
        rows = [r for r in summary["records"] if r["model"] == model
                and r["method"] == "dense" and r["seed"] == 0]
        assert len(rows) == 1
        return rows
    points = 1 if method == "fixed" else 41
    rows = [r for r in summary["records"] if r["model"] == model
            and r["rho"] == .75 and r["method"] == ("lc" if method == "fixed" else method)
            and r["points"] == points and not r["refined"]]
    assert sorted(r["seed"] for r in rows) == [0, 1, 2], (model, method)
    return sorted(rows, key=lambda r: r["seed"])


# Independently recompute the headline PPL values from archived window losses.
audit_rows = []
raw_cache = {}
for model in models:
    for method in ("dense", "cc", "lc", "fixed"):
        for r in records(model, method):
            p = ROOT / r["source"].replace("\\", "/")
            if p not in raw_cache:
                text = p.read_text()
                raw_cache[p] = ([json.loads(line) for line in text.splitlines() if line.strip()]
                                if p.suffix == ".jsonl" else json.loads(text))
            d = raw_cache[p]
            if isinstance(d, list):
                matches = [item for item in d if item.get("status") == "completed"
                           and item["config"].get("seed", 0) == r["seed"]
                           and item["config"].get("recipe") in
                           (("dense",) if method == "dense" else ("tile_sensitive_cc", "cc_sensitive"))
                           and (method == "dense" or item["config"].get("rho") == r["rho"])
                           and "validation" in item and "c4_heldout" in item]
                assert matches, (p, r)
                d = matches[-1]
            for raw, field in (("validation", "wt_ppl"), ("c4_heldout", "c4_ppl")):
                ppl = math.exp(float(np.mean(d[raw]["window_nll"])))
                assert math.isclose(ppl, r[field], rel_tol=1e-10), (p, raw)
            audit_rows.append({"source": p.relative_to(ROOT).as_posix(),
                               "sha256": hashlib.sha256(p.read_bytes()).hexdigest()})


def save(fig, stem):
    fig.savefig(FIG / f"{stem}.pdf", bbox_inches="tight", pad_inches=.025)
    fig.savefig(FIG / f"{stem}.png", dpi=240, bbox_inches="tight", pad_inches=.025)
    plt.close(fig)


# A compact, explicitly hardware-mapped teaser. The toy pair is exact arithmetic.
fig = plt.figure(figsize=(3.48, 2.00))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 100); ax.set_ylim(0, 61); ax.axis("off")


def box(x, y, w, h, color, title, body):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.7,rounding_size=1.5",
                               facecolor=color, edgecolor="none"))
    ax.text(x+w/2, y+h-3, title, ha="center", va="top", fontsize=7.8, weight="bold", color="#16334A")
    ax.text(x+w/2, y+h/2-3, body, ha="center", va="center", fontsize=7.2, linespacing=1.4)


ax.text(0, 59, "LC: more directions, one coefficient", fontsize=8.5, weight="bold")
box(1, 29, 25, 26, "#EFF2F6", "Input pair", "$x_a,\\;x_b$\nTwo contributions")
box(34, 29, 31, 26, "#E8F2F8", "Shared pre-add", "$x_a,\\;x_b$\n$x_a+x_b,\\;x_a-x_b$")
box(73, 29, 25, 26, "#E5F3EE", "Packed cell", "2-bit choice\n1 coefficient")
for start, end in ((27, 33), (66, 72)):
    ax.add_patch(FancyArrowPatch((start, 42), (end, 42), arrowstyle="-|>", mutation_scale=10,
                                linewidth=1.1, color="#426379"))
ax.text(50, 24, "Example: $2x_a+2x_b=2(x_a+x_b)$", ha="center", fontsize=8)
box(1, 1, 47, 19, "#E5F3EE", "9/9 runs pass", "3 OPT sizes × 3 seeds\nBoth +10% PPL gates")
box(52, 1, 46, 19, "#E8F2F8", "1.31× array speedup", "9.37% lower area–time\nFixed $c=1$")
save(fig, "teaser")

# Quality plot: two separate corpora, with all methods measured at the same budget.
fig, axes = plt.subplots(1, 2, figsize=(3.48, 1.98), sharey=True)
for ax, metric, title in zip(axes, ("wt_delta_pct", "c4_delta_pct"), ("WikiText-2", "C4 holdout")):
    for j, method in enumerate(("cc", "lc", "fixed")):
        means = [np.mean([r[metric] for r in records(m, method)]) for m in models]
        stds = [np.std([r[metric] for r in records(m, method)], ddof=1) for m in models]
        ax.bar(np.arange(3)+(j-1)*.23, means, width=.22, yerr=stds,
               color=colors[method], capsize=1.5, error_kw={"lw": .7}, zorder=3,
               label={"cc":"CC + LS", "lc":"LC", "fixed":"LC, c = 1"}[method])
    ax.axhline(10, ls=(0, (3, 2)), lw=.85, color="#6D7278", zorder=2)
    ax.axhline(0, lw=.5, color="#AAAAAA")
    ax.set_xticks(range(3), labels); ax.tick_params(axis="x", length=0)
    ax.set_title(title, pad=4, fontweight="bold"); ax.set_ylim(-3, 39)
    ax.set_yticks((0, 10, 20, 30)); ax.grid(axis="y", alpha=.15, zorder=0)
axes[0].set_ylabel("PPL change from dense (%)")
axes[0].text(.02, .29, "+10% gate", transform=axes[0].transAxes, fontsize=6.7, color="#62676C")
fig.legend(*axes[0].get_legend_handles_labels(), ncol=3, loc="upper center",
           bbox_to_anchor=(.53, 1.07), frameon=False, fontsize=7, columnspacing=.7, handlelength=1.0)
fig.subplots_adjust(top=.82, bottom=.17, left=.15, right=.99, wspace=.14)
save(fig, "quality")

# Matched-bandwidth hardware plot, costs include the LC frontend cell area.
with (RESULTS / "bandwidth_area_time.csv").open(newline="") as f:
    hw = [{k: float(v) for k, v in row.items()} for row in csv.DictReader(f)]
fig, axes = plt.subplots(1, 2, figsize=(3.48, 1.80))
for method, prefix in (("lc", "lc"), ("fixed", "lc_fixed")):
    rows = [next(r for r in hw if r["tokens"] == 128 and r["activation_words_per_cycle"] == bw)
            for bw in (6, 12, 24)]
    for ax, suffix in zip(axes, ("speedup", "area_time_ratio")):
        ax.plot(range(3), [r[f"{prefix}_array_run_cycles_{suffix}"] for r in rows],
                "o-", color=colors[method], lw=1.3, markersize=3.2,
                label="LC" if method == "lc" else "LC, c = 1")
for ax in axes:
    ax.axhline(1, ls=(0, (3, 2)), lw=.8, color="#747A80")
    ax.set_xticks(range(3), (6, 12, 24)); ax.set_xlabel("Input words / clock")
    ax.grid(axis="y", alpha=.15)
axes[0].set_title("Cycle speedup ↑", fontweight="bold"); axes[0].set_ylim(.98, 1.39)
axes[1].set_title("Area × time / dense ↓", fontweight="bold"); axes[1].set_ylim(.85, 1.34)
axes[0].text(1.85, 1.33, "1.31×", ha="right", color=colors["fixed"], fontsize=8)
axes[1].text(1.85, .86, "0.906×", ha="right", color=colors["fixed"], fontsize=8)
axes[0].legend(frameon=False, fontsize=6.8, loc="upper left", handlelength=1.2)
fig.subplots_adjust(top=.87, bottom=.25, left=.11, right=.985, wspace=.40)
save(fig, "hardware")

# Full absolute PPL table lives in the supplement; it is generated, not transcribed.
lines = [r"\begin{tabular}{llrrr}", r"\toprule Model & Method & WT PPL & C4 PPL & Pass \\", r"\midrule"]
for model, label in zip(models, labels):
    for method, name in (("dense", "Dense"), ("cc", "CC + LS"), ("lc", "LC"), ("fixed", r"LC, $c=1$")):
        rs = records(model, method)
        cells = []
        for metric in ("wt_ppl", "c4_ppl"):
            vals = [r[metric] for r in rs]
            cells.append(f"${np.mean(vals):.3f}" + (f"\\pm{np.std(vals, ddof=1):.3f}$" if len(vals)>1 else "$"))
        gate = "--" if method == "dense" else f"{sum(r['both_gates_pass'] for r in rs)}/3"
        lines.append(f"{label} & {name} & {cells[0]} & {cells[1]} & {gate} " + r"\\")
    lines.append(r"\addlinespace[2pt]")
lines.extend([r"\bottomrule", r"\end{tabular}"])
(HERE / "table_quality.tex").write_text("\n".join(lines)+"\n", encoding="utf-8")
checked = next(r for r in hw if r["tokens"] == 128 and r["activation_words_per_cycle"] == 24)
assert round(checked["lc_fixed_array_run_cycles_speedup"], 2) == 1.31
assert round(100*(1-checked["lc_fixed_array_run_cycles_area_time_ratio"]), 2) == 9.37
assert sum(r["both_gates_pass"] for m in models for r in records(m, "lc")) == 9
assert sum(r["both_gates_pass"] for m in models for r in records(m, "fixed")) == 9
assert sum(r["both_gates_pass"] for m in models for r in records(m, "cc")) == 0
audit = {"status": "passed", "quality_endpoints_replayed": len(audit_rows),
         "corpus_ppl_values_replayed": 2*len(audit_rows), "headline_hardware": checked,
         "sources": audit_rows, "note": "No new GPU runs; figures summarize archived measurements."}
(HERE / "data_audit.json").write_text(json.dumps(audit, indent=2)+"\n")
print(json.dumps({k:v for k,v in audit.items() if k not in ("sources", "headline_hardware")}, indent=2))
