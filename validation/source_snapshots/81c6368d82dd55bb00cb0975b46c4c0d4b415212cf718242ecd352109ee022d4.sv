`timescale 1ns/1ps
module tb;
  parameter integer ALPHA=2;
  parameter integer ROWS=32;
  parameter integer K=1;
  localparam integer GROUPS=(ROWS+K-1)/K;
  localparam integer S=(ALPHA>1 ? $clog2(ALPHA) : 1);
  reg clk=0,rst=1;
  always #5 clk=~clk;
  reg [ALPHA*16-1:0] input_words=0,next_words;
  reg [GROUPS*S-1:0] selectors=0,next_selectors;
  reg [ROWS*16-1:0] weights=0,next_weights;
  reg [ROWS*32-1:0] partial_sums=0,next_sums,expected,previous_expected;
  wire [ROWS*32-1:0] results;
  fp16_shared_selection #(.ALPHA(ALPHA),.ROWS(ROWS),.K(K)) dut(.*);
  integer file_id,scan,n=0,checked=0;
  reg [2047:0] filename;
  initial begin
    if(!$value$plusargs("vectors=%s",filename)) $fatal(1,"Missing vectors");
    file_id=$fopen(filename,"r");
    if(file_id==0) $fatal(1,"Cannot open vectors");
    repeat(2) @(posedge clk);
    #1;
    if(results!==0) $fatal(1,"Reset output mismatch");
    while(!$feof(file_id)) begin
      scan=$fscanf(file_id,"%h %h %h %h %h\n",next_words,next_selectors,next_weights,next_sums,expected);
      if(scan==5) begin
        @(negedge clk);
        rst=0;input_words=next_words;selectors=next_selectors;weights=next_weights;partial_sums=next_sums;
        @(posedge clk);#1;
        if(n>0) begin
          if(results!==previous_expected) $fatal(1,"Pipeline mismatch cycle=%0d got=%h expected=%h",n-1,results,previous_expected);
          checked=checked+1;
        end
        previous_expected=expected;
        n=n+1;
      end
    end
    @(posedge clk);#1;
    if(results!==previous_expected) $fatal(1,"Final pipeline mismatch");
    checked=checked+1;
    if(checked!==n) $fatal(1,"Dropped output");
    @(negedge clk);rst=1;
    @(posedge clk);#1;
    if(results!==0) $fatal(1,"Final reset mismatch");
    $fclose(file_id);
    $display("PASS alpha=%0d rows=%0d cycles=%0d outputs=%0d",ALPHA,ROWS,n,n*ROWS);
    $finish;
  end
endmodule
