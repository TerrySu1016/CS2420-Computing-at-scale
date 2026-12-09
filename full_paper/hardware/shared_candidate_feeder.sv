// Read Q original inputs once and delay overlapping candidate pairs by lane.
// The existing weight-stationary PE still has two input candidates per row.
module shared_candidate_feeder #(
  parameter integer Q=4, COLS=8, W=16,
  parameter integer GROUPS=COLS/(Q-1), ACTIVE=GROUPS*(Q-1)
)(
  input wire clk, rst, config_en,
  input wire [GROUPS-1:0] group_valid,
  input wire [GROUPS*Q*W-1:0] group_words,
  output wire [COLS-1:0] bottom_valid,
  output wire [COLS*2*W-1:0] bottom_words
);
  genvar g,j,d;
  generate for(g=0;g<GROUPS;g=g+1) begin: groups
    for(j=0;j<Q-1;j=j+1) begin: lanes
      wire [2*W-1:0] words [0:j];
      wire valid [0:j];
      assign words[0]=group_words[(g*Q+j)*W+:2*W];
      assign valid[0]=group_valid[g];
      for(d=0;d<j;d=d+1) begin: delays
        reg [2*W-1:0] words_q;
        reg valid_q;
        always @(posedge clk) begin
          if(rst || config_en) begin words_q<=0;valid_q<=0;end
          else begin words_q<=words[d];valid_q<=valid[d];end
        end
        assign words[d+1]=words_q;
        assign valid[d+1]=valid_q;
      end
      assign bottom_words[(g*(Q-1)+j)*2*W+:2*W]=words[j];
      assign bottom_valid[g*(Q-1)+j]=valid[j];
    end
  end
  // Padding PEs still propagate the same token, multiplying zero weights.
  for(j=ACTIVE;j<COLS;j=j+1) begin: padding
    localparam integer DELAY=Q-1+j-ACTIVE;
    reg [DELAY-1:0] valid_q;
    always @(posedge clk) begin
      if(rst || config_en) valid_q<=0;
      else valid_q<={valid_q[DELAY-2:0],group_valid[GROUPS-1]};
    end
    assign bottom_valid[j]=valid_q[DELAY-1];
    assign bottom_words[j*2*W+:2*W]=0;
  end endgenerate
endmodule
