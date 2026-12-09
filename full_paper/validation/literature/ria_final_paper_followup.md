# RIA final-paper retrieval follow-up, 2026-11-10

The previously unavailable [ICLR 2024 proceedings PDF](https://proceedings.iclr.cc/paper_files/paper/2024/file/db6ccc979860d7a233ecaf588bb23512-Paper-Conference.pdf)
is now accessible. Sections 3--5 and Appendices E/F were read. This updates
the retrieval boundary in the earlier notes; it is not a new reproduction.

The final paper separates the RIA importance metric from channel permutation,
which can use other scores. Permutation combines heuristic allocation and
Hungarian reassignment. It already compares structured and semi-structured
quality/latency. Appendix F discusses absorbing compatible permutations into
producer weights, shared indices for branches and residual-related runtime
handling. Those ideas are prior art, including free compatible FFN reordering.

Our pair-group implementation uses that assignment objective with explicit
alpha-2 batching and its own numerical provenance. Calling it RIA-style
grouping does not mean the full RIA metric or official end-to-end benchmark
has been reproduced. The new contribution must survive the specific
systolic input-service and fair-recovery comparison. State retained entries
explicitly, because N:M zero/retention conventions vary.

The LSA OpenReview PDF was retried separately and still returns a browser
verification page. Its earlier official-code inspection remains the verified
scope; the full paper has not been newly verified.
