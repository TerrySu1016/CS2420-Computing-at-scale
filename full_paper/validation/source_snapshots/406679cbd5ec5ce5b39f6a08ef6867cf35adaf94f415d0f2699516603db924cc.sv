// Registered, bit-transparent input broadcast/selection frontend.
// W=16 transports FP16 bit patterns but performs no floating-point arithmetic.
// Per-row enables preserve distinct receiver state for the ALPHA=1 baseline.
module cc_frontend #(
  parameter integer ALPHA=2,
  parameter integer ROWS=16,
  parameter integer W=16,
  parameter integer S=(ALPHA>1 ? $clog2(ALPHA) : 1)
)(
  input wire clk,
  input wire rst,
  input wire [ALPHA*W-1:0] input_words,
  input wire [ROWS*S-1:0] selectors,
  input wire [ROWS-1:0] row_enable,
  output reg [ROWS*W-1:0] output_words
);
  reg [ALPHA*W-1:0] input_q;
  reg [ROWS*S-1:0] select_q;
  reg [ROWS-1:0] enable_q;
  always @(posedge clk) begin
    if (rst) begin input_q<=0;select_q<=0;enable_q<=0;end
    else begin input_q<=input_words;select_q<=selectors;enable_q<=row_enable;end
  end
  genvar r;
  generate for(r=0;r<ROWS;r=r+1)begin: receiver
    wire [W-1:0] selected;
    if(ALPHA==1)begin: direct
      assign selected=input_q[W-1:0];
    end else begin: multiplexed
      assign selected=input_q[select_q[r*S+:S]*W+:W];
    end
    always @(posedge clk) begin
      if(rst)output_words[r*W+:W]<=0;
      else if(enable_q[r])output_words[r*W+:W]<=selected;
    end
  end endgenerate
endmodule
