// Single registered PE arithmetic anchor using unmodified Berkeley HardFloat.
// FP16 activation/weight, FP32 addend/output, fused round-to-nearest-even.
// This is a streaming partial-sum PE, not a complete array or a tensor core.
module fp16_fma_pe #(
  parameter integer ALPHA=2,
  parameter integer S=(ALPHA>1 ? $clog2(ALPHA) : 1)
)(
  input wire clk,
  input wire rst,
  input wire [ALPHA*16-1:0] input_words,
  input wire [S-1:0] selector,
  input wire [15:0] weight_word,
  input wire [31:0] partial_sum,
  output reg [31:0] result
);
  reg [ALPHA*16-1:0] words_q;
  reg [S-1:0] selector_q;
  reg [15:0] weight_q;
  reg [31:0] sum_q;
  always @(posedge clk) begin
    if(rst) begin words_q<=0;selector_q<=0;weight_q<=0;sum_q<=0;end
    else begin words_q<=input_words;selector_q<=selector;weight_q<=weight_word;sum_q<=partial_sum;end
  end
  wire [15:0] selected;
  generate if(ALPHA==1) begin
    assign selected=words_q[15:0];
  end else begin
    assign selected=words_q[selector_q*16+:16];
  end endgenerate
  wire [16:0] x16_rec,w16_rec;
  wire [32:0] x32_rec,w32_rec,sum_rec,out_rec;
  wire [31:0] out_bits;
  wire [4:0] x_flags,w_flags,fma_flags;
  fNToRecFN #(5,11) cvt_x(selected,x16_rec);
  fNToRecFN #(5,11) cvt_w(weight_q,w16_rec);
  recFNToRecFN #(5,11,8,24) widen_x(1'b1,x16_rec,3'b000,x32_rec,x_flags);
  recFNToRecFN #(5,11,8,24) widen_w(1'b1,w16_rec,3'b000,w32_rec,w_flags);
  fNToRecFN #(8,24) cvt_sum(sum_q,sum_rec);
  mulAddRecFN #(8,24) fma(1'b1,2'b00,x32_rec,w32_rec,sum_rec,3'b000,out_rec,fma_flags);
  recFNToFN #(8,24) cvt_out(out_rec,out_bits);
  always @(posedge clk) begin
    if(rst) result<=0;
    else result<=out_bits;
  end
endmodule
