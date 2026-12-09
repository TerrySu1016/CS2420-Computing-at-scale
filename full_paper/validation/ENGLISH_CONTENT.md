# English content and preserved provenance

The English conversion covers all 14 project-authored documents containing Chinese and all 6 report-generation scripts containing Chinese. Existing English passages, experimental values, failure criteria, and scientific limitations are retained. The five PowerPoint decks, including notes, and all Git-visible PDF text were checked and already contained no Chinese text.

Legacy `_zh.md` filenames remain stable so existing links and historical references keep working. Those documents now contain English. Translated report templates produce English on future runs. Their numerical calculations and control flow are unchanged; a comparison of Python syntax trees after masking string literals confirms this for all six scripts.

Historical delivery audits describe the bytes at the time those audits ran. Translation changes document and reporting-script hashes. It does not change the original launch manifests, content-addressed snapshots, experimental ledgers, model checkpoints, or measurements. The [translation audit](./results/english_translation_audit.json) records old and new hashes separately rather than rewriting the original provenance.

The repository now disables automatic Git line-ending conversion through [`.gitattributes`](../.gitattributes). Experiment manifests hash exact bytes, including line endings. Publishing the working files byte for byte preserves those hashes across Windows and Linux; this includes restoring original CRLF bytes where earlier Git commits had normalized them to LF.

## Original evidence retained byte for byte

These are the only Git-visible text files still containing Han characters. Some package examples are Japanese rather than Chinese. These files are reference evidence, not current project prose.

| Original | Why it remains unchanged | English reading aid |
|---|---|---|
| [Frozen Phase 4 plan](./source_snapshots/a20630b1c87d20bd2cff0b299bc1101ac0f55e5480fe97223ee3921f3985904b.md) | Its filename is its SHA-256, referenced by historical experiment provenance. | The current [Phase 4 plan](./PHASE4_PLAN.md), including its execution boundaries, is translated. |
| [LSA block allocation source](./literature/lsa_source/layersp/blk.py) | This is an immutable upstream source excerpt with recorded Git blob provenance. | Comment translations below. |
| [LSA ER allocation source](./literature/lsa_source/layersp/er.py) | This is an immutable upstream source excerpt with recorded Git blob provenance. | Comment translations below. |
| [LSA entry point](./literature/lsa_source/main.py) | This is an immutable upstream source excerpt with recorded Git blob provenance. | Comment translations below. |
| [Original lm-eval installation metadata](./lmeval_install.json) | The installer record is hashed by subsequent data-exclusion and launch manifests. Its descriptions embed upstream language links and Unicode examples. | Metadata details below. |

See the [LSA source provenance](./literature/lsa_source/provenance.json) for exact upstream blob identifiers. No upstream comments or statements below are new experimental claims by this project.

## English translations of upstream LSA comments

Line numbers refer to the unchanged source files.

| File and line | English translation |
|---|---|
| `layersp/blk.py:254` | Softmax reduces variance. |
| `layersp/er.py:50` | Compute `rhs` and `divisor` in a single pass. |
| `layersp/er.py:55` | Allocate density. |
| `layersp/er.py:60` | If already designated fully dense, include all zero positions in `rhs` (`-n_zeros`). |
| `layersp/er.py:63` | For an ordinary layer, accumulate the allocatable nonzero positions. |
| `layersp/er.py:65` | ERK raw probability. |
| `layersp/er.py:72` | Find the largest `raw_prob`; if `epsilon * raw_prob > 1`, treat that layer as dense too. |
| `layersp/er.py:76` | Recompute `epsilon` in the next iteration. |
| `layersp/er.py:110` | Default path; it may need adjustment for the model. |
| `layersp/er.py:123` | Correction: use full path names consistent with `get_layer_wise_sparsity`. |
| `layersp/er.py:129` | Handle missing keys, for example by skipping them or using a default. |
| `layersp/er.py:130` | Example: use 0 as the default. |
| `main.py:189` | Configuration for the local model above. |
| `main.py:190` | GPU index to use. |

## Upstream package metadata

The Transformers and Hugging Face Hub descriptions link to Simplified Chinese, Traditional Chinese, or Japanese documentation. Pytablewriter includes a Japanese table about creational design patterns (Abstract Factory, Builder, Factory Method, Prototype, and Singleton). DataProperty includes the Japanese string meaning *I am a cat* as a Unicode-width example, and mbstrdecoder uses a string meaning *multibyte characters*. Shiguredo appears as a sponsor name. Translating those original strings in place would change the examples and invalidate the installation-record hash; they have no role in the project research conclusions.
