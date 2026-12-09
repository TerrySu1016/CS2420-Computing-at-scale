# Completed one-shot CC research package

This version is assembled on November 24, 2026. It preserves older proposals and
manuscripts and includes the completed Qwen2.5-7B development matrix.

## Documents

- [Manuscript source](paper.tex) and [BibTeX references](references.bib).
- [Paper PDF](../../output/pdf/OneShot_CC_Transformer_Paper_2026-11-24.pdf).
- [Full report](../../reports/research_complete_20261124/Research_Report.md) and
  [report PDF](../../output/pdf/OneShot_CC_Experiment_Report_2026-11-24.pdf).
- [Figures](figures), [generated tables](tables), [CSV/JSON evidence](data).

## Build the manuscript

The generated figures/tables are included; compiling does not need model weights.
From this directory, with a standard TeX distribution:

```sh
pdflatex -interaction=nonstopmode -halt-on-error paper.tex
bibtex paper
pdflatex -interaction=nonstopmode -halt-on-error paper.tex
pdflatex -interaction=nonstopmode -halt-on-error paper.tex
```

On Windows the repository includes [build_documents.ps1](build_documents.ps1),
which also renders the report with Pandoc, stores final PDFs under `output/pdf`,
and keeps temporary build files under `tmp/pdfs`.

## Replay data and rebuild figures

From the repository root, use Python with NumPy and Matplotlib:

```sh
python paper/oneshot_cc_20261124/build_evidence.py
python paper/oneshot_cc_20261124/assemble_package.py
```

`build_evidence.py` verifies identities and numerical invariants and produces the
19 main dataset exports, source manifest, audit, seven tables and six figures.
`assemble_package.py` appends numerical report tables and builds a compact
replayable evidence snapshot. It does not launch cloud jobs or change checkpoints.
The package has a separate `replay_snapshot.py` to verify the compact snapshot
without access to the full research repository.

The full builder intentionally reads the original repository records. A standalone
document bundle contains the compact snapshot and figures, not the 72 MB Qwen
group-map record, model tensors, original text/image datasets, external physical
netlists or an EDA installation. Its manifest identifies the originals by path and
hash. Object presence in the remote inventory is not fresh tensor-payload verification.

## Interpretation

- GPU metrics measure model quality. They are not CC GPU speed benchmarks.
- Large-array cycle records are conditional analytical schedules.
- Small-array RTL/netlist clocks are simulated hardware execution, not silicon.
- The best replicated result is quality at matched static work; a new algorithm
  and full-model speedup are not established.
- Development curves, fresh C4 confirmation and historically reused tasks have
  different evidential roles. Keep them separate.

All generated documentation is English. Base model/data licensing remains with
the original sources. This is a research manuscript, not an accepted publication.
