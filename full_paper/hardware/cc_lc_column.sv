// A single weight-stationary column, with identical MACs and interface.
// FORMAT: 0 dense, 1 ordinary pairwise CC, 2 fixed-c LC, 3 shared-c LC.
module cc_lc_column #(
  parameter integer ROWS=128, FORMAT=0
)(
  input wire clk,rst,config_en,
  input wire [15:0] config_weights,
  input wire [1:0] config_selectors,
  input wire raw_valid,
  input wire [31:0] raw_words,
  input wire [15:0] slopes,
  input wire [ROWS*32-1:0] input_sums,
  output wire [ROWS-1:0] right_valid,
  output wire [ROWS*32-1:0] right_sums
);
  generate if(FORMAT==1)begin: ordinary_cc
    wire unused_valid;wire [31:0] unused_words;
    fp16_ws_tile #(.ALPHA(2),.ROWS(ROWS),.COLS(1)) column(
      .clk(clk),.rst(rst),.config_en(config_en),.config_weights(config_weights),
      .config_selectors(config_selectors[0]),.bottom_valid(raw_valid),
      .bottom_words(raw_words),.left_sums(input_sums),.right_valid(right_valid),
      .right_sums(right_sums),.top_valid(unused_valid),.top_words(unused_words));
  end else begin: dense_or_lc
    lc_systolic_tile #(.LC(FORMAT==0?0:FORMAT==2?2:1),.ROWS(ROWS),.COLS(1)) column(
      .clk(clk),.rst(rst),.config_en(config_en),.config_weights(config_weights),
      .config_selectors(config_selectors),.raw_valid(raw_valid),.raw_words(raw_words),
      .slopes(slopes),.input_sums(input_sums),.right_valid(right_valid),.right_sums(right_sums));
  end endgenerate
endmodule
