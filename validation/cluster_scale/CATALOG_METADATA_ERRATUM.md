# Qwen gated-MLP metadata correction

Found during the 2026-11-21 audit. The historical catalog incorrectly labels
Qwen2 models with `gated: false`. The installed Transformers `Qwen2MLP` defines
`down_proj(act(gate_proj(x)) * up_proj(x))`; these are gated MLPs. Future catalog
entries now carry `gated: true`. The old catalog is preserved by its content
hash in the source snapshots, and deployed releases/raw results are unchanged.

This field was descriptive and is not read by the scale experiment code.
The pilot targets the actual `down_proj`, and counts the weights of every
instantiated `torch.nn.Linear`, including both producer projections and the
vocabulary head. The measured PPL, parameter counts and recorded saved-MAC
fractions therefore do not change. The static coupled-channel frontier in this
study is explicitly restricted to OPT and rejects Qwen inputs.

A future Qwen structural comparison must compact **both gate and up producers**
as well as down-projection columns. Reusing OPT's two-projection savings factor
would under-credit that baseline. Qwen requires three-projection accounting and
its actual tile rounding. Do not use the stale metadata in raw records to infer
an ungated architecture or copy OPT's equal-work retention fraction to Qwen.
