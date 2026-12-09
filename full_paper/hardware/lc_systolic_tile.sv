// Connected 48-PE quality-format replay. LC precomputes four streams at each
// column edge; row-specific codes remain static in the weight-stationary PEs.
// External input/weight memories are outside this compute microbenchmark.
module lc_systolic_tile #(
  parameter integer LC=1,ROWS=4,COLS=12,
  parameter integer ALPHA=LC?4:1, FRONT=(LC==1?4:3)
)(
  input wire clk,rst,config_en,
  input wire [COLS*16-1:0] config_weights,
  input wire [COLS*2-1:0] config_selectors,
  input wire [COLS-1:0] raw_valid,
  input wire [COLS*32-1:0] raw_words,
  input wire [COLS*16-1:0] slopes,
  input wire [ROWS*32-1:0] input_sums,
  output wire [ROWS-1:0] right_valid,
  output wire [ROWS*32-1:0] right_sums
);
  wire [COLS-1:0] bottom_valid;
  wire [COLS*ALPHA*16-1:0] bottom_words;
  wire [ROWS*32-1:0] left_sums;
  wire [COLS-1:0] top_valid;
  wire [COLS*ALPHA*16-1:0] top_words;
  wire [COLS*(LC?2:1)-1:0] selected;
  genvar c;
  generate if(LC)begin: coded
    reg [COLS-1:0] valid_q[0:FRONT-1];
    reg [ROWS*32-1:0] sums_q[0:FRONT-1];
    integer j;
    always @(posedge clk)begin
      if(rst || config_en)begin
        for(j=0;j<FRONT;j=j+1)begin valid_q[j]<=0;sums_q[j]<=0;end
      end else begin
        valid_q[0]<=raw_valid;sums_q[0]<=input_sums;
        for(j=1;j<FRONT;j=j+1)begin valid_q[j]<=valid_q[j-1];sums_q[j]<=sums_q[j-1];end
      end
    end
    assign bottom_valid=valid_q[FRONT-1];assign left_sums=sums_q[FRONT-1];
    assign selected=config_selectors;
    for(c=0;c<COLS;c=c+1)begin: precompute
      lc_shared_frontend #(.ROWS(4),.MODE(LC==1?2:1)) edge_unit(
        .clk(clk),.rst(rst || config_en),.input_words(raw_words[c*32+:32]),
        .slope(slopes[c*16+:16]),.selectors(8'he4),.output_words(bottom_words[c*64+:64]));
    end
  end else begin: dense
    assign bottom_valid=raw_valid;assign left_sums=input_sums;
    for(c=0;c<COLS;c=c+1)begin
      assign bottom_words[c*16+:16]=raw_words[c*32+:16];
      assign selected[c]=config_selectors[c*2];
    end
  end endgenerate
  fp16_ws_tile #(.ALPHA(ALPHA),.ROWS(ROWS),.COLS(COLS)) array(
    .clk(clk),.rst(rst),.config_en(config_en),.config_weights(config_weights),
    .config_selectors(selected),.bottom_valid(bottom_valid),.bottom_words(bottom_words),
    .left_sums(left_sums),.right_valid(right_valid),.right_sums(right_sums),
    .top_valid(top_valid),.top_words(top_words));
endmodule
