module tb;
reg clk=0,rst=0;reg [31:0] input_words=0;reg [15:0] slope=0;
reg [255:0] selectors=0;wire [2047:0] output_words;
reg [2047:0] expected;integer fd,count=0,rc;reg [2047:0] path;
lc_shared_frontend #(.ROWS(128),.MODE(1)) dut(.*);
initial begin
if(!$value$plusargs("vectors=%s",path))$fatal(1,"vectors");
fd=$fopen(path,"r");if(!fd)$fatal(1,"open");
while(!$feof(fd))begin
rc=$fscanf(fd,"%h %h %h %h %h\n",rst,input_words,slope,selectors,expected);
if(rc==5)begin
#5;clk=1;#1;if(output_words!==expected)$fatal(1,"mismatch cycle %d observed=%h expected=%h",count,output_words,expected);
#4;clk=0;count=count+1;
end end
$display("PASS cycles=%0d outputs=%0d",count,count*128);$finish;
end endmodule
