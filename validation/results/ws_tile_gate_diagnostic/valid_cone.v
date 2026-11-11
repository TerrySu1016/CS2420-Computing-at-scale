module fp16_ws_tile(input clk,rst,config_en,
      input [63:0] config_weights,input [3:0] config_selectors,bottom_valid,
      input [63:0] bottom_words,input [255:0] left_sums,
      output [7:0] right_valid,output [255:0] right_sums,
      output [3:0] top_valid,output [63:0] top_words);
      wire _105887_,_001487_,_122160_;
      wire \columns[3].rows[0].valid_q ;
      assign right_valid={7'b0,\columns[3].rows[0].valid_q };
      assign right_sums=0;assign top_valid=0;assign top_words=0;
      NOR2_X1 _125529_ (
    .A1(config_en),
    .A2(rst),
    .ZN(_105887_)
  );
  AND2_X1 _148529_ (
    .A1(bottom_valid[3]),
    .A2(_105887_),
    .ZN(_001487_)
  );
  DFF_X1 _242980_ (
    .CK(clk),
    .D(_001487_),
    .Q(\columns[3].rows[0].valid_q ),
    .QN(_122160_)
  );
endmodule
