# Reserve new calibration pipelines without evaluating them

Prepare calibration seeds 5, 6 and 7, each with 128 distinct C4 documents and
one 2048-token window per document, before the final method is selected.
Use RNG seeds 242125/242126/242127. The groups are mutually document-disjoint
and exclude every document ID and exact text hash recorded in existing token
and validation manifests, including the full 10M recovery stream and the
reserved 256-document confirmation set. Include the source shard hash and
exact tokenizer assets. Reject duplicate text across all groups.

These are reserved model-construction inputs. Do not calculate model moments,
rank candidates, tune hyperparameters or evaluate their resulting compressed
models until the final recipe and controls are frozen. This preparation does
not open the confirmation set. Exact-text/document disjointness does not
establish semantic near-duplicate exclusion or original-pretraining absence.

The shared OPT tokenizer permits these token windows to be used for OPT-125M
and OPT-350M after asset identity is checked. A different tokenizer/model family
requires its own declared tokenization and matching protocol.
