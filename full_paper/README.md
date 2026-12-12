# CS2420 Team 5: full paper, code, and data handoff

**Project:** One-Shot Linear-Combination Column Combining for Transformer
Systolic Arrays. **Authors:** Terry Su, Simon Kang, Kyle Wang, and Mark Hu.
This is our course-project research package. Start with the
[current staff reproduction guide](../STAFF_REPRODUCE.md) for tested commands
and expected outputs. The scientific data were frozen on December 9, 2026.

This folder assembles the local LC research materials that were not all present
in the Git repository or either December 1 ZIP. It includes the reference LC
study, the activation-normalized branch replication, the final course report,
and the separate December 4 group-size follow-up. Earlier papers and source
files are retained as background; the handoff does not claim to contain every
historical model checkpoint from the entire project.

**For the course final project:** use the
[English submission guide in the repository README](../README.md#final-project-submission-guide) to identify the report,
code, evidence downloads, and presentation materials to hand in.

**Start with the [full branch paper](output/pdf/OneShot_LC_Transformer_Paper_Branch_2026-12-01.pdf),
its [LaTeX source](paper/lc_branch_20261201/paper.tex), and the
[reference reproduction guide](paper/lc_20261201/REPRODUCE.md).** The shorter
[course report](output/pdf/Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu.pdf)
and its [source](paper/final_report_20261203/main.tex) are also included.

## Get the data

Source, PDFs, figures, and small measurement records are in Git. Large raw
records, frozen token tensors, hardware netlists, and locally retained fitted
payloads/moments are in the
[GitHub release](https://github.com/TerrySu1016/CS2420-Computing-at-scale/releases/tag/full-paper-2026-12-09).
The repository and release are public; downloads require no login or credentials.

The restored paper evidence occupies about 2.0 GB; restoring all retained local
data occupies about 11.6 GB. Release downloads total about 268 MB for the default
evidence, or 8.4 GB including the fitted payloads and moment caches.

Use Python 3.11 or 3.12. From the cloned repository:

```bash
cd full_paper
python handoff.py verify --code-only
python handoff.py restore
python handoff.py verify
```

Automatic downloads use the Python standard library without authentication. To
download manually, save the `evidence-*.zip` release assets into one directory,
then run:

```bash
python handoff.py restore --assets-dir /path/to/downloaded/assets
```

The default restore gets everything needed to inspect and replay the paper's
saved evidence. To also restore all locally retained fitted payloads and
calibration moment caches, download the `fitted-payloads-*.zip` and
`moment-cache-*.zip` assets, or let the restore script do it:

```bash
python handoff.py restore --all-local-data
python handoff.py verify --all-local-data
```

ZIPs are independent assets, not split ZIP fragments. The restore command
checks each archive and extracted file against SHA-256 before accepting it,
rejects unexpected paths, and refuses to overwrite locally changed files.
The [manifest](HANDOFF_MANIFEST.json) maps every scientific file to its size,
hash, Git/release location, and asset. No experiment or paid cloud resource is
launched by restoring data.

## Read and reproduce

Run the following commands from this folder after restoring the evidence.
The [current staff guide](../STAFF_REPRODUCE.md) takes precedence for public
downloads and reviewer setup. The frozen [course report guide](README_FINAL_REPORT.md)
describes the Python and
LaTeX environments; the [reference guide](paper/lc_20261201/REPRODUCE.md) and
[branch guide](validation/lc_branch_20261201/REPRODUCE.md) document the model
fits, frozen inputs, task evaluation, and hardware tools.

```bash
python paper/final_report_20261203/make_figures.py
python paper/final_report_20261203/build.py
python -m pytest tests/test_linear_combination.py tests/test_lc_pair_batch.py tests/test_lc_fit_reuse.py tests/test_lc_cc_reference.py tests/test_axis_cc.py tests/test_lc_mway.py -q
```

Verify the frozen handoff before regenerating figures or reports, because a
rebuild can change their bytes. Historical release verifiers refer to the
earlier ZIPs and their old manifests; use `handoff.py` for this assembled folder.

| Material | Location |
| --- | --- |
| Reference LC paper and tables | [paper/lc_20261201](paper/lc_20261201/) |
| Full branch paper and tables | [paper/lc_branch_20261201](paper/lc_branch_20261201/) |
| Final course report | [paper/final_report_20261203](paper/final_report_20261203/) |
| Methods and unit tests | [ccpack](ccpack/) and [tests](tests/) |
| Raw quality/task/hardware evidence | [reference results](validation/results/lc_20261201/) and [branch results](validation/results/lc_branch_20261201/) |
| RTL and cluster runners | [hardware](hardware/) and [cluster](cluster/) |
| December 4 follow-up | [protocol and code](validation/lc_mway_20261204/) and [results](validation/results/lc_mway_20261204/REPORT.md) |

The follow-up keeps its own protocol and negative results; it does not replace
the two-column paper. Its original scripts default to the author's C: drive.
Use this portable output path when replaying its summary:

```bash
python validation/lc_mway_20261204/summarize.py --output validation/results/lc_mway_20261204
```

## What is and is not complete

All scientific files in this handoff are actual files, including contents
recovered from Windows directory junctions and the earlier verified submission
archive. [Provenance](PROVENANCE.json) identifies those recoveries and the
source commit; [historical manifests](historical_manifests/) preserve the old
release inventories without pretending they describe this newer tree.

The two December 1 payload indexes list 104 fitted endpoint objects. **29 are
present locally and included with verified hashes; 75 were absent from the
available local files.** Their recorded private GCS locations and expected
hashes are preserved in the [availability inventory](LOCAL_PAYLOAD_AVAILABILITY.json).
Those cloud objects were not downloaded or revalidated for the December 9 handoff.
A subsequent December 12 metadata check found all 104 indexed GCS objects,
including the 75 absent from the handoff, with matching recorded sizes and
checksums. This was a metadata check, not a new full-payload SHA-256 audit.
The research VMs, persistent disks, and old disk snapshot have since been
deleted; the separate GCS result bucket is retained. Historical references
to stopped VMs describe the original experiment, not current availability.
The omitted payloads do not remove the raw losses, task outcomes, or hardware measurements
used to replay the paper's saved results, but this is not a complete offline
archive of all fitted model states.

Public pretrained model weights are not duplicated here. The reproduction
guide includes a downloader pinned to the original checkpoint revisions.
Credentials, virtual environments, redundant transport archives, compiled
executables, and unrelated historical fitted-model caches are excluded.
Recorded hardware cycles and physical estimates retain the limitations stated
in the papers; they are not measured end-to-end GPU or chip speedups.
