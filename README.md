# Proposal C: Column Combining for Transformers

This repository contains the research code, experimental records, hardware studies, reports, and discussion slides for Proposal C.

The research asks when post-training column combining can retain model quality and save enough executable work to cover input-selection and routing costs on systolic arrays. Publication, Transformer superiority to CNNs, and end-to-end acceleration remain research objectives rather than established results.

## Latest results

- [FASRC GPU setup and execution](./cluster/fasrc/README.md) and [scale-pilot protocol](./validation/cluster_scale/PROTOCOL.md): pinned OPT and Qwen2.5 base-model series, matched projection-level controls, and Slurm scripts. Cluster access and scheduling still require verification; preparation and runtime smoke tests are not new research results.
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
