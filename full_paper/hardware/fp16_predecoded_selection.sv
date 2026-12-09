// Share deterministic activation recoding before the independent input mux.
// Same raw FP16 interface, registers, FMA, reset and latency as the control.
module fp16_shared_selection #(
  parameter integer ALPHA=2,
  parameter integer ROWS=32,
  parameter integer K=1,
  parameter integer S=(ALPHA>1 ? $clog2(ALPHA) : 1),
  parameter integer GROUPS=(ROWS+K-1)/K
)(
  input wire clk,
  input wire rst,
  input wire [ALPHA*16-1:0] input_words,
  input wire [GROUPS*S-1:0] selectors,
  input wire [ROWS*16-1:0] weights,
  input wire [ROWS*32-1:0] partial_sums,
  output wire [ROWS*32-1:0] results
);
  reg [ALPHA*16-1:0] words_q;
  reg [GROUPS*S-1:0] selectors_q;
  reg [ROWS*16-1:0] weights_q;
  reg [ROWS*32-1:0] sums_q;
  always @(posedge clk) begin
    if(rst) begin words_q<=0;selectors_q<=0;weights_q<=0;sums_q<=0;end
    else begin words_q<=input_words;selectors_q<=selectors;weights_q<=weights;sums_q<=partial_sums;end
  end
  wire [ALPHA*33-1:0] activation_recoded;
  genvar lane,row;
  generate for(lane=0;lane<ALPHA;lane=lane+1) begin: input_bank
    wire [16:0] half_rec;
    wire [4:0] flags;
    fNToRecFN #(5,11) recode(words_q[lane*16+:16],half_rec);
    recFNToRecFN #(5,11,8,24) widen(1'b1,half_rec,3'b000,activation_recoded[lane*33+:33],flags);
  end endgenerate
  generate for(row=0;row<ROWS;row=row+1) begin: receivers
    wire [32:0] selected,w_rec,sum_rec,out_rec;
    wire [16:0] w_half;
    wire [4:0] w_flags,fma_flags;
    wire [31:0] out_bits;
    reg [31:0] result_q;
    if(ALPHA==1) begin
      assign selected=activation_recoded[32:0];
    end else begin
      assign selected=activation_recoded[selectors_q[(row/K)*S+:S]*33+:33];
    end
    fNToRecFN #(5,11) cvt_w(weights_q[row*16+:16],w_half);
    recFNToRecFN #(5,11,8,24) widen_w(1'b1,w_half,3'b000,w_rec,w_flags);
    fNToRecFN #(8,24) cvt_sum(sums_q[row*32+:32],sum_rec);
    mulAddRecFN #(8,24) fma(1'b1,2'b00,selected,w_rec,sum_rec,3'b000,out_rec,fma_flags);
    recFNToFN #(8,24) cvt_out(out_rec,out_bits);
    always @(posedge clk) begin
      if(rst) result_q<=0;
      else result_q<=out_bits;
    end
    assign results[row*32+:32]=result_q;
  end endgenerate
endmodule
