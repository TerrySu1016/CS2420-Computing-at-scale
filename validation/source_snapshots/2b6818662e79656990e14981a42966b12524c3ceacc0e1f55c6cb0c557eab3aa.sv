// Dynamic selectors shared across adjacent receiver rows.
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
  genvar row;
  generate for(row=0;row<ROWS;row=row+1) begin: receivers
    fp16_fma_pe #(.ALPHA(ALPHA)) pe(
      .clk(clk),.rst(rst),.input_words(input_words),
      .selector(selectors[(row/K)*S+:S]),.weight_word(weights[row*16+:16]),
      .partial_sum(partial_sums[row*32+:32]),.result(results[row*32+:32])
    );
  end endgenerate
endmodule
