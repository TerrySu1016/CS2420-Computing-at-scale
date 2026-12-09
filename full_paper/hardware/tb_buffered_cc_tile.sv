`timescale 1ns/1ps
module tb;
  parameter integer CC=0,ROWS=4,COLS=12,DEPTH=32,BANKS=16;
  localparam AW=$clog2(DEPTH),TW=$clog2(DEPTH+1),BW=$clog2(BANKS),USED=CC?BANKS:COLS;
  reg clk=0,rst=0,config_en=0,map_we=0,fill_start=0,source_valid=0;
  reg psum_we=0,run_start=0,slow_mode=0;
  reg [COLS*16-1:0] config_weights=0;
  reg [COLS-1:0] config_selectors=0;
  reg [BW-1:0] map_bank=0;
  reg [15:0] map_index=0,source_data=0;
  reg [TW-1:0] token_count=0;
  reg [AW-1:0] psum_token=0,probe_token=0;
  reg [ROWS*32-1:0] psum_values=0;
  wire source_request,fill_busy,run_busy,done;
  wire [15:0] source_index;
  wire [AW-1:0] source_token;
  wire [ROWS-1:0] right_valid;
  wire [ROWS*32-1:0] right_sums,probe_sums;
  wire [COLS-1:0] top_valid;
  wire [COLS*(CC?2:1)*16-1:0] top_words;
  buffered_cc_tile #(.CC(CC)) dut(.*);
  reg [15:0] maps[0:BANKS-1],xs[0:DEPTH-1][0:BANKS-1];
  reg [COLS*16-1:0] weights[0:ROWS-1];
  reg [COLS-1:0] selections[0:ROWS-1];
  reg [ROWS*32-1:0] expected[0:DEPTH-1],initial_sums[0:DEPTH-1];
  reg [ROWS-1:0] ev;
  reg [ROWS*32-1:0] temp128;
  reg [COLS*16-1:0] temp_weights;
  reg [COLS-1:0] temp_selectors;
  reg [15:0] temp16;
  integer fd,scan,id,n,ii,stall,tiles,tile,t,b,r,j,attempt,age,token;
  integer run_age,cycles,outputs=0,stored=0,cases=0,total_cycles=0;
  integer counts[0:7]; // initial, map, weights, fill-start, source, stall, run, final-output
  reg monitoring=0;
  reg [2047:0] filename;
  task tick(input integer kind);
    begin
      #5;clk=1;#1;
      if(kind>=0) begin counts[kind]=counts[kind]+1;cycles=cycles+1;end
      ev=0;
      if(monitoring) begin
        for(j=0;j<ROWS;j=j+1) begin
          age=run_age-(COLS+1+j);
          if(age>=0 && age%ii==0 && age/ii<n) begin
            token=age/ii;ev[j]=1;
            if(right_sums[j*32+:32]!==expected[token][j*32+:32])
              $fatal(1,"FMA case=%0d tile=%0d age=%0d row=%0d token=%0d got=%h expected=%h",id,tile,run_age,j,token,right_sums[j*32+:32],expected[token][j*32+:32]);
            outputs=outputs+1;
          end
        end
        run_age=run_age+1;
      end
      if(right_valid!==ev) $fatal(1,"VALID case=%0d tile=%0d age=%0d got=%h expected=%h",id,tile,run_age-1,right_valid,ev);
      #4;clk=0;
    end
  endtask
  initial begin
    if(!$value$plusargs("vectors=%s",filename)) $fatal(1,"Missing vectors");
    fd=$fopen(filename,"r");if(fd==0) $fatal(1,"Cannot open vectors");
    while(!$feof(fd)) begin
      scan=$fscanf(fd,"%d %d %d %d %d\n",id,n,ii,stall,tiles);
      if(scan==5) begin
        cycles=0;for(j=0;j<8;j=j+1) counts[j]=0;
        rst=1;monitoring=0;tick(-1);rst=0;
        token_count=n;slow_mode=(ii==2);attempt=0;
        for(t=0;t<n;t=t+1) begin
          scan=$fscanf(fd,"%h\n",temp128);if(scan!=1) $fatal(1,"Initial parse");
          initial_sums[t]=temp128;
          psum_we=1;psum_token=t;psum_values=temp128;tick(0);psum_we=0;
        end
        for(tile=0;tile<tiles;tile=tile+1) begin
          for(b=0;b<USED;b=b+1) begin
            scan=$fscanf(fd,"%h\n",temp16);if(scan!=1) $fatal(1,"Map parse");maps[b]=temp16;
          end
          for(r=0;r<ROWS;r=r+1) begin
            scan=$fscanf(fd,"%h %h\n",temp_weights,temp_selectors);
            if(scan!=2) $fatal(1,"Weight parse");weights[r]=temp_weights;selections[r]=temp_selectors;
          end
          for(t=0;t<n;t=t+1) for(b=0;b<USED;b=b+1) begin
            scan=$fscanf(fd,"%h\n",temp16);if(scan!=1) $fatal(1,"Source parse");xs[t][b]=temp16;
          end
          for(t=0;t<n;t=t+1) begin
            scan=$fscanf(fd,"%h\n",temp128);if(scan!=1) $fatal(1,"Expected parse");expected[t]=temp128;
          end
          for(b=0;b<USED;b=b+1) begin
            map_we=1;map_bank=b;map_index=maps[b];tick(1);map_we=0;
          end
          for(r=ROWS-1;r>=0;r=r-1) begin
            config_en=1;config_weights=weights[r];config_selectors=selections[r];tick(2);
          end
          config_en=0;fill_start=1;tick(3);fill_start=0;
          for(t=0;t<n;t=t+1) for(b=0;b<USED;b=b+1) begin
            if(stall && attempt%4==3) begin source_valid=0;tick(5);attempt=attempt+1;end
            #1;
            if(!source_request || source_index!==maps[b] || source_token!==t[AW-1:0])
              $fatal(1,"REQUEST case=%0d tile=%0d token=%0d bank=%0d",id,tile,t,b);
            source_valid=1;source_data=xs[t][b];tick(4);attempt=attempt+1;
          end
          source_valid=0;
          if(fill_busy) $fatal(1,"Fill not complete");
          run_age=0;monitoring=1;run_start=1;tick(6);run_start=0;
          while(!done) begin
            if(run_age>200) $fatal(1,"Run timeout");tick(6);
          end
          monitoring=0;
          if(run_busy || run_age!=((n-1)*ii+ROWS+COLS+2)) $fatal(1,"Cycle accounting age=%0d",run_age);
          // Combinational debug-port verification does not advance the clock.
          for(t=0;t<n;t=t+1) begin
            probe_token=t;#1;
            if(probe_sums!==expected[t]) $fatal(1,"STORAGE case=%0d tile=%0d token=%0d got=%h expected=%h",id,tile,t,probe_sums,expected[t]);
            stored=stored+ROWS;
          end
        end
        // Count a four-word-wide final result transfer, one token per clock.
        for(t=0;t<n;t=t+1) begin probe_token=t;tick(7);end
        $display("CASE %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d",id,cycles,counts[0],counts[1],counts[2],counts[3],counts[4],counts[5],counts[6],counts[7]);
        total_cycles=total_cycles+cycles;cases=cases+1;
      end else if(scan!=-1) $fatal(1,"Header parse scan=%0d",scan);
    end
    $fclose(fd);
    $display("PASS cc=%0d cases=%0d cycles=%0d outputs=%0d stored=%0d",CC,cases,total_cycles,outputs,stored);$finish;
  end
endmodule
