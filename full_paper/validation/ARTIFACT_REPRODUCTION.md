# Evidence access and reproduction levels

The numerical campaign, its technical continuations and their frozen sources
must remain byte-for-byte intact. This guide distinguishes reading the
completed evidence from rerunning a new scientific study. A clean-machine
reproduction has not been demonstrated.

## Recovering large raw evidence

After campaign completion, [package_large_evidence.py](package_large_evidence.py)
stores deterministic gzip copies of large new text records and the twenty
mapped/final netlists associated with the ten certified circuits. The raw
originals remain locally. The archive manifest records original and compressed
sizes and SHA-256 hashes. Targeted Git ignore entries prevent committing both
representations. This packaging does not alter a scientific measurement or
its recorded hash.

From the repository root, using Python's standard library only:

```text
python validation/package_large_evidence.py verify
python validation/package_large_evidence.py restore
```

Verification checks compressed identity and decompressed bytes. Restoration
refuses a conflicting existing file and checks that paths stay within the
repository. It recreates the exact paths expected by the original manifests.
The archive command is one-time and refuses to run before the entire active
campaign and numerical analysis complete. Do not run it again against a
published archive manifest.

## Reading and reanalyzing recorded results

The main launch declares all endpoints, contrast families and hardware choices.
The complete analysis retains every declared member. Figures and readable
reports have their own source/result hash records. Restoring the raw result
files is sufficient to inspect their per-document and per-task predictions;
it does not require a GPU. The paired-inference module uses NumPy and keeps
documents/items separate from the three fixed pipeline seeds.

Original analysis and runtime verifiers intentionally require the asset/source
closure declared in the manifests. They may also require cached endpoint
weights and external IP sources. Do not delete identity checks simply to make
an incomplete checkout pass. A read-only examination of already audited JSON
is distinct from independently regenerating all numerical outputs.

For a portable replay of recorded numerical evidence after restoring the
archives, use Python with NumPy (the observed version is 1.26.4):

```text
python validation/reproduce_main_statistics.py
```

This separate reader verifies all sixty raw result identities, checks stored
task sample numbers (including likelihoods) for finiteness, uses the frozen
item/document extractors, repeats all forty paired calculations with 50,000
draws, checks all 144 cost ratios against the raw recorded values and reapplies
the original claim decisions. It loads no model, tokenizer or external cache.
It is a replay of stored evidence, not a new model evaluation, independent
statistical method or physical-flow reproduction. It never weakens the original
runtime guards. The output refuses to overwrite an existing replay record;
use `--output validation/results/another_replay.json` for an additional record.

## Model and dataset assets

Large public weights, calibration tensors, generated endpoints, dataset caches
and local Python environments are excluded from Git. Their manifests record
revisions, document identities, token windows and content hashes. Reacquiring
an asset must reproduce its pinned bytes, not merely its current upstream name.
Compression uses [validation dependencies](../requirements-validation.txt).
Full tasks use the separate [observed lm-eval environment](../requirements-lmeval-observed.txt).
Those pins describe the existing local installation, not a validated installer
for a new operating system or CUDA driver.

The [task manifest](lmeval_task_manifest.json) pins PIQA, HellaSwag and ARC-Easy
dataset revisions and the upstream lm-eval task version. Raw sample records
contain benchmark text and both accuracy metrics; source attribution belongs
with any redistribution. The dataset creators' terms remain applicable.
The paper and its [reference file](../ProposalC_References.bib) cite these tasks,
OPT, WikiText-2 and C4.

The pinned dataset cards were checked on 10 November 2026:

| Dataset | License information in the pinned card | Source |
|---|---|---|
| PIQA | `unknown`; the card does not establish redistribution permission | [Pinned card](https://huggingface.co/datasets/ybisk/piqa/blob/2e8ac2dffd59bac8c3c6714948f4c551a0848bb0/README.md) |
| HellaSwag | MIT, linking the creator's repository license | [Pinned card](https://huggingface.co/datasets/Rowan/hellaswag/blob/218ec52e09a7e7462a5400043bb9a69a41d06b76/README.md), [license](https://github.com/rowanz/hellaswag/blob/master/LICENSE) |
| ARC-Easy | CC BY-SA 4.0 | [Pinned card](https://huggingface.co/datasets/allenai/ai2_arc/blob/210d026faf9955653af8916fad021475a3f00453/README.md), [license](https://creativecommons.org/licenses/by-sa/4.0/) |

The current project repository is private. The evidence packaging is not a
clearance to publish all embedded benchmark text or change repository visibility.
Per-item correctness and hashes can be distributed separately from benchmark
text when preparing a public research artifact.

## Hardware evidence

The preserved mapped and final netlists are exactly those named in the
[ten-circuit catalog](results/certified_hardware_catalog.json) and its final
connectivity certificates. The archive packager checks those certificate
hashes before including them. Original RTL, test-vector generators, independent
arithmetic checks, flow scripts, timing summaries and failure records accompany
the netlists. Generated netlists do not include the external standard-cell
simulation library or the complete tool installation.

Berkeley HardFloat and Nangate45 inputs remain pinned external dependencies.
Their licenses and source asset identities must be retained when reacquiring
them. The documented physical flow uses Yosys, OpenROAD and the recorded
typical-corner library. Regenerating physical design can depend on exact tool
versions and platform; a matching number alone does not establish identity
with the measured netlist.

## Rerunning construction

The main launch and continuations are one-time execution records, and their
entry points refuse to overwrite evidence. A new run requires a separate
evidence directory, new launch identities and an explicit interpretation of
whether its evaluation data have already been inspected. Reusing the current
reserved documents cannot make them unseen again. The original failure and
unchanged retry stay visible in the campaign history.
