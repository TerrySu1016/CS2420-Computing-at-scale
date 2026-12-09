// MODE 0: two ordinary 2:4 groups; 1: four rich pairs; 2: two rich pairs.
// Fixed local input order, three pipeline stages, four selected words per row.
// FP16 RNE pre-adds use unmodified Berkeley HardFloat, shared across rows.
module collision_frontend #(
  parameter integer ROWS=16,
  parameter integer MODE=1,
  parameter integer S=(MODE==2 ? 6 : 8)
)(
  input wire clk, rst,
  input wire [127:0] input_words,
  input wire [ROWS*S-1:0] selectors,
  input wire [ROWS*4-1:0] lane_enable,
  output reg [ROWS*64-1:0] output_words
);
  reg [127:0] input_q, raw_q;
  reg [ROWS*S-1:0] select_q, select_qq;
  reg [ROWS*4-1:0] enable_q, enable_qq;
  always @(posedge clk) begin
    if(rst) begin
      input_q<=0; raw_q<=0; select_q<=0; select_qq<=0; enable_q<=0; enable_qq<=0;
    end else begin
      input_q<=input_words; raw_q<=input_q; select_q<=selectors; select_qq<=select_q;
      enable_q<=lane_enable; enable_qq<=enable_q;
    end
  end
  wire [63:0] sums, diffs;
  genvar p, r, j;
  generate for(p=0;p<4;p=p+1)begin: preadd
    if(MODE==1 || (MODE==2 && p<2))begin: rich
      wire [16:0] a,b,s,d;
      wire [15:0] sum_bits,diff_bits;
      wire [4:0] fs,fd;
      reg [15:0] sum_q,diff_q;
      fNToRecFN #(5,11) ca(input_q[p*32+:16],a);
      fNToRecFN #(5,11) cb(input_q[p*32+16+:16],b);
      addRecFN #(5,11) add(1'b1,1'b0,a,b,3'b000,s,fs);
      addRecFN #(5,11) sub(1'b1,1'b1,a,b,3'b000,d,fd);
      recFNToFN #(5,11) cs(s,sum_bits);
      recFNToFN #(5,11) cd(d,diff_bits);
      always @(posedge clk)begin
        if(rst)begin sum_q<=0;diff_q<=0;end
        else begin sum_q<=sum_bits;diff_q<=diff_bits;end
      end
      assign sums[p*16+:16]=sum_q;
      assign diffs[p*16+:16]=diff_q;
    end else begin
      assign sums[p*16+:16]=0;
      assign diffs[p*16+:16]=0;
    end
  end
  for(r=0;r<ROWS;r=r+1)begin: row
    for(j=0;j<4;j=j+1)begin: lane
      wire [15:0] selected;
      if(MODE==0)begin: ordinary
        // The first survivor lies in positions 0..2; the second in 1..3.
        localparam integer BASE=(j/2)*4+(j%2);
        wire [1:0] s=select_qq[r*S+j*2+:2];
        assign selected=(s==0) ? raw_q[BASE*16+:16] :
                        (s==1) ? raw_q[(BASE+1)*16+:16] : raw_q[(BASE+2)*16+:16];
      end else if(MODE==1 || j<2)begin: coded
        wire [1:0] s=select_qq[r*S+j*2+:2];
        assign selected=(s==0) ? raw_q[j*32+:16] : (s==1) ? raw_q[j*32+16+:16] :
                        (s==2) ? sums[j*16+:16] : diffs[j*16+:16];
      end else begin: axis
        assign selected=select_qq[r*S+j+2] ? raw_q[j*32+16+:16] : raw_q[j*32+:16];
      end
      always @(posedge clk)begin
        if(rst)output_words[r*64+j*16+:16]<=0;
        else if(enable_qq[r*4+j])output_words[r*64+j*16+:16]<=selected;
      end
    end
  end endgenerate
endmodule
