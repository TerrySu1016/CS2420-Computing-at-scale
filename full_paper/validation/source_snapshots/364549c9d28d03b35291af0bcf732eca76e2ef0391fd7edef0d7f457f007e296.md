# Equal four-epoch development extension

Declare this extension after all three 1,048,576-input-token endpoints and
before any four-epoch outcome. All three one-epoch methods failed at least
one +10% PPL gate; hybrid still performed best. This is adaptive development,
not independent confirmation. The reserved confirmation documents remain sealed.

Restart graph, CC and hybrid from their identical original LS construction,
with fresh optimizer state. Process the same fixed 2,048 sequences of length
512 in the same order for four epochs: 4,194,304 input tokens, 4,186,112 target
tokens, 1,048,576 unique input tokens, and exactly 1,024 optimizer updates.
This is repeated training data, not four million unique tokens.

Keep the same retained-weight masks, frozen parameters, AdamW settings,
learning rate 1e-5, 16-update warmup, clipping, microbatch/accumulation,
training seed and mixed-precision protocol. No masked weight may regrow and
no skipped optimizer update is accepted. Complete all three methods even if
one crosses a gate first. Evaluate only the initial model and the fixed final
endpoint. Existing one-epoch records and checkpoints remain unchanged.

This bounded extension uses the existing local GPU. It was chosen instead of
jumping to the optional ten-million-token run. The complete four-direction
comparison must include all three new endpoints before selecting a finalist;
only then freeze the independent document comparison. Recovery remains a
gradient-training method and cannot support a no-gradient or data-free claim.
