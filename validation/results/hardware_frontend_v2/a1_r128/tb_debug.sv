module tb;
  parameter integer ALPHA=2,ROWS=16,W=16,S=(ALPHA>1?$clog2(ALPHA):1);
  reg clk=0,rst=1;
  reg [ALPHA*W-1:0] input_words=0;
  reg [ROWS*S-1:0] selectors=0;
  reg [ROWS-1:0] row_enable=0;
  wire [ROWS*W-1:0] output_words;
  reg [ALPHA*W-1:0] previous_input=0;
  reg [ROWS*S-1:0] previous_select=0;
  reg [ROWS-1:0] previous_enable=0;
  reg [ROWS*W-1:0] expected=0;
  integer i,j,index,seed=20261109;
  cc_frontend dut(.*);
  always #5 clk=~clk;
  initial begin
    for(i=0;i<4;i=i+1)begin
      @(negedge clk);
      $display("cycle %0d time %0t",i,$time);
      rst=(i<2 || i%47==0);
      for(j=0;j<ALPHA;j=j+1)input_words[j*W+:W]=$random(seed);
      for(j=0;j<ROWS;j=j+1)begin
        selectors[j*S+:S]=(i+j)%ALPHA;
        row_enable[j]=$random(seed);
      end
      @(posedge clk);
      if(rst)expected=0;
      else for(j=0;j<ROWS;j=j+1)if(previous_enable[j])begin
        index=(ALPHA==1?0:previous_select[j*S+:S]);
        expected[j*W+:W]=previous_input[index*W+:W];
      end
      if(rst)begin previous_input=0;previous_select=0;previous_enable=0;end
      else begin previous_input=input_words;previous_select=selectors;previous_enable=row_enable;end
      #1;
      if(output_words!==expected)begin
        $display("FAIL alpha=%0d rows=%0d cycle=%0d",ALPHA,ROWS,i);$fatal(1);
      end
    end
    $display("PASS alpha=%0d rows=%0d cycles=300",ALPHA,ROWS);$finish;
  end
endmodule
