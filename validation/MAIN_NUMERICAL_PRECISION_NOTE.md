# GPU quality and ordered array arithmetic are different validations

The frozen PPL entry point evaluates FP16 model deployment and computes its
primary cross-entropy in FP32 from FP16 logits. Both frozen PPL/task entry
points disable TF32. That does not establish a particular serial accumulation
order for GPU GEMMs, nor does it disable every reduced-precision reduction
option of the FP16 GEMM backend.

A [fresh-process configuration observation](results/main_numerical_backend_observation.json)
in the validation environment records PyTorch 2.3.1+cu121 with
`allow_fp16_reduced_precision_reduction=True`. The frozen evaluation entry
points do not override this option. The observation initializes no CUDA
context, loads no model and executes no arithmetic. It is a default-configuration
observation, not an inspection of an already running child process, and does
not show which internal reduction kernel was selected for a given matrix.

The connected circuit instead uses the specified ordered FP16-input/FP32 fused
accumulation with round-to-nearest-even. Its arithmetic/forwarding tests and
mapped-netlist checks certify that implementation within their stated scope.
The packed-matrix checks separately compare FP32 selected-input gathers and
masked matmuls within tolerance. Neither check certifies full-model bitwise
agreement with every GPU GEMM kernel or the model's nonlinear operators.

Therefore the main study joins measured GPU model quality to the declared
array mapping/cost sensitivity. It does not measure full-model quality on a
fabricated array or establish identical GPU/RTL accumulation behavior. This
note clarifies the existing scope; it changes no flag, endpoint, evaluation,
source hash or claim gate. A different numerical execution mode would require
a separate explicitly identified experiment.
