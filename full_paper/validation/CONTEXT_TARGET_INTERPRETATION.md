# What is matched in the context experiment

The frozen protocol says that both teacher and student use each arm's
context length. Therefore **the teacher probability distributions are not
held fixed across the 512-versus-2048 comparison**. The matched quantities
are the input-token values/order, scored next-token positions and token
identities, update counts, initialization and optimization settings.

The observed gain is the effect of the longer-context recovery pipeline,
including longer teacher history, longer student history and different
absolute positional exposure. It does not isolate student context alone or
prove which component causes the gain. The corpus-controlled comparison
remains useful, but a phrase such as "identical distillation targets" would
be incorrect. No numerical code or experimental result is changed by this
clarification.

The four current **equal-2048-context** structural controls use the same
teacher on the same input batches. Their teacher distributions are matched
to the CC arm, so this clarification does not weaken that within-context
comparison. Finish those controls before any superiority claim. A crossed
teacher-context/student-context mechanism study is outside the current
bounded branch and is not required to report the narrower pipeline effect.
