`timescale 1ns/1ps
module tb;
  parameter integer ALPHA=2;
  localparam integer S=(ALPHA>1 ? $clog2(ALPHA) : 1);
  reg clk=0,rst=1;
  always #5 clk=~clk;
  reg [ALPHA*16-1:0] input_words=0;
  reg [S-1:0] selector=0;
  reg [15:0] weight_word=0;
  reg [31:0] partial_sum=0;
  wire [31:0] result;
  fp16_fma_pe #(.ALPHA(ALPHA)) dut(.*);
  reg [ALPHA*16-1:0] next_words;
  integer next_selector;
  reg [15:0] next_weight;
  reg [31:0] next_sum,expected;
  integer file_id,scan,n=0;
  reg [2047:0] filename;
  initial begin
    if(!$value$plusargs("vectors=%s",filename)) $fatal(1,"Missing vectors");
    file_id=$fopen(filename,"r");
    if(file_id==0) $fatal(1,"Cannot open vectors");
    repeat(2) @(posedge clk);
    while(!$feof(file_id)) begin
      scan=$fscanf(file_id,"%h %d %h %h %h\n",next_words,next_selector,next_weight,next_sum,expected);
      if(scan==5) begin
        @(negedge clk);
        rst=0;input_words=next_words;selector=S'(next_selector);weight_word=next_weight;partial_sum=next_sum;
        @(posedge clk);@(posedge clk);#1;
        if(result!==expected) $fatal(1,"Mismatch n=%0d got=%h expected=%h",n,result,expected);
        n=n+1;
      end
    end
    $fclose(file_id);
    $display("PASS alpha=%0d vectors=%0d",ALPHA,n);
    $finish;
  end
endmodule
