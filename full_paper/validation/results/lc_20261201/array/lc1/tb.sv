module tb;
reg clk=0,rst=1,config_en=0;
reg [191:0] config_weights=0;reg [23:0] config_selectors=0;
reg [11:0] raw_valid=0;reg [383:0] raw_words=0;reg [191:0] slopes=0;
reg [127:0] input_sums=0;wire [3:0] right_valid;wire [127:0] right_sums;
reg [3:0] expected_rv;reg [127:0] expected_sums;
reg next_rst,next_config;reg [191:0] next_weights,next_slopes;
reg [23:0] next_selectors;reg [11:0] next_valid;reg [383:0] next_words;
reg [127:0] next_sums;
integer fd,rc,cycles=0,outputs=0,j;reg [2047:0] path;
lc_systolic_tile #(.LC(1)) dut(.*);
initial begin
if(!$value$plusargs("vectors=%s",path))$fatal(1,"vectors");fd=$fopen(path,"r");if(!fd)$fatal(1,"open");
while(!$feof(fd))begin
rc=$fscanf(fd,"%h %h %h %h %h %h %h %h %h %h\n",next_rst,next_config,next_weights,next_selectors,next_valid,next_words,next_slopes,next_sums,expected_rv,expected_sums);
if(rc==10)begin
rst=next_rst;config_en=next_config;config_weights=next_weights;config_selectors=next_selectors;
raw_valid=next_valid;raw_words=next_words;slopes=next_slopes;input_sums=next_sums;
#5;clk=1;#1;
if(right_valid!==expected_rv)$fatal(1,"valid cycle=%0d got=%h expected=%h",cycles,right_valid,expected_rv);
for(j=0;j<4;j=j+1)if(expected_rv[j])begin
if(right_sums[j*32+:32]!==expected_sums[j*32+:32])$fatal(1,"FMA cycle=%0d row=%0d got=%h expected=%h",cycles,j,right_sums[j*32+:32],expected_sums[j*32+:32]);
outputs=outputs+1;end
#4;clk=0;cycles=cycles+1;
end end
$display("PASS lc=1 cycles=%0d outputs=%0d",cycles,outputs);$finish;
end endmodule
