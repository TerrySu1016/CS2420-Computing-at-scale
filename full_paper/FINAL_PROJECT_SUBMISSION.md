# CS2420 Final Project Submission Guide

**Team 5:** Terry Su, Simon Kang, Kyle Wang, and Mark Hu

**Project:** One-Shot Linear-Combination Column Combining for Transformer Systolic Arrays

Use the **course final report PDF** as the main submission document. Provide
the repository and data-release links alongside it so the reader can access
the implementation, report sources, and experimental evidence.

This guide maps the materials prepared in this repository. Follow the course's
current instructions for upload fields, deadlines, and whether slides or a
single ZIP are mandatory.

## 1. Recommended submission package

| Material | File or location | What to submit or provide |
| --- | --- | --- |
| Final report | [Course report PDF](output/pdf/Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu.pdf) | Upload this PDF as the main final-project report. It includes references, a team contribution statement, and the supplement. |
| Code and report sources | [Full project folder](./), [implementation](ccpack/), [tests](tests/), [hardware](hardware/), and [report source](paper/final_report_20261203/) | Provide the repository link, or include these materials in a code archive if the course requires one. Keep the folder structure so scripts and LaTeX links work. |
| Experimental data and results | [Reference results](validation/results/lc_20261201/), [branch results](validation/results/lc_branch_20261201/), and the [data release](https://github.com/TerrySu1016/CS2420-Computing-at-scale/releases/tag/full-paper-2026-12-09) | Provide the release link together with the code. The two `evidence-*.zip` assets complete the default stored-evidence package. |
| Reproduction instructions and inventory | [Handoff README](README.md), [course report guide](README_FINAL_REPORT.md), and [SHA-256 manifest](HANDOFF_MANIFEST.json) | Include these with the code so a reader can locate the data, check file integrity, and regenerate the report figures. Use the current handoff commands below to restore and verify this release. |

The repository is **private**. The instructor and TAs need repository access
to open both the source files and release downloads. If the submission portal
requires an archive instead of links, restore the default evidence first and
package the restored project folder according to the portal's size limit.
A normal GitHub **Code > Download ZIP** contains the Git files only; it does
not include the release attachments.

## 2. What the report contains

The course report covers the problem and motivation, the LC approach,
implementation, model-quality and hardware results, limitations, related work,
conclusion, and individual team contributions. References and supplementary
experimental details are included in the same PDF.

The prepared PDF has **3 main pages + 1 references page + 2 supplementary
pages = 6 pages total**, in IEEE US Letter, two-column format, with a 130-word
abstract. These are the properties checked in the repository's
[format audit](paper/final_report_20261203/format_audit.json).
The [LaTeX main file](paper/final_report_20261203/main.tex),
[supplement](paper/final_report_20261203/supplement.tex),
[bibliography](paper/final_report_20261203/references.bib), and
[figure-generation script](paper/final_report_20261203/make_figures.py) are
included for editing and rebuilding.

## 3. Are the nine data packages also on GitHub?

**Yes.** All nine ZIP files are uploaded as assets of the same repository's
[December 9 GitHub Release](https://github.com/TerrySu1016/CS2420-Computing-at-scale/releases/tag/full-paper-2026-12-09).
They total approximately **8.4 GB**. They are independent archives, not parts
of one split ZIP.

| Release assets | Download size | When they are needed |
| --- | --- | --- |
| `evidence-01.zip` and `evidence-02.zip` | About 268 MB combined | Default evidence restoration: larger raw records, frozen inputs, and hardware evidence that accompany the files already in Git. |
| `fitted-payloads-01.zip` through `fitted-payloads-03.zip` | About 2.94 GB combined | Optional access to the fitted model payloads retained locally. |
| `moment-cache-01.zip` through `moment-cache-04.zip` | About 5.22 GB combined | Optional access to the retained calibration moment caches. |

**Downloading all 8.4 GB is unnecessary for reading the report or replaying
its saved evidence.** The Git files plus the two evidence archives form the
default restored paper-evidence folder, about 2.0 GB. Restoring all nine
archives produces about 11.6 GB of scientific files.

The larger download contains all locally retained payloads in this handoff,
but not every historical model state: 29 of the 104 indexed fitted endpoint
objects were available locally; 75 were absent. Their recorded locations and
hashes are listed in the [availability inventory](LOCAL_PAYLOAD_AVAILABILITY.json).
Public pretrained weights are obtained separately using the
[pinned-model reproduction instructions](paper/lc_20261201/REPRODUCE.md).

## 4. How a reviewer can restore and check the evidence

With Python 3.11 or 3.12 and an authenticated GitHub CLI (`gh`) that has access
to this repository, run from the repository root:

```bash
cd full_paper
python handoff.py verify --code-only
python handoff.py restore
python handoff.py verify
```

The default restore downloads only the two evidence archives. For manual
downloads, save those archives together and use
`python handoff.py restore --assets-dir /path/to/downloaded/assets` instead.
Verification checks the frozen files against the manifest; it does not run
model fitting or launch cloud jobs.

After verification, follow the [course report guide](README_FINAL_REPORT.md)
for dependencies and CPU figure replay. The [handoff README](README.md)
documents the current restore workflow; older ZIP-verification commands in
historical guides apply to those older packages.

## 5. Additional materials to submit only if requested

- **Presentation:** [slide PDF](final_presentation_20261201/Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu.pdf),
  [editable PowerPoint](final_presentation_20261201/Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu.pptx),
  and [presenter notes](final_presentation_20261201/Presenter_Notes.txt).
  The slide PDF and report PDF share a filename but are in different folders;
  use the report under [output/pdf](output/pdf/) for the main written submission.
- **Extended paper:** [full branch manuscript](output/pdf/OneShot_LC_Transformer_Paper_Branch_2026-12-01.pdf)
  and its [source](paper/lc_branch_20261201/paper.tex), for additional derivation
  and experimental detail beyond the course report.
- **Later follow-up:** the [December 4 group-size study](validation/results/lc_mway_20261204/REPORT.md)
  is separate supporting research and does not replace the course report.
- **Model payloads and caches:** the seven optional release archives described
  above, when retained model states or calibration caches are specifically needed.

## 6. Ready-to-paste submission note

> Team 5 submits **One-Shot Linear-Combination Column Combining for Transformer
> Systolic Arrays**, by Terry Su, Simon Kang, Kyle Wang, and Mark Hu. The attached
> course final report includes references, a supplement, and the team contribution
> statement. The implementation, tests, hardware sources, LaTeX sources, and
> reproduction instructions are available in the
> [GitHub project folder](https://github.com/TerrySu1016/CS2420-Computing-at-scale/tree/main/full_paper).
> Larger supporting data are hosted in the
> [GitHub Release](https://github.com/TerrySu1016/CS2420-Computing-at-scale/releases/tag/full-paper-2026-12-09).
> The two evidence archives are sufficient to restore the default stored-evidence
> package; the fitted-payload and moment-cache archives are optional. Repository
> access is required because the project is private.
