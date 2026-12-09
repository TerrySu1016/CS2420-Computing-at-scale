# Matched teacher recovery for the upstream-default SliceGPT control

Declared before the default-calibration SliceGPT results and before any
teacher-recovery result. Use its fixed residual width 512 and saved complete
initial state after the 768 function-preservation control passes. Reconstruct
the topology using the pinned upstream loader's procedure, with strict state
loading, and check full forward and cached decoding on a tiny transformed OPT.

Reuse the unchanged common teacher-recovery engine: original OPT-125M teacher,
forward KL, no dropout, first 1M/4M unique C4 tokens, matching updates, optimizer,
batch, seed, precision and endpoint evaluation. Start from the original sliced
initializer. Train all retained decoder linear matrices and its two learned
shortcut matrices per layer. Those extra matrices are executable parameters
and remain in hardware accounting. Transformed embeddings/output head, biases
and RMS normalization behavior stay frozen. Report trainable parameter counts.

The recovered checkpoint contains decoder blocks only; later loading must
first restore the exact full sliced initializer for its transformed frozen
embedding/head assets, then replace the decoder state. An ordinary dense base
checkpoint is not sufficient. The fresh 256-document confirmation remains
sealed. This control may overturn the CC advantage and must be reported.

The pinned SliceGPT OPT adapter explicitly rejects post-attention layer norm,
which OPT-350M uses. Do not silently run this adapter on OPT-350M or claim a
reproduction there. A second-model SliceGPT comparison needs a supported
architecture or a separately validated implementation extension.
