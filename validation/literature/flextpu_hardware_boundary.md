# FlexTPU hardware-method boundary

Verified from the public full paper on 2026-11-10, especially Sections 5.1 and
6.1 and Tables 3–4. He et al., *Squaring the circle: Executing Sparse Matrix
Computations on FlexTPU—a TPU-like processor*, PACT 2022,
[DOI](https://doi.org/10.1145/3559009.3569665),
[author PDF](https://blaauw.engin.umich.edu/wp-content/uploads/sites/342/2024/02/Squaring-the-circle_-Executing-Sparse-Matrix-Computations-on-FlexTPULa-TPU-like-processor.pdf).

The paper targets SpMV, including very sparse graph matrices, using Z-shape
mapping and modified PEs. Its evaluation combines a 128-by-128 cycle simulator
with FP32 RTL synthesized in a 28 nm library at 700 MHz. It reports 11% PE area
overhead versus its TPU baseline and discusses separately pipelined multiply
and add as a reason the overhead stays low. These figures cannot be transferred
to our FP16/FP32 fused datapath or Nangate45 process.

Implication for this project: sparse mapping, control overhead, and arithmetic
pipeline choices already have substantial prior art. Every implementation
comparison must control arithmetic semantics and available baseline options.
Our logical service bound and post-training quality experiment address a
different, narrower question; this paper alone neither establishes nor rules
out novelty for that combination. No reproduction is claimed.
