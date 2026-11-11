`timescale 1ns/1ps
module tb;
  parameter integer ALPHA=2,ROWS=8,COLS=4;
  localparam integer S=(ALPHA>1 ? $clog2(ALPHA) : 1);
  reg clk=0,rst=1,config_en=0;
  always #5 clk=~clk;
  reg [COLS*16-1:0] config_weights=0;
  reg [COLS*S-1:0] config_selectors=0;
  reg [COLS-1:0] bottom_valid=0;
  reg [COLS*ALPHA*16-1:0] bottom_words=0;
  reg [ROWS*32-1:0] left_sums=0;
  wire [ROWS-1:0] right_valid;
  wire [ROWS*32-1:0] right_sums;
  wire [COLS-1:0] top_valid;
  wire [COLS*ALPHA*16-1:0] top_words;
  fp16_ws_tile dut(.*);
  reg [ROWS-1:0] expected_rv;
  reg [ROWS*32-1:0] expected_sums;
  reg [COLS-1:0] expected_tv;
  reg [COLS*ALPHA*16-1:0] expected_top;
  integer fd,scan,n=0,outputs=0,forwarded=0,j;
  reg [2047:0] filename;
  initial begin
    if(!$value$plusargs("vectors=%s",filename)) $fatal(1,"Missing vectors");
    fd=$fopen(filename,"r");if(fd==0) $fatal(1,"Cannot open vectors");
    while(!$feof(fd)) begin
      @(negedge clk);
      scan=$fscanf(fd,"%h %h %h %h %h %h %h %h %h %h %h\n",rst,config_en,config_weights,config_selectors,bottom_valid,bottom_words,left_sums,expected_rv,expected_sums,expected_tv,expected_top);
      if(scan==11) begin
        @(posedge clk);#1;
        $display("cycle=%0d rst=%b cfg=%b bv=%h got=%b exp=%b",n,rst,config_en,bottom_valid,right_valid[0],expected_rv[0]);
        if(right_valid[0]!==expected_rv[0]) $fatal(1,"Cone mismatch");
        n=n+1;
      end
    end
    $fclose(fd);$display("PASS alpha=%0d cycles=%0d outputs=%0d forwarded=%0d",ALPHA,n,outputs,forwarded);$finish;
  end
endmodule
