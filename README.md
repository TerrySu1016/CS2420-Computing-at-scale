# Proposal C: Column Combining for Transformers

This repository contains the research code, experimental records, hardware studies, reports, and discussion slides for Proposal C.

The research asks when post-training column combining can retain model quality and save enough executable work to cover input-selection and routing costs on systolic arrays. Publication, Transformer superiority to CNNs, and end-to-end acceleration remain research objectives rather than established results.

## Latest results

- [Cheaper compensation-aware selection: brief](./ProposalC_Cheap_Selection_Result_zh.md) and [full report](./validation/CHEAP_SELECTION_REPORT.md): seven candidates were screened. The selected OBS-initialized batched method improves fresh-document PPL at two OPT-125M budgets while substantially reducing offline cost relative to the earlier sequential search. Novelty and hardware superiority are not established.
- [Four-direction research decision](./ProposalC_Directions_Research_Decision.md) and [brief](./ProposalC_Directions_Decision_zh.md): includes unsuccessful directions, recovery-training results, and the conditions for further validation.
- [Follow-up study](./validation/COMPACTION_FOLLOWUP_REPORT.md) and [brief](./ProposalC_Followup_Results_zh.md): fair allocation, post-packing compaction, quality gates, and hardware-cost limits.
- [Paper draft](./ProposalC_Paper_Draft.md), [research dossier](./ProposalC_Research_Dossier.md), and [literature audit](./ProposalC_Literature_and_Evidence_Audit.md). Earlier documents describe the evidence available at their respective stages; later reports can supersede their conclusions.

## Code, evidence, and presentations

- [Compression implementations](./ccpack/) and [tests](./tests/).
- [Validation scripts, protocols, and reports](./validation/), [raw results](./validation/results/), and [figures](./validation/figures/).
- [Hardware RTL and protocols](./hardware/).
- Latest discussion slides: [PDF](./discussion_2026-11-09_followup/Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu.pdf) and [editable PowerPoint](./discussion_2026-11-09_followup/Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu.pptx). Earlier versions are retained in the other discussion directories.
- [Validation dependencies](./requirements-validation.txt). Run commands and experiment-specific prerequisites are recorded in the corresponding protocols and reports. Model/data caches and local Python environments are intentionally excluded from Git.

## Language and provenance

Project-authored documents and report templates are in English. Legacy `_zh.md` filenames are retained to preserve existing links and historical references; their current contents are English.

Five original evidence files retain Chinese or other CJK text because changing their bytes would invalidate recorded source hashes or alter third-party examples. English explanations and translations of their Chinese comments are provided in the [language and provenance note](./validation/ENGLISH_CONTENT.md). Frozen manifests and raw measurements have not been rewritten to imply that translated files were used in earlier experiments.
