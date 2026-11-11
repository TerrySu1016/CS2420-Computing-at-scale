# The original MX input contract is documented

Checked against [Kung, McDanel and Zhang, ASPLOS 2019](https://www.eecs.harvard.edu/~htk/publication/2019-asplos-kung-mcdanel-zhang.pdf),
Section 4.2, Figures 8--11, and Section 4.3.

The MX cell receives every candidate input, chooses the one needed locally,
and forwards the candidates upward. Their implementation supports up to eight
channels using bit-serial inputs: eight input bits per clock, rather than
eight parallel eight-bit words. High-precision accumulation motivates four
interleaved streams and additional datapaths. Input staging uses double buffers.

Thus the public paper answers the basic multiple-input question. Remaining
questions for the professor concern actual bank/port limits, physical routing,
and the intended precision/dataflow of a Transformer implementation.

Our FP16/FP32 scalar-cycle model is a different numerical implementation.
Its clock, port width and selector-cost ratio cannot be attributed to the
original bit-serial accelerator. Gap filling and stream interleaving already
appear in the original paper; the new finite-start scheduling experiment must
not claim these broad concepts as novel. CNN-versus-Transformer superiority
still requires a controlled comparison.
