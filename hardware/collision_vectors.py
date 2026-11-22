"""Independent integer FP16 sum/difference and explicit survivor-list oracle."""
import itertools
import random
from hardware.fma_vectors import decode, rshift_rne


def add16(a_bits, b_bits, subtract=False):
    if subtract:
        b_bits ^= 0x8000
    a, b = decode(a_bits, 5, 10), decode(b_bits, 5, 10)
    if a[0] == 'nan' or b[0] == 'nan':
        return 0x7e00
    if a[0] == 'inf' and b[0] == 'inf' and a[1] != b[1]:
        return 0x7e00
    if a[0] == 'inf':
        return (a[1] << 15) | 0x7c00
    if b[0] == 'inf':
        return (b[1] << 15) | 0x7c00
    exponent = min(a[3], b[3])
    integer = ((-1 if a[1] else 1)*(a[2] << (a[3]-exponent))
               + (-1 if b[1] else 1)*(b[2] << (b[3]-exponent)))
    if integer == 0:
        return 0x8000 if a[2] == b[2] == 0 and a[1] == b[1] == 1 else 0
    sign, magnitude = int(integer < 0), abs(integer)
    leading = magnitude.bit_length()-1+exponent
    if leading < -14:
        return (sign << 15) | rshift_rne(magnitude, -24-exponent)
    mantissa = rshift_rne(magnitude, magnitude.bit_length()-11)
    if mantissa == 1 << 11:
        mantissa >>= 1
        leading += 1
    if leading > 15:
        return (sign << 15) | 0x7c00
    return (sign << 15) | ((leading+15) << 10) | (mantissa-1024)


def write_vectors(path, rows, mode, cycles=768):
    rng = random.Random(20261122+rows)
    edge = [0,0x8000,1,0x8001,0x03ff,0x0400,0x3c00,0xbc00,
            0x3c01,0x3555,0x7bff,0xfbff,0x7c00,0xfc00,0x7e00,0x7c01]
    pairs = list(itertools.combinations(range(4),2))
    pack = lambda values, width: sum(int(v) << (width*i) for i,v in enumerate(values))
    history, expected, lines = [], [0]*(rows*4), []
    for cycle in range(cycles):
        reset = cycle in (0,1,377,378)
        words = [rng.randrange(1 << 16) for _ in range(8)]
        if 2 <= cycle < 258:
            a,b = divmod(cycle-2,16)
            words = [v for p in range(4) for v in (edge[(a+p)%16],edge[(b+p)%16])]
        selectors, outputs, enables = [], [], [rng.randrange(2) for _ in range(rows*4)]
        for row in range(rows):
            if mode == 0:
                survivors = [pairs[(cycle+row+group)%6] for group in range(2)]
                encoded = [value for a,b in survivors for value in (a,b-1)]
                outputs.extend(words[4*g+i] for g, chosen in enumerate(survivors) for i in chosen)
                selectors.append(pack(encoded,2))
            else:
                codes = [(cycle+row+j)% (2 if mode==2 and j>=2 else 4) for j in range(4)]
                selectors.append(pack(codes,2) if mode==1 else codes[0]+(codes[1]<<2)+(codes[2]<<4)+(codes[3]<<5))
                for j, code in enumerate(codes):
                    a,b = words[2*j:2*j+2]
                    outputs.append(a if code==0 else b if code==1 else add16(a,b,code==3))
        if reset:
            expected = [0]*(rows*4)
            history = []
        elif len(history) >= 2:
            old_outputs, old_enable = history[-2]
            expected = [v if en else old for v,en,old in zip(old_outputs,old_enable,expected)]
        lines.append(f'{int(reset):x} {pack(words,16):032x} {pack(selectors,6 if mode==2 else 8):x} '
                     f'{pack(enables,1):x} {pack(expected,16):x}')
        history.append(([0]*(rows*4), [0]*(rows*4)) if reset else (outputs,enables))
    path.write_text('\n'.join(lines)+'\n')
    return len(lines)


def testbench(rows, mode, mapped=False):
    s = 6 if mode==2 else 8
    instance = 'collision_frontend dut(.*);' if mapped else f'collision_frontend #(.ROWS({rows}),.MODE({mode})) dut(.*);'
    return f'''module tb;
reg clk=0,rst=0;
reg [127:0] input_words=0;
reg [{rows*s-1}:0] selectors=0;
reg [{rows*4-1}:0] lane_enable=0;
wire [{rows*64-1}:0] output_words;
reg [{rows*64-1}:0] expected;
reg next_rst;
reg [127:0] next_words;
reg [{rows*s-1}:0] next_selectors;
reg [{rows*4-1}:0] next_enable;
integer fd,count=0,rc; reg [2047:0] path;
{instance}
initial begin
if(!$value$plusargs("vectors=%s",path))$fatal(1,"missing vectors");
fd=$fopen(path,"r"); if(!fd)$fatal(1,"open failed");
while(!$feof(fd))begin
rc=$fscanf(fd,"%h %h %h %h %h\\n",next_rst,next_words,next_selectors,next_enable,expected);
if(rc==5)begin
rst=next_rst; input_words=next_words; selectors=next_selectors; lane_enable=next_enable;
#5;clk=1;#1;if(output_words!==expected)$fatal(1,"mismatch cycle %d",count);
#4;clk=0;count=count+1;
end
end
$display("PASS cycles=%0d",count);$finish;
end
endmodule
'''
