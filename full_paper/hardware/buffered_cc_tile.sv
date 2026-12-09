// Integrated finite-workload macro: one indexed source word per accepted clock,
// local activation banks, read scheduler, candidate feeder, PE array and psums.
// The upstream source memory itself is outside the macro.
module buffered_cc_tile #(
  parameter integer CC=0, ROWS=4, COLS=12, DEPTH=32,
  parameter integer BANKS=16, AW=$clog2(DEPTH), TW=$clog2(DEPTH+1),
  parameter integer BW=$clog2(BANKS), COUNTW=$clog2(2*DEPTH+ROWS+COLS+4)
)(
  input wire clk,rst,config_en,
  input wire [COLS*16-1:0] config_weights,
  input wire [COLS-1:0] config_selectors,
  input wire map_we,
  input wire [BW-1:0] map_bank,
  input wire [15:0] map_index,
  input wire fill_start,
  input wire [TW-1:0] token_count,
  input wire source_valid,
  input wire [15:0] source_data,
  output wire source_request,
  output wire [15:0] source_index,
  output wire [AW-1:0] source_token,
  output reg fill_busy,
  input wire psum_we,
  input wire [AW-1:0] psum_token,
  input wire [ROWS*32-1:0] psum_values,
  input wire run_start,slow_mode,
  output reg run_busy,
  output reg done,
  output wire [ROWS-1:0] right_valid,
  output wire [ROWS*32-1:0] right_sums,
  input wire [AW-1:0] probe_token,
  output wire [ROWS*32-1:0] probe_sums,
  output wire [COLS-1:0] top_valid,
  output wire [COLS*(CC?2:1)*16-1:0] top_words
);
  localparam integer USED=CC?BANKS:COLS;
  reg [15:0] index_map[0:BANKS-1];
  reg [15:0] activations[0:BANKS-1][0:DEPTH-1];
  reg [31:0] partials[0:ROWS-1][0:DEPTH-1];
  reg [BW-1:0] fill_bank;
  reg [AW-1:0] fill_token;
  reg [TW-1:0] fill_count,run_count;
  reg slow_q;
  reg [COUNTW-1:0] cycle_q;
  reg [15:0] read_words[0:BANKS-1];
  reg [BANKS-1:0] read_valid;
  reg [ROWS*32-1:0] left_sums;
  reg [AW-1:0] output_token[0:ROWS-1];
  wire [COLS-1:0] bottom_valid;
  wire [COLS*(CC?2:1)*16-1:0] bottom_words;
  assign source_request=fill_busy;
  assign source_index=index_map[fill_bank];
  assign source_token=fill_token;
  integer b,r,t,age,tok,offset;
  always @(posedge clk) begin
    if(rst) begin
      fill_busy<=0;fill_bank<=0;fill_token<=0;fill_count<=0;
      run_busy<=0;run_count<=0;slow_q<=0;cycle_q<=0;done<=0;
      read_valid<=0;left_sums<=0;
      for(b=0;b<BANKS;b=b+1) begin
        index_map[b]<=0;read_words[b]<=0;
        // Activation contents are loaded explicitly; no bulk reset is needed.
      end
      for(r=0;r<ROWS;r=r+1) begin
        output_token[r]<=0;
        for(t=0;t<DEPTH;t=t+1) partials[r][t]<=0;
      end
    end else begin
      done<=0;read_valid<=0;left_sums<=0;
      if(map_we) index_map[map_bank]<=map_index;
      if(psum_we) for(r=0;r<ROWS;r=r+1) partials[r][psum_token]<=psum_values[r*32+:32];
      if(fill_start) begin fill_busy<=1;fill_bank<=0;fill_token<=0;fill_count<=token_count;end
      if(fill_busy && source_valid) begin
        activations[fill_bank][fill_token]<=source_data;
        if(fill_bank==USED-1) begin
          fill_bank<=0;
          if(fill_token==fill_count-1) fill_busy<=0;
          else fill_token<=fill_token+1'b1;
        end else fill_bank<=fill_bank+1'b1;
      end
      if(run_start) begin
        run_busy<=1;cycle_q<=0;run_count<=token_count;slow_q<=slow_mode;
        for(r=0;r<ROWS;r=r+1) output_token[r]<=0;
      end
      if(run_busy) begin
        for(b=0;b<USED;b=b+1) begin
          offset=CC?(b/4)*3:b;
          age=$signed({1'b0,cycle_q})-offset;
          tok=slow_q?(age>>>1):age;
          if(age>=0 && (!slow_q || (age%2==0)) && tok<run_count) begin
            read_words[b]<=activations[b][tok];read_valid[b]<=1;
          end
        end
        for(r=0;r<ROWS;r=r+1) begin
          age=$signed({1'b0,cycle_q})-r;
          tok=slow_q?(age>>>1):age;
          if(age>=0 && (!slow_q || (age%2==0)) && tok<run_count)
            left_sums[r*32+:32]<=partials[r][tok];
        end
        // Includes synchronous buffer read and final partial-sum writeback.
        if(cycle_q==((run_count-1)*(slow_q?2:1)+ROWS+COLS)) begin
          run_busy<=0;done<=1;
        end else cycle_q<=cycle_q+1'b1;
      end
      for(r=0;r<ROWS;r=r+1) if(right_valid[r]) begin
        partials[r][output_token[r]]<=right_sums[r*32+:32];
        output_token[r]<=output_token[r]+1'b1;
      end
    end
  end
  genvar g;
  generate
    if(CC) begin: packed_path
      wire [BANKS*16-1:0] words;
      wire [COLS/3-1:0] valid;
      for(g=0;g<BANKS;g=g+1) assign words[g*16+:16]=read_words[g];
      for(g=0;g<COLS/3;g=g+1) assign valid[g]=&read_valid[g*4+:4];
      shared_candidate_feeder #(.Q(4),.COLS(COLS)) feed(
        .clk(clk),.rst(rst),.config_en(config_en),.group_valid(valid),.group_words(words),
        .bottom_valid(bottom_valid),.bottom_words(bottom_words));
    end else begin: direct
      for(g=0;g<COLS;g=g+1) begin
        assign bottom_valid[g]=read_valid[g];
        assign bottom_words[g*16+:16]=read_words[g];
      end
    end
    for(g=0;g<ROWS;g=g+1) assign probe_sums[g*32+:32]=partials[g][probe_token];
  endgenerate
  fp16_ws_tile #(.ALPHA(CC?2:1),.ROWS(ROWS),.COLS(COLS)) array(
    .clk(clk),.rst(rst),.config_en(config_en),.config_weights(config_weights),
    .config_selectors(config_selectors),.bottom_valid(bottom_valid),.bottom_words(bottom_words),
    .left_sums(left_sums),.right_valid(right_valid),.right_sums(right_sums),
    .top_valid(top_valid),.top_words(top_words));
endmodule
