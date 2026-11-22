// MODE=0: direct three-word broadcast; 1: independent lane flags;
// MODE=2: deletion-index encoding of the identical valid three-of-four choices.
module chain_frontend #(
  parameter integer ROWS=16,
  parameter integer MODE=2,
  parameter integer Q=4,
  parameter integer W=16,
  parameter integer INPUTS=(MODE==0 ? Q-1 : Q),
  parameter integer S=(MODE==1 ? Q-1 : $clog2(Q))
)(
  input wire clk,
  input wire rst,
  input wire [INPUTS*W-1:0] input_words,
  input wire [ROWS*S-1:0] selectors,
  input wire [ROWS-1:0] row_enable,
  output reg [ROWS*(Q-1)*W-1:0] output_words
);
  reg [INPUTS*W-1:0] input_q;
  reg [ROWS*S-1:0] select_q;
  reg [ROWS-1:0] enable_q;
  always @(posedge clk) begin
    if(rst) begin input_q<=0; select_q<=0; enable_q<=0; end
    else begin input_q<=input_words; select_q<=selectors; enable_q<=row_enable; end
  end
  genvar r,j;
  generate for(r=0;r<ROWS;r=r+1)begin: row
    for(j=0;j<Q-1;j=j+1)begin: lane
      wire [W-1:0] selected;
      if(MODE==0)begin: direct
        assign selected=input_q[j*W+:W];
      end else if(MODE==1)begin: flags
        assign selected=select_q[r*S+j] ? input_q[(j+1)*W+:W] : input_q[j*W+:W];
      end else begin: deletion
        assign selected=(select_q[r*S+:S] <= j) ? input_q[(j+1)*W+:W] : input_q[j*W+:W];
      end
      always @(posedge clk)begin
        if(rst) output_words[(r*(Q-1)+j)*W+:W]<=0;
        else if(enable_q[r]) output_words[(r*(Q-1)+j)*W+:W]<=selected;
      end
    end
  end endgenerate
endmodule
