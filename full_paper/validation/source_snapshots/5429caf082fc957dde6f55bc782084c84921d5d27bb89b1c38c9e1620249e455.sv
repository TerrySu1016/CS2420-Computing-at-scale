`timescale 1ns/1ps
module tb;
  parameter integer ALPHA=2,ROWS=8,COLS=4,CLUSTER=4;
  localparam integer S=(ALPHA>1 ? $clog2(ALPHA) : 1);
  reg clk=0,rst=1,config_en=0;
  always #5 clk=~clk;
  reg [COLS*16-1:0] config_weights=0;
  reg [COLS*S-1:0] config_selectors=0;
  reg [COLS-1:0] bottom_valid=0;
  reg [COLS*ALPHA*16-1:0] bottom_words=0;
  reg [ROWS*32-1:0] left_sums=0;
  reg next_rst,next_config_en;
  reg [COLS*16-1:0] next_weights;
  reg [COLS*S-1:0] next_selectors;
  reg [COLS-1:0] next_valid;
  reg [COLS*ALPHA*16-1:0] next_words;
  reg [ROWS*32-1:0] next_sums;
  wire [ROWS-1:0] right_valid;
  wire [ROWS*32-1:0] right_sums;
  wire [COLS-1:0] top_valid;
  wire [COLS*ALPHA*16-1:0] top_words;
  fp16_row_broadcast_tile #(.ALPHA(ALPHA),.ROWS(ROWS),.COLS(COLS),.CLUSTER(CLUSTER)) dut(.*);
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
      scan=$fscanf(fd,"%h %h %h %h %h %h %h %h %h %h %h\n",next_rst,next_config_en,next_weights,next_selectors,next_valid,next_words,next_sums,expected_rv,expected_sums,expected_tv,expected_top);
      if(scan==11) begin
        rst=next_rst;config_en=next_config_en;
        config_weights=next_weights;config_selectors=next_selectors;
        bottom_valid=next_valid;bottom_words=next_words;left_sums=next_sums;
        @(posedge clk);#1;
        if(right_valid!==expected_rv || top_valid!==expected_tv) $fatal(1,"Valid mismatch cycle=%0d right=%h/%h top=%h/%h",n,right_valid,expected_rv,top_valid,expected_tv);
        for(j=0;j<ROWS;j=j+1) if(expected_rv[j]) begin
          if(right_sums[j*32+:32]!==expected_sums[j*32+:32]) $fatal(1,"FMA mismatch cycle=%0d row=%0d got=%h expected=%h",n,j,right_sums[j*32+:32],expected_sums[j*32+:32]);
          outputs=outputs+1;
        end
        for(j=0;j<COLS;j=j+1) if(expected_tv[j]) begin
          if(top_words[j*ALPHA*16+:ALPHA*16]!==expected_top[j*ALPHA*16+:ALPHA*16]) $fatal(1,"Forwarding mismatch cycle=%0d col=%0d",n,j);
          forwarded=forwarded+ALPHA;
        end
        n=n+1;
      end
    end
    $fclose(fd);$display("PASS alpha=%0d cycles=%0d outputs=%0d forwarded=%0d",ALPHA,n,outputs,forwarded);$finish;
  end
endmodule
