# CS2420 Team 5 Project: One-Shot Linear-Combination Column Combining

**Our CS2420 final project. Team 5: Terry Su, Simon Kang, Kyle Wang, and Mark Hu.**
We study post-training column combining for Transformer systolic arrays. This
repository contains our project implementation, experiments, measured records,
course report, and presentation. Third-party baselines and hardware IP retain
their original licenses and attribution.

**Course staff: start with [STAFF_REPRODUCE.md](STAFF_REPRODUCE.md).** It gives
the tested CPU evidence-replay path, unit-test commands, expected results, and
the separate CUDA/hardware requirements for new experiments. The repository
and data release are public; no GitHub login, API key, GCP account, or paid cloud
instance is required for the default reviewer checks.

**December 9 full-paper handoff:** the current manuscripts, final report, code,
raw experiment records, and reproduction instructions are collected in
[full_paper/](full_paper/). Large evidence files and locally retained fitted
payloads/moment caches are available through the linked
[data release](https://github.com/TerrySu1016/CS2420-Computing-at-scale/releases/tag/full-paper-2026-12-09).
Start with that folder for the current LC work. Its README identifies the
cloud-only fitted payloads that were not available locally; the earlier
research history below remains useful background.

The research asks when post-training column combining can retain model quality and save enough executable work to cover input-selection and routing costs on systolic arrays. Publication, Transformer superiority to CNNs, and end-to-end acceleration remain research objectives rather than established results.

## Final Project Submission Guide

**Team 5:** Terry Su, Simon Kang, Kyle Wang, and Mark Hu

**Project:** One-Shot Linear-Combination Column Combining for Transformer Systolic Arrays

Use the **course final report PDF** as the main submission document. Provide
the repository and data-release links alongside it so the reader can access
the implementation, report sources, and experimental evidence.

This guide maps the materials prepared in this repository. Follow the course's
current instructions for upload fields, deadlines, and whether slides or a
single ZIP are mandatory.

### 1. Recommended submission package

| Material | File or location | What to submit or provide |
| --- | --- | --- |
| Final report | [Course report PDF](full_paper/output/pdf/Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu.pdf) | Upload this PDF as the main final-project report. It includes references, a team contribution statement, and the supplement. |
| Code and report sources | [Full project folder](full_paper/), [implementation](full_paper/ccpack/), [tests](full_paper/tests/), [hardware](full_paper/hardware/), and [report source](full_paper/paper/final_report_20261203/) | Provide the repository link, or include these materials in a code archive if the course requires one. Keep the folder structure so scripts and LaTeX links work. |
| Experimental data and results | [Reference results](full_paper/validation/results/lc_20261201/), [branch results](full_paper/validation/results/lc_branch_20261201/), and the [data release](https://github.com/TerrySu1016/CS2420-Computing-at-scale/releases/tag/full-paper-2026-12-09) | Provide the release link together with the code. The two `evidence-*.zip` assets complete the default stored-evidence package. |
| Reproduction instructions and inventory | [Handoff README](full_paper/README.md), [course report guide](full_paper/README_FINAL_REPORT.md), and [SHA-256 manifest](full_paper/HANDOFF_MANIFEST.json) | Include these with the code so a reader can locate the data, check file integrity, and regenerate the report figures. Use the current handoff commands below to restore and verify this release. |

The repository and release downloads are **public**. The instructor and TAs
can access them without an account or credentials. If the submission portal
requires an archive instead of links, restore the default evidence first and
package the restored project folder according to the portal's size limit.
A normal GitHub **Code > Download ZIP** contains the Git files only; it does
not include the release attachments.

### 2. What the report contains

The course report covers the problem and motivation, the LC approach,
implementation, model-quality and hardware results, limitations, related work,
conclusion, and individual team contributions. References and supplementary
experimental details are included in the same PDF.

The prepared PDF has **3 main pages + 1 references page + 2 supplementary
pages = 6 pages total**, in IEEE US Letter, two-column format, with a 130-word
abstract. These are the properties checked in the repository's
[format audit](full_paper/paper/final_report_20261203/format_audit.json).
The [LaTeX main file](full_paper/paper/final_report_20261203/main.tex),
[supplement](full_paper/paper/final_report_20261203/supplement.tex),
[bibliography](full_paper/paper/final_report_20261203/references.bib), and
[figure-generation script](full_paper/paper/final_report_20261203/make_figures.py) are
included for editing and rebuilding.

### 3. Are the nine data packages also on GitHub?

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
hashes are listed in the [availability inventory](full_paper/LOCAL_PAYLOAD_AVAILABILITY.json).
Public pretrained weights are obtained separately using the
[pinned-model reproduction instructions](full_paper/paper/lc_20261201/REPRODUCE.md).

### 4. How a reviewer can restore and check the evidence

With Python 3.11 or 3.12, run from the repository root. The restore command
uses the Python standard library to download the public release without authentication:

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

After verification, follow the [course report guide](full_paper/README_FINAL_REPORT.md)
for dependencies and CPU figure replay. The [handoff README](full_paper/README.md)
documents the current restore workflow; older ZIP-verification commands in
historical guides apply to those older packages.

### 5. Additional materials to submit only if requested

- **Presentation:** [slide PDF](full_paper/final_presentation_20261201/Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu.pdf),
  [editable PowerPoint](full_paper/final_presentation_20261201/Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu.pptx),
  and [presenter notes](full_paper/final_presentation_20261201/Presenter_Notes.txt).
  The slide PDF and report PDF share a filename but are in different folders;
  use the report under [output/pdf](full_paper/output/pdf/) for the main written submission.
- **Extended paper:** [full branch manuscript](full_paper/output/pdf/OneShot_LC_Transformer_Paper_Branch_2026-12-01.pdf)
  and its [source](full_paper/paper/lc_branch_20261201/paper.tex), for additional derivation
  and experimental detail beyond the course report.
- **Later follow-up:** the [December 4 group-size study](full_paper/validation/results/lc_mway_20261204/REPORT.md)
  is separate supporting research and does not replace the course report.
- **Model payloads and caches:** the seven optional release archives described
  above, when retained model states or calibration caches are specifically needed.

### 6. Ready-to-paste submission note

> Team 5 submits **One-Shot Linear-Combination Column Combining for Transformer
> Systolic Arrays**, by Terry Su, Simon Kang, Kyle Wang, and Mark Hu. The attached
> course final report includes references, a supplement, and the team contribution
> statement. The implementation, tests, hardware sources, LaTeX sources, and
> reproduction instructions are available in the
> [GitHub project folder](https://github.com/TerrySu1016/CS2420-Computing-at-scale/tree/main/full_paper).
> Larger supporting data are hosted in the
> [GitHub Release](https://github.com/TerrySu1016/CS2420-Computing-at-scale/releases/tag/full-paper-2026-12-09).
> The two evidence archives are sufficient to restore the default stored-evidence
> package; the fitted-payload and moment-cache archives are optional. The repository
> and data downloads are public; no account or cloud credentials are required.

## Latest results

- [November 22 A100 sequential comparison](./validation/results/gcp_collision_20261122a/REPORT.md): all five methods completed on OPT-125M and OPT-1.3B, with a separately corrected author-style SparseGPT baseline. Full sum/difference coding halves block-linear coefficient counts without recovery training; its WikiText/C4 PPL penalty falls from +17.24%/+12.87% at 125M to +5.43%/+7.70% at 1.3B. INT8 RTN remains a stronger storage/quality reference. Conditional recoding and shared-polarity variants fail their development gates. These are positive representation/size results, not established algorithmic novelty or net acceleration. The [inventory audit](./validation/results/gcp_collision_20261122a/gcs_inventory_audit.json) finds all 1,080 expected GCS endpoint objects; both cloud workers have stopped.
- [Completed collision frontend study](./validation/results/collision_frontend_20261122c/result.json): all six 16/128-row circuits pass the 768-cycle RTL and mapped tests and finish physical estimation with positive setup slack at 5 ns. Full-code frontend area overhead over ordinary 2:4 falls from 70.4% to 30.1%; the budgeted format falls from 27.6% to 8.4% but misses the model-quality target. MACs, permutation, SRAM, CTS and full-system timing are excluded. The [archive verification](./validation/results/collision_frontend_20261122c/archive_verification.json) checks all 126 evidence members and the private GCS archive checksum.
- [November 22 collision-coding experiments](./validation/routing_graph/REPORT.md): a one-shot sum/difference representation substantially improves the all-72-linear OPT-125M development test: WikiText/C4 PPL 30.08/28.04 versus 50.07/41.27 for the strongest completed controls in this protocol. Dense PPL is 25.38/24.99, so both still miss the +10% quality target. The budgeted joint allocator adds only about 4% local-error improvement over same-format controls and fails its 5% gate. Representation gains are promising; algorithmic novelty and measured hardware benefit remain unproven. All 378 recorded endpoint identities passed the [artifact audit](./validation/routing_graph/artifact_audit.json).
- [Integrated November 21 research result](./validation/GCP_RESEARCH_RESULT.md): completed six-model scale characterization, a positive two-seed OPT-1.3B replication, full PIQA evaluation, and measured selector-frontend limits. The strongest conclusion is a replicated quality/static-work advantage; algorithmic novelty and net system acceleration remain unestablished.
- [Full PIQA downstream screen](./validation/results/gcp_downstream_20261121m/REPORT.md): all 1,838 items evaluated on the first fixed OPT-1.3B replication seed. Dense and CC both score 71.654%; matched and wider channel controls score 71.708% and 72.144%. All paired intervals cross zero. This task does not establish downstream superiority or formal equivalence; raw and normalized metrics are both retained.
- [Measured three-of-four input frontend](./validation/results/chain_frontend_20261121/REPORT.md): six designs pass the declared RTL, mapped and final-netlist checks. Compact selection coding saves only 2.0-2.3% frontend cell area, while remaining about 27% larger than direct broadcast. The [conditional area-time requirements](./validation/results/chain_frontend_20261121/BREAK_EVEN.md) quantify what a full implementation would need to achieve; no net speedup is established.
- [Two-seed fresh-data replication](./validation/results/gcp_replication_20261121k/REPORT.md) passed the frozen OPT-1.3B gate on seeds 23/37. On 64 newly selected official-C4 validation documents, CC changes PPL by +0.410%/+0.369%, versus +5.863%/+6.744% for the equal-static-work coupled channel control. Both also pass the declared WikiText-test conditions. The public WikiText test was used in earlier project phases; two seeds do not establish a precise calibration-population interval. This validates a quality/work advantage, not a new grouping algorithm or hardware speedup.
- [Matched static-work comparison](./validation/results/gcp_matched_20261121g/REPORT.md) and [quality/work frontier](./validation/results/gcp_frontier_20261121h/REPORT.md): established one-shot CC controls retain more quality than compensated coupled channel removal on completed OPT endpoints. The structural baseline receives both producer and output-projection savings. These are one-seed development results; selectors, input service and whole-system timing can reverse a static-work ranking.
- [New model-size evidence](./validation/results/gcp_scale_20261121/REPORT.md) and [figures](./validation/results/gcp_scale_20261121/figures/): all six checkpoints and both controls completed. OPT uses a matched FP16 protocol; Qwen uses a complete BF16 continuation after a dense FP16 numerical failure. Qwen compression penalties decrease at every tested size for both controls and datasets; the OPT RIA/WikiText curve is not monotone. These descriptive associations do not establish a universal scaling law. The [primary-source update](./validation/cluster_scale/PRIOR_ART_SCALE_UPDATE.md) explains why LS, larger-model compressibility and two-choice lanes are not new contributions by themselves.
- [GCP A100 results](./validation/results/gcp_grouping_20261121a/REPORT.md): eight full grouping endpoints and sixteen PPL evaluations completed on OPT-125M/Qwen2.5-0.5B. Quality is retained at the declared FFN-only scope, but neither OBS-based grouping candidate beats the strong controls; the candidate promotion gate failed. The [separate control-size study](./validation/cluster_scale/GCP_CONTROL_SCALE_PROTOCOL.md) characterizes established Wanda/RIA grouping at 1.3B/1.5B without promoting those failed candidates. [Execution and limits](./cluster/gcp/README.md). No Harvard full endpoints are duplicated.
- [FASRC GPU setup and execution](./cluster/fasrc/README.md) and [scale-pilot protocol](./validation/cluster_scale/PROTOCOL.md): cluster access, the GPU bootstrap and pinned-asset preparation completed; the finite small/medium campaign was submitted. Its last recorded GPU-array state was pending. Preparation and runtime smoke tests are not new research results.
- [Reopened one-shot mechanism experiments](./ProposalC_OneShot_Reopen.md): two local mechanism screens, eight full models and sixteen development PPL evaluations. Overlapping three-of-four candidates improve over the old partial-pair CC, but the tested grouping does not consistently beat fixed contiguous 3:4. Both candidate mechanisms fail their final promotion gates; no new method or net hardware win is claimed. [Candidate-graph hypothesis and next gates](./validation/novelty_reopen/CANDIDATE_GRAPH_PLAN.md).
- [Completed main-result manuscript](./ProposalC_Paper_Main_Result.md), [complete numerical report](./validation/MAIN_CONFIRMATION_REPORT.md), and [current evidence summary](./ProposalC_Main_Result_Progress.md). All twenty independent endpoints, sixty PPL evaluations, sixty full-task evaluations and forty paired contrasts are complete.
- Both CC families pass the declared PPL limits. The 125M primary control fails one official-C4 point; the prespecified wider 125M control and CC pass all quality/task gates, while CC costs 0.91?1.16% more at the selected short-prefill workload. The 350M primary pair passes PPL gates and costs 3.28?3.56% more, with some downstream intervals inconclusive. All 144 actual cost ratios exceed one; secondary comparisons retain their declared role.
- [Break-even targets](./validation/MAIN_BREAK_EVEN_REPORT.md) and [ordered cost analysis](./validation/MAIN_COST_COMPONENTS_REPORT.md) explain the measured boundary. The physical/logical join is a cross-scale sensitivity, not measured whole-chip speed or energy.
- [CPU stored-evidence replay](./validation/results/main_artifact_reproduction.json) passed all sixty raw identities, forty paired calculations and 144 cost ratios. [Reproduction and archive instructions](./validation/ARTIFACT_REPRODUCTION.md) distinguish this replay from a clean-machine repeat of models and physical design.
- [Complete development grid](./validation/REFINED_DEVELOPMENT_FRONTIER_REPORT.md), [survivor-transfer study](./validation/OPT350_CHEAP_TRANSFER_REPORT.md), [four-direction research decision](./ProposalC_Directions_Research_Decision.md), [recovery controls](./validation/CONTEXT_STRONG_CONTROLS_REPORT.md), and [earlier follow-up](./validation/COMPACTION_FOLLOWUP_REPORT.md) retain unsuccessful attempts and explain why the original apparent wins changed.
- The [earlier paper draft](./ProposalC_Paper_Draft.md), [research dossier](./ProposalC_Research_Dossier.md), and [literature audit](./ProposalC_Literature_and_Evidence_Audit.md) remain available. Their stage-specific findings are superseded where the completed main study states a different conclusion.

## Code, evidence, and presentations

- [Compression implementations](./ccpack/) and [tests](./tests/).
- [Validation scripts, protocols, and reports](./validation/), [raw results and lossless archives](./validation/results/), and [figures](./validation/figures/). Large text records and twenty certified netlists use the [archive manifest](./validation/large_evidence_manifest.json); restore their exact original paths using the reproduction guide.
- [Hardware RTL and protocols](./hardware/).
- Latest discussion slides: [PDF](./discussion_2026-11-09_followup/Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu.pdf) and [editable PowerPoint](./discussion_2026-11-09_followup/Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu.pptx). Earlier versions are retained in the other discussion directories.
- [Validation dependencies](./requirements-validation.txt). Run commands and experiment-specific prerequisites are recorded in the corresponding protocols and reports. Model/data caches and local Python environments are intentionally excluded from Git.
- Downstream tasks use a separate environment: [observed dependency pins](./requirements-lmeval-observed.txt), [full version inventory](./validation/results/main_lmeval_environment_inventory.json), and [the pre-evaluation routing correction](./validation/MAIN_TASK_ENVIRONMENT_CONTINUATION.md). These record the local environment; clean-machine installation is not yet validated.

## Language and provenance

Project-authored documents and report templates are in English. Legacy `_zh.md` filenames are retained to preserve existing links and historical references; their current contents are English.

Five original evidence files retain Chinese or other CJK text because changing their bytes would invalidate recorded source hashes or alter third-party examples. English explanations and translations of their Chinese comments are provided in the [language and provenance note](./validation/ENGLISH_CONTENT.md). Frozen manifests and raw measurements have not been rewritten to imply that translated files were used in earlier experiments.
