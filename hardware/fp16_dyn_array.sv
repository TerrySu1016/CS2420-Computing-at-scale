// Connected weight-stationary systolic array built from dynamic column-combining cells.
//
// Same dataflow and arithmetic as the team's fp16_ws_tile.sv (rows = output channels, columns =
// input lines, activations move up one row per clock, FP32 partial sums move right one column per
// clock, unmodified Berkeley HardFloat FP16xFP16+FP32 fused multiply-add in every cell), with the
// dynamic-CC changes:
//   * each column is one array line serving a GROUP of ALPHA input channels;
//   * an edge_select at the bottom of each column picks the active input of the group on every
//     token and sends ONE FP16 word plus a log2(ALPHA)-bit tag up the column;
//   * each cell stores ALPHA weights and uses the tag to pick the matching one.
// ALPHA=1 gives the ordinary dense array (no selector, one weight per cell) for comparison.
// Weights load through one 16-bit shift chain per column (ROWS*ALPHA clocks), so a dynamic tile
// takes ALPHA times longer to fill than a dense tile with the same weight bandwidth.
module fp16_dyn_array #(
  parameter integer ALPHA=4, ROWS=16, COLS=16, RULE=1,
  parameter integer S=(ALPHA>1 ? $clog2(ALPHA) : 1)
)(
  input wire clk, rst, load_en,
  input wire [COLS*16-1:0] load_words,
  input wire [COLS*ALPHA*16-1:0] bottom_x,
  input wire [ROWS*32-1:0] left_sums,
  output wire [ROWS*32-1:0] right_sums
);
  // Flat packed buses (Verilator 5.020 mis-evaluated the equivalent unpacked 2-D wire arrays).
  // Index helpers: node (r,c) of the vertical links, (r,c) of the horizontal sum links.
  wire [(ROWS+1)*COLS*16-1:0] acts_f;
  wire [(ROWS+1)*COLS*S-1:0] tags_f;
  wire [(ROWS+1)*COLS*16-1:0] chain_f;    // weight shift chain between rows
  wire [ROWS*(COLS+1)*32-1:0] sums_f;
  genvar r,c;
  generate for(c=0;c<COLS;c=c+1) begin: columns
    if(ALPHA>1) begin: edge_logic
      edge_select #(.ALPHA(ALPHA),.RULE(RULE)) sel(.clk(clk),.rst(rst|load_en),
        .x_words(bottom_x[c*ALPHA*16+:ALPHA*16]),.scale_words({ALPHA*16{1'b0}}),
        .out_word(acts_f[((0)*COLS+c)*16+:16]),.out_tag(tags_f[((0)*COLS+c)*S+:S]));
    end else begin: no_edge
      assign acts_f[((0)*COLS+c)*16+:16]=bottom_x[c*16+:16];
      assign tags_f[((0)*COLS+c)*S+:S]=0;
    end
    assign chain_f[((0)*COLS+c)*16+:16]=load_words[c*16+:16];
    for(r=0;r<ROWS;r=r+1) begin: rows
      reg [ALPHA*16-1:0] wq;
      reg [15:0] act_q;
      reg [S-1:0] tag_q;
      reg [31:0] sum_q;
      assign chain_f[((r+1)*COLS+c)*16+:16]=wq[ALPHA*16-1-:16];
      assign acts_f[((r+1)*COLS+c)*16+:16]=act_q;
      assign tags_f[((r+1)*COLS+c)*S+:S]=tag_q;
      assign sums_f[(r*(COLS+1)+(c+1))*32+:32]=sum_q;
      wire [15:0] w_sel;
      wire [ALPHA*16-1:0] wq_shift;
      if(ALPHA==1) begin: one
        assign w_sel=wq[15:0];
        assign wq_shift=chain_f[((r)*COLS+c)*16+:16];
      end else begin: many
        assign w_sel=wq[tags_f[((r)*COLS+c)*S+:S]*16+:16];
        assign wq_shift={wq[(ALPHA-1)*16-1:0],chain_f[((r)*COLS+c)*16+:16]};
      end
      wire [16:0] x16_rec,w16_rec;
      wire [32:0] x32_rec,w32_rec,sum_rec,out_rec;
      wire [31:0] out_bits;
      wire [4:0] x_flags,w_flags,fma_flags;
      fNToRecFN #(5,11) cvt_x(acts_f[((r)*COLS+c)*16+:16],x16_rec);
      fNToRecFN #(5,11) cvt_w(w_sel,w16_rec);
      recFNToRecFN #(5,11,8,24) widen_x(1'b1,x16_rec,3'b000,x32_rec,x_flags);
      recFNToRecFN #(5,11,8,24) widen_w(1'b1,w16_rec,3'b000,w32_rec,w_flags);
      fNToRecFN #(8,24) cvt_sum(sums_f[(r*(COLS+1)+(c))*32+:32],sum_rec);
      mulAddRecFN #(8,24) fma(1'b1,2'b00,x32_rec,w32_rec,sum_rec,3'b000,out_rec,fma_flags);
      recFNToFN #(8,24) cvt_out(out_rec,out_bits);
      always @(posedge clk) begin
        if(rst) begin
          wq<=0;act_q<=0;tag_q<=0;sum_q<=0;
        end else if(load_en) begin
          wq<=wq_shift;
          act_q<=0;tag_q<=0;sum_q<=0;
        end else begin
          act_q<=acts_f[((r)*COLS+c)*16+:16];tag_q<=tags_f[((r)*COLS+c)*S+:S];sum_q<=out_bits;
        end
      end
    end
  end
  for(r=0;r<ROWS;r=r+1) begin: boundaries
    assign sums_f[(r*(COLS+1)+(0))*32+:32]=left_sums[r*32+:32];
    assign right_sums[r*32+:32]=sums_f[(r*(COLS+1)+(COLS))*32+:32];
  end endgenerate
endmodule
