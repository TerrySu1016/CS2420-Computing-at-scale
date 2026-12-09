// Common combinational arithmetic boundary for both integrated physical runs.
module buffered_fma_core(
  input wire [15:0] selected,weight_word,
  input wire [31:0] partial_sum,
  output wire [31:0] result
);
  wire [16:0] x16_rec,w16_rec;
  wire [32:0] x32_rec,w32_rec,sum_rec,out_rec;
  wire [4:0] x_flags,w_flags,fma_flags;
  fNToRecFN #(5,11) cvt_x(selected,x16_rec);
  fNToRecFN #(5,11) cvt_w(weight_word,w16_rec);
  recFNToRecFN #(5,11,8,24) widen_x(1'b1,x16_rec,3'b000,x32_rec,x_flags);
  recFNToRecFN #(5,11,8,24) widen_w(1'b1,w16_rec,3'b000,w32_rec,w_flags);
  fNToRecFN #(8,24) cvt_sum(partial_sum,sum_rec);
  mulAddRecFN #(8,24) fma(1'b1,2'b00,x32_rec,w32_rec,sum_rec,3'b000,out_rec,fma_flags);
  recFNToFN #(8,24) cvt_out(out_rec,result);
endmodule
