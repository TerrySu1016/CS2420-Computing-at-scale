# Standard PPL benchmark material for the locked final evaluation

Prepare data only; run no model, select no method and do not open the existing
256-document confirmation token file. All model evaluations of this material
wait for the final recipe/comparator launch. This supplements, rather than
replaces, the independent document-level confirmation.

Use the already pinned WikiText-2 raw **test** parquet. Concatenate its text
rows with two newlines and tokenize with the pinned slow OPT tokenizer.
This is a standard benchmark, not a claim that this project has never seen
WikiText test: the earlier Wanda/SparseGPT reproduction already used it.

Download the **official C4 validation** shard
`en/c4-validation.00000-of-00008.json.gz` at the existing dataset revision
`1588ec454efa1a09f29cd18ddd04fe05fc8653a2`. Follow both pinned Wanda and
SparseGPT loaders: concatenate the first 1,100 document texts with one space,
tokenize once, and keep the first 256 times 2,048 tokens. Record the original
shard and token hashes, text hashes and source-loader identities. Report any
exact-text overlap with known project sample manifests without changing the
standard prefix. Do not mislabel the old train-shard development sample as
this benchmark.

Score fixed 2,048-token windows using the existing evaluation function after
final lock. Report stable FP32 cross-entropy PPL as primary and the existing
FP16-CE compatibility statistic separately. These concatenated windows are
not 256 independent documents; use the separate sealed document set for
document-bootstrap uncertainty. Neither benchmark permits post-opening
retuning followed by claiming a fresh confirmation.
