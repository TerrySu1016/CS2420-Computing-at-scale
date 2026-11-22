`timescale 1ns/1ps
module tb;
  parameter integer ALPHA=4;
  parameter integer RULE=0;
  localparam integer S=(ALPHA>1 ? $clog2(ALPHA) : 1);
  reg clk=0,rst=1;
  always #5 clk=~clk;
  reg [ALPHA*16-1:0] x_words=0, scale_words=0;
  wire [15:0] out_word;
  wire [S-1:0] out_tag;
  edge_select #(.ALPHA(ALPHA),.RULE(RULE)) dut(.*);
  reg [ALPHA*16-1:0] nx, ns;
  reg [15:0] ew;
  integer et;
  integer file_id,scan,n=0;
  reg [2047:0] filename;
  initial begin
    if(!$value$plusargs("vectors=%s",filename)) $fatal(1,"Missing vectors");
    file_id=$fopen(filename,"r");
    if(file_id==0) $fatal(1,"Cannot open vectors");
    repeat(2) @(posedge clk);
    while(!$feof(file_id)) begin
      scan=$fscanf(file_id,"%h %h %h %d\n",nx,ns,ew,et);
      if(scan==4) begin
        @(negedge clk);
        rst=0;x_words=nx;scale_words=ns;
        @(posedge clk);@(posedge clk);#1;
        if(out_word!==ew || (ew!==16'h0000 && out_tag!==S'(et)))
          $fatal(1,"Mismatch n=%0d got=%h/%0d expected=%h/%0d",n,out_word,out_tag,ew,et);
        n=n+1;
      end
    end
    $fclose(file_id);
    $display("PASS alpha=%0d rule=%0d vectors=%0d",ALPHA,RULE,n);
    $finish;
  end
endmodule
