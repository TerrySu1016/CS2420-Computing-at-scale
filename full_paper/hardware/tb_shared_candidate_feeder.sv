`timescale 1ns/1ps
module tb;
  parameter integer Q=4, ROWS=8, COLS=8;
  localparam integer GROUPS=COLS/(Q-1);
  reg clk=0,rst=1,config_en=0;
  always #5 clk=~clk;
  reg [COLS*16-1:0] config_weights=0;
  reg [COLS-1:0] config_selectors=0;
  reg [GROUPS-1:0] group_valid=0;
  reg [GROUPS*Q*16-1:0] group_words=0;
  wire [COLS-1:0] bottom_valid,top_valid;
  wire [COLS*32-1:0] bottom_words,top_words;
  reg [ROWS*32-1:0] left_sums=0;
  wire [ROWS-1:0] right_valid;
  wire [ROWS*32-1:0] right_sums;
  shared_candidate_feeder #(.Q(Q),.COLS(COLS)) feed(.*);
  fp16_ws_tile #(.ALPHA(2),.ROWS(ROWS),.COLS(COLS)) dut(.*);
  reg [COLS-1:0] expected_bv,expected_tv;
  reg [COLS*32-1:0] expected_bottom,expected_top;
  reg [ROWS-1:0] expected_rv;
  reg [ROWS*32-1:0] expected_sums;
  integer fd,scan,n=0,outputs=0,forwarded=0,candidate_words=0,external_words=0,j;
  reg [2047:0] filename;
  initial begin
    if(!$value$plusargs("vectors=%s",filename)) $fatal(1,"Missing vectors");
    fd=$fopen(filename,"r");if(fd==0) $fatal(1,"Cannot open vectors");
    while(!$feof(fd)) begin
      @(negedge clk);
      scan=$fscanf(fd,"%h %h %h %h %h %h %h %h %h %h %h %h %h\n",
        rst,config_en,config_weights,config_selectors,group_valid,group_words,
        expected_bv,expected_bottom,left_sums,expected_rv,expected_sums,expected_tv,expected_top);
      if(scan==13) begin
        #1;
        if(!rst && !config_en) begin
          if(bottom_valid!==expected_bv) $fatal(1,"Feeder valid mismatch cycle=%0d",n);
          for(j=0;j<COLS;j=j+1) if(expected_bv[j]) begin
            if(bottom_words[j*32+:32]!==expected_bottom[j*32+:32]) $fatal(1,"Feeder data mismatch cycle=%0d col=%0d",n,j);
            candidate_words=candidate_words+2;
          end
          for(j=0;j<GROUPS;j=j+1) if(group_valid[j]) external_words=external_words+Q;
        end
        @(posedge clk);#1;
        if(right_valid!==expected_rv || top_valid!==expected_tv) $fatal(1,"Tile valid mismatch cycle=%0d",n);
        for(j=0;j<ROWS;j=j+1) if(expected_rv[j]) begin
          if(right_sums[j*32+:32]!==expected_sums[j*32+:32]) $fatal(1,"FMA mismatch cycle=%0d row=%0d",n,j);
          outputs=outputs+1;
        end
        for(j=0;j<COLS;j=j+1) if(expected_tv[j]) begin
          if(top_words[j*32+:32]!==expected_top[j*32+:32]) $fatal(1,"Forward mismatch cycle=%0d col=%0d",n,j);
          forwarded=forwarded+2;
        end
        n=n+1;
      end
    end
    $fclose(fd);
    $display("PASS q=%0d cycles=%0d outputs=%0d forwarded=%0d candidates=%0d external=%0d",Q,n,outputs,forwarded,candidate_words,external_words);
    $finish;
  end
endmodule
