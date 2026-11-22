// Array-edge selector for dynamic column combining: one instance per array line (input row),
// shared by every column of that line. Each cycle it receives the ALPHA activations of its group
// and forwards ONE (value, tag) pair:
//   RULE=0 (exact rule used in the experiments): among nonzero inputs keep the largest |x_i|*s_i,
//          where s_i = ||W[:,i]|| is a static FP16 per-input scale (HardFloat FP16 multiply, RNE).
//   RULE=1 (cheap rule): among nonzero inputs keep the largest |x_i| (pure magnitude compare).
// Ties go to the lower index. If no input is nonzero the output word is 0 (idle line).
module edge_select #(
  parameter integer ALPHA=4,
  parameter integer RULE=0,
  parameter integer S=(ALPHA>1 ? $clog2(ALPHA) : 1)
)(
  input wire clk,
  input wire rst,
  input wire [ALPHA*16-1:0] x_words,
  input wire [ALPHA*16-1:0] scale_words,
  output reg [15:0] out_word,
  output reg [S-1:0] out_tag
);
  reg [ALPHA*16-1:0] x_q;
  reg [ALPHA*16-1:0] s_q;
  always @(posedge clk) begin
    if(rst) begin x_q<=0; s_q<=0; end
    else begin x_q<=x_words; s_q<=(RULE==0 ? scale_words : {ALPHA*16{1'b0}}); end
  end
  wire [15:0] key [0:ALPHA-1];
  genvar i;
  generate for(i=0;i<ALPHA;i=i+1) begin: g
    wire [15:0] xi = x_q[i*16+:16];
    wire active = |xi[14:0];
    if(RULE==0) begin: score
      wire [16:0] x_rec, s_rec, p_rec;
      wire [15:0] p_bits;
      wire [4:0] p_flags;
      fNToRecFN #(5,11) cx({1'b0, xi[14:0]}, x_rec);
      fNToRecFN #(5,11) cs(s_q[i*16+:16], s_rec);
      mulRecFN #(5,11) mul(1'b1, x_rec, s_rec, 3'b000, p_rec, p_flags);
      recFNToFN #(5,11) cp(p_rec, p_bits);
      assign key[i] = {active, p_bits[14:0]};
    end else begin: mag
      assign key[i] = {active, xi[14:0]};
    end
  end endgenerate
  reg [S-1:0] best;
  reg [15:0] best_key;
  integer k;
  always @* begin
    best = 0; best_key = key[0];
    for(k=1;k<ALPHA;k=k+1) if(key[k] > best_key) begin best = k[S-1:0]; best_key = key[k]; end
  end
  always @(posedge clk) begin
    if(rst) begin out_word<=0; out_tag<=0; end
    else begin out_word <= best_key[15] ? x_q[best*16+:16] : 16'h0000; out_tag <= best; end
  end
endmodule
