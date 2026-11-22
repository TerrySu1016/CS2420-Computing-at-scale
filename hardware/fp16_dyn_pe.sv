// Dynamic (activation-aware) column-combining PE, same arithmetic anchor as fp16_fma_pe.sv.
// Static CC (fp16_fma_pe): the cell receives ALPHA activation words and selects one; it holds one weight.
// Dynamic CC (this file): the cell receives ONE activation word plus a log2(ALPHA)-bit tag and holds
// ALPHA weights; the tag selects the weight. Register boundary, number formats and the unmodified
// Berkeley HardFloat FMA are identical to fp16_fma_pe.sv so the two areas compare directly.
module fp16_dyn_pe #(
  parameter integer ALPHA=2,
  parameter integer S=(ALPHA>1 ? $clog2(ALPHA) : 1)
)(
  input wire clk,
  input wire rst,
  input wire [15:0] input_word,
  input wire [S-1:0] tag,
  input wire [ALPHA*16-1:0] weight_words,
  input wire [31:0] partial_sum,
  output reg [31:0] result
);
  reg [15:0] x_q;
  reg [S-1:0] tag_q;
  reg [ALPHA*16-1:0] weights_q;
  reg [31:0] sum_q;
  always @(posedge clk) begin
    if(rst) begin x_q<=0;tag_q<=0;weights_q<=0;sum_q<=0;end
    else begin x_q<=input_word;tag_q<=tag;weights_q<=weight_words;sum_q<=partial_sum;end
  end
  wire [15:0] selected_w;
  generate if(ALPHA==1) begin
    assign selected_w=weights_q[15:0];
  end else begin
    assign selected_w=weights_q[tag_q*16+:16];
  end endgenerate
  wire [16:0] x16_rec,w16_rec;
  wire [32:0] x32_rec,w32_rec,sum_rec,out_rec;
  wire [31:0] out_bits;
  wire [4:0] x_flags,w_flags,fma_flags;
  fNToRecFN #(5,11) cvt_x(x_q,x16_rec);
  fNToRecFN #(5,11) cvt_w(selected_w,w16_rec);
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
