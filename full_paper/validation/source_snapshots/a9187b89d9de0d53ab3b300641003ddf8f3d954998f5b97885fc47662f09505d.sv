// Shared candidate recoding inside each connected row cluster; independent selectors.
module fp16_predecoded_tile #(
  parameter integer ALPHA=2, ROWS=8, COLS=4, CLUSTER=4,
  parameter integer S=(ALPHA>1 ? $clog2(ALPHA) : 1)
)(
  input wire clk, rst, config_en,
  input wire [COLS*16-1:0] config_weights,
  input wire [COLS*S-1:0] config_selectors,
  input wire [COLS-1:0] bottom_valid,
  input wire [COLS*ALPHA*16-1:0] bottom_words,
  input wire [ROWS*32-1:0] left_sums,
  output wire [ROWS-1:0] right_valid,
  output wire [ROWS*32-1:0] right_sums,
  output wire [COLS-1:0] top_valid,
  output wire [COLS*ALPHA*16-1:0] top_words
);
  wire [15:0] weights [0:ROWS][0:COLS-1];
  wire [S-1:0] selectors [0:ROWS][0:COLS-1];
  wire [ALPHA*16-1:0] activations [0:ROWS][0:COLS-1];
  wire valid [0:ROWS][0:COLS-1];
  wire [31:0] sums [0:ROWS-1][0:COLS];
  wire output_valid [0:ROWS-1][0:COLS-1];
  genvar r,c,g,a;
  generate for(c=0;c<COLS;c=c+1) begin: columns
    assign weights[0][c]=config_weights[c*16+:16];
    assign selectors[0][c]=config_selectors[c*S+:S];
    assign activations[0][c]=bottom_words[c*ALPHA*16+:ALPHA*16];
    assign valid[0][c]=bottom_valid[c];
    assign top_words[c*ALPHA*16+:ALPHA*16]=activations[ROWS][c];
    assign top_valid[c]=valid[ROWS][c];
    wire [ALPHA*33-1:0] decoded [0:(ROWS+CLUSTER-1)/CLUSTER-1];
    for(g=0;g<(ROWS+CLUSTER-1)/CLUSTER;g=g+1) begin: input_clusters
      for(a=0;a<ALPHA;a=a+1) begin: candidates
        wire [16:0] half_rec;
        wire [4:0] flags;
        fNToRecFN #(5,11) recode(activations[g*CLUSTER][c][a*16+:16],half_rec);
        recFNToRecFN #(5,11,8,24) widen(1'b1,half_rec,3'b000,decoded[g][a*33+:33],flags);
      end
    end
    for(r=0;r<ROWS;r=r+1) begin: rows
      reg [15:0] weight_q;
      reg [S-1:0] selector_q;
      reg [ALPHA*16-1:0] activation_q;
      reg valid_q;
      reg [31:0] sum_q;
      assign weights[r+1][c]=weight_q;
      assign selectors[r+1][c]=selector_q;
      if(((r+1)%CLUSTER)==0 || r==ROWS-1) begin: cluster_boundary
        assign activations[r+1][c]=activation_q;
        assign valid[r+1][c]=valid_q;
      end else begin: cluster_broadcast
        assign activations[r+1][c]=activations[r][c];
        assign valid[r+1][c]=valid[r][c];
      end
      assign output_valid[r][c]=valid_q;
      assign sums[r][c+1]=sum_q;
      wire [32:0] x32_rec;
      if(ALPHA==1) begin
        assign x32_rec=decoded[r/CLUSTER][32:0];
      end else begin
        assign x32_rec=decoded[r/CLUSTER][selector_q*33+:33];
      end
      wire [16:0] w16_rec;
      wire [32:0] w32_rec,sum_rec,out_rec;
      wire [31:0] out_bits;
      wire [4:0] w_flags,fma_flags;
      fNToRecFN #(5,11) cvt_w(weight_q,w16_rec);
      recFNToRecFN #(5,11,8,24) widen_w(1'b1,w16_rec,3'b000,w32_rec,w_flags);
      fNToRecFN #(8,24) cvt_sum(sums[r][c],sum_rec);
      mulAddRecFN #(8,24) fma(1'b1,2'b00,x32_rec,w32_rec,sum_rec,3'b000,out_rec,fma_flags);
      recFNToFN #(8,24) cvt_out(out_rec,out_bits);
      always @(posedge clk) begin
        if(rst) begin
          weight_q<=0;selector_q<=0;activation_q<=0;valid_q<=0;sum_q<=0;
        end else if(config_en) begin
          weight_q<=weights[r][c];selector_q<=selectors[r][c];
          activation_q<=0;valid_q<=0;sum_q<=0;
        end else begin
          activation_q<=activations[r][c];valid_q<=valid[r][c];sum_q<=out_bits;
        end
      end
    end
  end
  for(r=0;r<ROWS;r=r+1) begin: boundaries
    assign sums[r][0]=left_sums[r*32+:32];
    assign right_sums[r*32+:32]=sums[r][COLS];
    assign right_valid[r]=output_valid[r][COLS-1];
  end endgenerate
endmodule
