# Recovery execution details fixed before the first C run

The first source manifest is superseded before execution by the v2 manifest.
No C quality outcome or training update was observed before this revision.
Use non-reentrant gradient checkpointing, so frozen embedding inputs do not
disconnect the retained trainable block weights. AMP GradScaler starts at
128 and does not grow within 256 steps (growth interval 1,000,000). Any skipped
update is an execution failure; do not change the training token budget or
compare unequal successful update counts. All other settings remain exactly
those in the main A–D protocol. An independent tiny-OPT check verifies gradient
flow, frozen parameters and mask preservation before running the full model.
