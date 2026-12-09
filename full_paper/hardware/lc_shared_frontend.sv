// MODE 0: ordinary CC; 1: fixed c=1 LC; 2: arbitrary shared FP16 c LC.
// One original input pair broadcasts to ROWS receivers. II=1, with 2/3/4
// pipeline stages for CC/fixed-c LC/general LC. No unnecessary CC stages.
module lc_shared_frontend #(
  parameter integer ROWS=16,
  parameter integer MODE=2,
  parameter integer S=(MODE==0 ? 1 : 2)
)(
  input wire clk, rst,
  input wire [31:0] input_words,
  input wire [15:0] slope,
  input wire [ROWS*S-1:0] selectors,
  output reg [ROWS*16-1:0] output_words
);
  reg [31:0] raw0,raw1,raw2;
  reg [15:0] slope0,scaled1,sum2,diff2;
  reg [ROWS*S-1:0] select0,select1,select2;
  wire [15:0] scaled,plus,minus;
  always @(posedge clk) begin
    if(rst) begin
      raw0<=0;raw1<=0;raw2<=0;slope0<=0;scaled1<=0;
      sum2<=0;diff2<=0;select0<=0;select1<=0;select2<=0;
    end else begin
      raw0<=input_words;raw1<=raw0;raw2<=raw1;slope0<=slope;
      scaled1<=scaled;sum2<=plus;diff2<=minus;
      select0<=selectors;select1<=select0;select2<=select1;
    end
  end
  generate if(MODE==2) begin: scale
    wire [16:0] b,c,result;wire [4:0] flags;
    fNToRecFN #(5,11) cb(raw0[31:16],b);
    fNToRecFN #(5,11) cc(slope0,c);
    mulRecFN #(5,11) mul(1'b1,b,c,3'b000,result,flags);
    recFNToFN #(5,11) cr(result,scaled);
  end else begin
    assign scaled=raw0[31:16];
  end endgenerate
  generate if(MODE!=0) begin: preadd
    wire [16:0] a,b,s,d;wire [4:0] fs,fd;
    fNToRecFN #(5,11) ca(MODE==1 ? raw0[15:0] : raw1[15:0],a);
    fNToRecFN #(5,11) cb(MODE==1 ? raw0[31:16] : scaled1,b);
    addRecFN #(5,11) add(1'b1,1'b0,a,b,3'b000,s,fs);
    addRecFN #(5,11) sub(1'b1,1'b1,a,b,3'b000,d,fd);
    recFNToFN #(5,11) cs(s,plus);
    recFNToFN #(5,11) cd(d,minus);
  end else begin
    assign plus=0;assign minus=0;
  end endgenerate
  genvar r;
  generate for(r=0;r<ROWS;r=r+1)begin: receiver
    wire [15:0] selected;
    if(MODE==0)begin
      assign selected=select0[r] ? raw0[31:16] : raw0[15:0];
    end else begin
      wire [1:0] s=MODE==1 ? select1[r*2+:2] : select2[r*2+:2];
      wire [31:0] raw=MODE==1 ? raw1 : raw2;
      assign selected=s==0 ? raw[15:0] : s==1 ? raw[31:16] : s==2 ? sum2 : diff2;
    end
    always @(posedge clk) begin
      if(rst)output_words[r*16+:16]<=0;
      else output_words[r*16+:16]<=selected;
    end
  end endgenerate
endmodule
