module tb;
integer row;
function four_state(input integer value);
case(value) 0:four_state=1'b0;1:four_state=1'b1;2:four_state=1'bx;3:four_state=1'bz;endcase
endfunction
reg [1:0] in_0; wire [0:0] out_0;
reg [0:0] expected_0 [0:15];
AND2_X1 dut_0 (.A1(in_0[0]),.A2(in_0[1]),.ZN(out_0[0]));
reg [1:0] in_1; wire [0:0] out_1;
reg [0:0] expected_1 [0:15];
AND2_X2 dut_1 (.A1(in_1[0]),.A2(in_1[1]),.ZN(out_1[0]));
reg [1:0] in_2; wire [0:0] out_2;
reg [0:0] expected_2 [0:15];
AND2_X4 dut_2 (.A1(in_2[0]),.A2(in_2[1]),.ZN(out_2[0]));
reg [2:0] in_3; wire [0:0] out_3;
reg [0:0] expected_3 [0:63];
AND3_X1 dut_3 (.A1(in_3[0]),.A2(in_3[1]),.A3(in_3[2]),.ZN(out_3[0]));
reg [2:0] in_4; wire [0:0] out_4;
reg [0:0] expected_4 [0:63];
AND3_X2 dut_4 (.A1(in_4[0]),.A2(in_4[1]),.A3(in_4[2]),.ZN(out_4[0]));
reg [2:0] in_5; wire [0:0] out_5;
reg [0:0] expected_5 [0:63];
AND3_X4 dut_5 (.A1(in_5[0]),.A2(in_5[1]),.A3(in_5[2]),.ZN(out_5[0]));
reg [3:0] in_6; wire [0:0] out_6;
reg [0:0] expected_6 [0:255];
AND4_X1 dut_6 (.A1(in_6[0]),.A2(in_6[1]),.A3(in_6[2]),.A4(in_6[3]),.ZN(out_6[0]));
reg [3:0] in_7; wire [0:0] out_7;
reg [0:0] expected_7 [0:255];
AND4_X2 dut_7 (.A1(in_7[0]),.A2(in_7[1]),.A3(in_7[2]),.A4(in_7[3]),.ZN(out_7[0]));
reg [3:0] in_8; wire [0:0] out_8;
reg [0:0] expected_8 [0:255];
AND4_X4 dut_8 (.A1(in_8[0]),.A2(in_8[1]),.A3(in_8[2]),.A4(in_8[3]),.ZN(out_8[0]));
reg [3:0] in_10; wire [0:0] out_10;
reg [0:0] expected_10 [0:255];
AOI211_X1 dut_10 (.A(in_10[0]),.B(in_10[1]),.C1(in_10[2]),.C2(in_10[3]),.ZN(out_10[0]));
reg [3:0] in_11; wire [0:0] out_11;
reg [0:0] expected_11 [0:255];
AOI211_X2 dut_11 (.A(in_11[0]),.B(in_11[1]),.C1(in_11[2]),.C2(in_11[3]),.ZN(out_11[0]));
reg [3:0] in_12; wire [0:0] out_12;
reg [0:0] expected_12 [0:255];
AOI211_X4 dut_12 (.A(in_12[0]),.B(in_12[1]),.C1(in_12[2]),.C2(in_12[3]),.ZN(out_12[0]));
reg [2:0] in_13; wire [0:0] out_13;
reg [0:0] expected_13 [0:63];
AOI21_X1 dut_13 (.A(in_13[0]),.B1(in_13[1]),.B2(in_13[2]),.ZN(out_13[0]));
reg [2:0] in_14; wire [0:0] out_14;
reg [0:0] expected_14 [0:63];
AOI21_X2 dut_14 (.A(in_14[0]),.B1(in_14[1]),.B2(in_14[2]),.ZN(out_14[0]));
reg [2:0] in_15; wire [0:0] out_15;
reg [0:0] expected_15 [0:63];
AOI21_X4 dut_15 (.A(in_15[0]),.B1(in_15[1]),.B2(in_15[2]),.ZN(out_15[0]));
reg [4:0] in_16; wire [0:0] out_16;
reg [0:0] expected_16 [0:1023];
AOI221_X1 dut_16 (.A(in_16[0]),.B1(in_16[1]),.B2(in_16[2]),.C1(in_16[3]),.C2(in_16[4]),.ZN(out_16[0]));
reg [4:0] in_17; wire [0:0] out_17;
reg [0:0] expected_17 [0:1023];
AOI221_X2 dut_17 (.A(in_17[0]),.B1(in_17[1]),.B2(in_17[2]),.C1(in_17[3]),.C2(in_17[4]),.ZN(out_17[0]));
reg [4:0] in_18; wire [0:0] out_18;
reg [0:0] expected_18 [0:1023];
AOI221_X4 dut_18 (.A(in_18[0]),.B1(in_18[1]),.B2(in_18[2]),.C1(in_18[3]),.C2(in_18[4]),.ZN(out_18[0]));
reg [5:0] in_19; wire [0:0] out_19;
reg [0:0] expected_19 [0:4095];
AOI222_X1 dut_19 (.A1(in_19[0]),.A2(in_19[1]),.B1(in_19[2]),.B2(in_19[3]),.C1(in_19[4]),.C2(in_19[5]),.ZN(out_19[0]));
reg [5:0] in_20; wire [0:0] out_20;
reg [0:0] expected_20 [0:4095];
AOI222_X2 dut_20 (.A1(in_20[0]),.A2(in_20[1]),.B1(in_20[2]),.B2(in_20[3]),.C1(in_20[4]),.C2(in_20[5]),.ZN(out_20[0]));
reg [5:0] in_21; wire [0:0] out_21;
reg [0:0] expected_21 [0:4095];
AOI222_X4 dut_21 (.A1(in_21[0]),.A2(in_21[1]),.B1(in_21[2]),.B2(in_21[3]),.C1(in_21[4]),.C2(in_21[5]),.ZN(out_21[0]));
reg [3:0] in_22; wire [0:0] out_22;
reg [0:0] expected_22 [0:255];
AOI22_X1 dut_22 (.A1(in_22[0]),.A2(in_22[1]),.B1(in_22[2]),.B2(in_22[3]),.ZN(out_22[0]));
reg [3:0] in_23; wire [0:0] out_23;
reg [0:0] expected_23 [0:255];
AOI22_X2 dut_23 (.A1(in_23[0]),.A2(in_23[1]),.B1(in_23[2]),.B2(in_23[3]),.ZN(out_23[0]));
reg [3:0] in_24; wire [0:0] out_24;
reg [0:0] expected_24 [0:255];
AOI22_X4 dut_24 (.A1(in_24[0]),.A2(in_24[1]),.B1(in_24[2]),.B2(in_24[3]),.ZN(out_24[0]));
reg [0:0] in_25; wire [0:0] out_25;
reg [0:0] expected_25 [0:3];
BUF_X1 dut_25 (.A(in_25[0]),.Z(out_25[0]));
reg [0:0] in_26; wire [0:0] out_26;
reg [0:0] expected_26 [0:3];
BUF_X16 dut_26 (.A(in_26[0]),.Z(out_26[0]));
reg [0:0] in_27; wire [0:0] out_27;
reg [0:0] expected_27 [0:3];
BUF_X2 dut_27 (.A(in_27[0]),.Z(out_27[0]));
reg [0:0] in_28; wire [0:0] out_28;
reg [0:0] expected_28 [0:3];
BUF_X32 dut_28 (.A(in_28[0]),.Z(out_28[0]));
reg [0:0] in_29; wire [0:0] out_29;
reg [0:0] expected_29 [0:3];
BUF_X4 dut_29 (.A(in_29[0]),.Z(out_29[0]));
reg [0:0] in_30; wire [0:0] out_30;
reg [0:0] expected_30 [0:3];
BUF_X8 dut_30 (.A(in_30[0]),.Z(out_30[0]));
reg [0:0] in_31; wire [0:0] out_31;
reg [0:0] expected_31 [0:3];
CLKBUF_X1 dut_31 (.A(in_31[0]),.Z(out_31[0]));
reg [0:0] in_32; wire [0:0] out_32;
reg [0:0] expected_32 [0:3];
CLKBUF_X2 dut_32 (.A(in_32[0]),.Z(out_32[0]));
reg [0:0] in_33; wire [0:0] out_33;
reg [0:0] expected_33 [0:3];
CLKBUF_X3 dut_33 (.A(in_33[0]),.Z(out_33[0]));
reg [2:0] in_46; wire [1:0] out_46;
reg [1:0] expected_46 [0:63];
FA_X1 dut_46 (.A(in_46[0]),.B(in_46[1]),.CI(in_46[2]),.CO(out_46[0]),.S(out_46[1]));
reg [1:0] in_53; wire [1:0] out_53;
reg [1:0] expected_53 [0:15];
HA_X1 dut_53 (.A(in_53[0]),.B(in_53[1]),.CO(out_53[0]),.S(out_53[1]));
reg [0:0] in_54; wire [0:0] out_54;
reg [0:0] expected_54 [0:3];
INV_X1 dut_54 (.A(in_54[0]),.ZN(out_54[0]));
reg [0:0] in_55; wire [0:0] out_55;
reg [0:0] expected_55 [0:3];
INV_X16 dut_55 (.A(in_55[0]),.ZN(out_55[0]));
reg [0:0] in_56; wire [0:0] out_56;
reg [0:0] expected_56 [0:3];
INV_X2 dut_56 (.A(in_56[0]),.ZN(out_56[0]));
reg [0:0] in_57; wire [0:0] out_57;
reg [0:0] expected_57 [0:3];
INV_X32 dut_57 (.A(in_57[0]),.ZN(out_57[0]));
reg [0:0] in_58; wire [0:0] out_58;
reg [0:0] expected_58 [0:3];
INV_X4 dut_58 (.A(in_58[0]),.ZN(out_58[0]));
reg [0:0] in_59; wire [0:0] out_59;
reg [0:0] expected_59 [0:3];
INV_X8 dut_59 (.A(in_59[0]),.ZN(out_59[0]));
reg [2:0] in_62; wire [0:0] out_62;
reg [0:0] expected_62 [0:63];
MUX2_X1 dut_62 (.A(in_62[0]),.B(in_62[1]),.S(in_62[2]),.Z(out_62[0]));
reg [2:0] in_63; wire [0:0] out_63;
reg [0:0] expected_63 [0:63];
MUX2_X2 dut_63 (.A(in_63[0]),.B(in_63[1]),.S(in_63[2]),.Z(out_63[0]));
reg [1:0] in_64; wire [0:0] out_64;
reg [0:0] expected_64 [0:15];
NAND2_X1 dut_64 (.A1(in_64[0]),.A2(in_64[1]),.ZN(out_64[0]));
reg [1:0] in_65; wire [0:0] out_65;
reg [0:0] expected_65 [0:15];
NAND2_X2 dut_65 (.A1(in_65[0]),.A2(in_65[1]),.ZN(out_65[0]));
reg [1:0] in_66; wire [0:0] out_66;
reg [0:0] expected_66 [0:15];
NAND2_X4 dut_66 (.A1(in_66[0]),.A2(in_66[1]),.ZN(out_66[0]));
reg [2:0] in_67; wire [0:0] out_67;
reg [0:0] expected_67 [0:63];
NAND3_X1 dut_67 (.A1(in_67[0]),.A2(in_67[1]),.A3(in_67[2]),.ZN(out_67[0]));
reg [2:0] in_68; wire [0:0] out_68;
reg [0:0] expected_68 [0:63];
NAND3_X2 dut_68 (.A1(in_68[0]),.A2(in_68[1]),.A3(in_68[2]),.ZN(out_68[0]));
reg [2:0] in_69; wire [0:0] out_69;
reg [0:0] expected_69 [0:63];
NAND3_X4 dut_69 (.A1(in_69[0]),.A2(in_69[1]),.A3(in_69[2]),.ZN(out_69[0]));
reg [3:0] in_70; wire [0:0] out_70;
reg [0:0] expected_70 [0:255];
NAND4_X1 dut_70 (.A1(in_70[0]),.A2(in_70[1]),.A3(in_70[2]),.A4(in_70[3]),.ZN(out_70[0]));
reg [3:0] in_71; wire [0:0] out_71;
reg [0:0] expected_71 [0:255];
NAND4_X2 dut_71 (.A1(in_71[0]),.A2(in_71[1]),.A3(in_71[2]),.A4(in_71[3]),.ZN(out_71[0]));
reg [3:0] in_72; wire [0:0] out_72;
reg [0:0] expected_72 [0:255];
NAND4_X4 dut_72 (.A1(in_72[0]),.A2(in_72[1]),.A3(in_72[2]),.A4(in_72[3]),.ZN(out_72[0]));
reg [1:0] in_73; wire [0:0] out_73;
reg [0:0] expected_73 [0:15];
NOR2_X1 dut_73 (.A1(in_73[0]),.A2(in_73[1]),.ZN(out_73[0]));
reg [1:0] in_74; wire [0:0] out_74;
reg [0:0] expected_74 [0:15];
NOR2_X2 dut_74 (.A1(in_74[0]),.A2(in_74[1]),.ZN(out_74[0]));
reg [1:0] in_75; wire [0:0] out_75;
reg [0:0] expected_75 [0:15];
NOR2_X4 dut_75 (.A1(in_75[0]),.A2(in_75[1]),.ZN(out_75[0]));
reg [2:0] in_76; wire [0:0] out_76;
reg [0:0] expected_76 [0:63];
NOR3_X1 dut_76 (.A1(in_76[0]),.A2(in_76[1]),.A3(in_76[2]),.ZN(out_76[0]));
reg [2:0] in_77; wire [0:0] out_77;
reg [0:0] expected_77 [0:63];
NOR3_X2 dut_77 (.A1(in_77[0]),.A2(in_77[1]),.A3(in_77[2]),.ZN(out_77[0]));
reg [2:0] in_78; wire [0:0] out_78;
reg [0:0] expected_78 [0:63];
NOR3_X4 dut_78 (.A1(in_78[0]),.A2(in_78[1]),.A3(in_78[2]),.ZN(out_78[0]));
reg [3:0] in_79; wire [0:0] out_79;
reg [0:0] expected_79 [0:255];
NOR4_X1 dut_79 (.A1(in_79[0]),.A2(in_79[1]),.A3(in_79[2]),.A4(in_79[3]),.ZN(out_79[0]));
reg [3:0] in_80; wire [0:0] out_80;
reg [0:0] expected_80 [0:255];
NOR4_X2 dut_80 (.A1(in_80[0]),.A2(in_80[1]),.A3(in_80[2]),.A4(in_80[3]),.ZN(out_80[0]));
reg [3:0] in_81; wire [0:0] out_81;
reg [0:0] expected_81 [0:255];
NOR4_X4 dut_81 (.A1(in_81[0]),.A2(in_81[1]),.A3(in_81[2]),.A4(in_81[3]),.ZN(out_81[0]));
reg [3:0] in_82; wire [0:0] out_82;
reg [0:0] expected_82 [0:255];
OAI211_X1 dut_82 (.A(in_82[0]),.B(in_82[1]),.C1(in_82[2]),.C2(in_82[3]),.ZN(out_82[0]));
reg [3:0] in_83; wire [0:0] out_83;
reg [0:0] expected_83 [0:255];
OAI211_X2 dut_83 (.A(in_83[0]),.B(in_83[1]),.C1(in_83[2]),.C2(in_83[3]),.ZN(out_83[0]));
reg [3:0] in_84; wire [0:0] out_84;
reg [0:0] expected_84 [0:255];
OAI211_X4 dut_84 (.A(in_84[0]),.B(in_84[1]),.C1(in_84[2]),.C2(in_84[3]),.ZN(out_84[0]));
reg [2:0] in_85; wire [0:0] out_85;
reg [0:0] expected_85 [0:63];
OAI21_X1 dut_85 (.A(in_85[0]),.B1(in_85[1]),.B2(in_85[2]),.ZN(out_85[0]));
reg [2:0] in_86; wire [0:0] out_86;
reg [0:0] expected_86 [0:63];
OAI21_X2 dut_86 (.A(in_86[0]),.B1(in_86[1]),.B2(in_86[2]),.ZN(out_86[0]));
reg [2:0] in_87; wire [0:0] out_87;
reg [0:0] expected_87 [0:63];
OAI21_X4 dut_87 (.A(in_87[0]),.B1(in_87[1]),.B2(in_87[2]),.ZN(out_87[0]));
reg [4:0] in_88; wire [0:0] out_88;
reg [0:0] expected_88 [0:1023];
OAI221_X1 dut_88 (.A(in_88[0]),.B1(in_88[1]),.B2(in_88[2]),.C1(in_88[3]),.C2(in_88[4]),.ZN(out_88[0]));
reg [4:0] in_89; wire [0:0] out_89;
reg [0:0] expected_89 [0:1023];
OAI221_X2 dut_89 (.A(in_89[0]),.B1(in_89[1]),.B2(in_89[2]),.C1(in_89[3]),.C2(in_89[4]),.ZN(out_89[0]));
reg [4:0] in_90; wire [0:0] out_90;
reg [0:0] expected_90 [0:1023];
OAI221_X4 dut_90 (.A(in_90[0]),.B1(in_90[1]),.B2(in_90[2]),.C1(in_90[3]),.C2(in_90[4]),.ZN(out_90[0]));
reg [5:0] in_91; wire [0:0] out_91;
reg [0:0] expected_91 [0:4095];
OAI222_X1 dut_91 (.A1(in_91[0]),.A2(in_91[1]),.B1(in_91[2]),.B2(in_91[3]),.C1(in_91[4]),.C2(in_91[5]),.ZN(out_91[0]));
reg [5:0] in_92; wire [0:0] out_92;
reg [0:0] expected_92 [0:4095];
OAI222_X2 dut_92 (.A1(in_92[0]),.A2(in_92[1]),.B1(in_92[2]),.B2(in_92[3]),.C1(in_92[4]),.C2(in_92[5]),.ZN(out_92[0]));
reg [5:0] in_93; wire [0:0] out_93;
reg [0:0] expected_93 [0:4095];
OAI222_X4 dut_93 (.A1(in_93[0]),.A2(in_93[1]),.B1(in_93[2]),.B2(in_93[3]),.C1(in_93[4]),.C2(in_93[5]),.ZN(out_93[0]));
reg [3:0] in_94; wire [0:0] out_94;
reg [0:0] expected_94 [0:255];
OAI22_X1 dut_94 (.A1(in_94[0]),.A2(in_94[1]),.B1(in_94[2]),.B2(in_94[3]),.ZN(out_94[0]));
reg [3:0] in_95; wire [0:0] out_95;
reg [0:0] expected_95 [0:255];
OAI22_X2 dut_95 (.A1(in_95[0]),.A2(in_95[1]),.B1(in_95[2]),.B2(in_95[3]),.ZN(out_95[0]));
reg [3:0] in_96; wire [0:0] out_96;
reg [0:0] expected_96 [0:255];
OAI22_X4 dut_96 (.A1(in_96[0]),.A2(in_96[1]),.B1(in_96[2]),.B2(in_96[3]),.ZN(out_96[0]));
reg [5:0] in_97; wire [0:0] out_97;
reg [0:0] expected_97 [0:4095];
OAI33_X1 dut_97 (.A1(in_97[0]),.A2(in_97[1]),.A3(in_97[2]),.B1(in_97[3]),.B2(in_97[4]),.B3(in_97[5]),.ZN(out_97[0]));
reg [1:0] in_98; wire [0:0] out_98;
reg [0:0] expected_98 [0:15];
OR2_X1 dut_98 (.A1(in_98[0]),.A2(in_98[1]),.ZN(out_98[0]));
reg [1:0] in_99; wire [0:0] out_99;
reg [0:0] expected_99 [0:15];
OR2_X2 dut_99 (.A1(in_99[0]),.A2(in_99[1]),.ZN(out_99[0]));
reg [1:0] in_100; wire [0:0] out_100;
reg [0:0] expected_100 [0:15];
OR2_X4 dut_100 (.A1(in_100[0]),.A2(in_100[1]),.ZN(out_100[0]));
reg [2:0] in_101; wire [0:0] out_101;
reg [0:0] expected_101 [0:63];
OR3_X1 dut_101 (.A1(in_101[0]),.A2(in_101[1]),.A3(in_101[2]),.ZN(out_101[0]));
reg [2:0] in_102; wire [0:0] out_102;
reg [0:0] expected_102 [0:63];
OR3_X2 dut_102 (.A1(in_102[0]),.A2(in_102[1]),.A3(in_102[2]),.ZN(out_102[0]));
reg [2:0] in_103; wire [0:0] out_103;
reg [0:0] expected_103 [0:63];
OR3_X4 dut_103 (.A1(in_103[0]),.A2(in_103[1]),.A3(in_103[2]),.ZN(out_103[0]));
reg [3:0] in_104; wire [0:0] out_104;
reg [0:0] expected_104 [0:255];
OR4_X1 dut_104 (.A1(in_104[0]),.A2(in_104[1]),.A3(in_104[2]),.A4(in_104[3]),.ZN(out_104[0]));
reg [3:0] in_105; wire [0:0] out_105;
reg [0:0] expected_105 [0:255];
OR4_X2 dut_105 (.A1(in_105[0]),.A2(in_105[1]),.A3(in_105[2]),.A4(in_105[3]),.ZN(out_105[0]));
reg [3:0] in_106; wire [0:0] out_106;
reg [0:0] expected_106 [0:255];
OR4_X4 dut_106 (.A1(in_106[0]),.A2(in_106[1]),.A3(in_106[2]),.A4(in_106[3]),.ZN(out_106[0]));
reg [1:0] in_116; wire [0:0] out_116;
reg [0:0] expected_116 [0:15];
TBUF_X1 dut_116 (.A(in_116[0]),.EN(in_116[1]),.Z(out_116[0]));
reg [1:0] in_117; wire [0:0] out_117;
reg [0:0] expected_117 [0:15];
TBUF_X16 dut_117 (.A(in_117[0]),.EN(in_117[1]),.Z(out_117[0]));
reg [1:0] in_118; wire [0:0] out_118;
reg [0:0] expected_118 [0:15];
TBUF_X2 dut_118 (.A(in_118[0]),.EN(in_118[1]),.Z(out_118[0]));
reg [1:0] in_119; wire [0:0] out_119;
reg [0:0] expected_119 [0:15];
TBUF_X4 dut_119 (.A(in_119[0]),.EN(in_119[1]),.Z(out_119[0]));
reg [1:0] in_120; wire [0:0] out_120;
reg [0:0] expected_120 [0:15];
TBUF_X8 dut_120 (.A(in_120[0]),.EN(in_120[1]),.Z(out_120[0]));
reg [1:0] in_121; wire [0:0] out_121;
reg [0:0] expected_121 [0:15];
TINV_X1 dut_121 (.EN(in_121[0]),.I(in_121[1]),.ZN(out_121[0]));
reg [1:0] in_123; wire [0:0] out_123;
reg [0:0] expected_123 [0:15];
XNOR2_X1 dut_123 (.A(in_123[0]),.B(in_123[1]),.ZN(out_123[0]));
reg [1:0] in_124; wire [0:0] out_124;
reg [0:0] expected_124 [0:15];
XNOR2_X2 dut_124 (.A(in_124[0]),.B(in_124[1]),.ZN(out_124[0]));
reg [1:0] in_125; wire [0:0] out_125;
reg [0:0] expected_125 [0:15];
XOR2_X1 dut_125 (.A(in_125[0]),.B(in_125[1]),.Z(out_125[0]));
reg [1:0] in_126; wire [0:0] out_126;
reg [0:0] expected_126 [0:15];
XOR2_X2 dut_126 (.A(in_126[0]),.B(in_126[1]),.Z(out_126[0]));
initial begin
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/AND2_X1.mem", expected_0);
for (row=0;row<16;row=row+1) begin
in_0[0] = four_state((row >> 2) & 3);
in_0[1] = four_state((row >> 0) & 3);
#1;
if (out_0 !== expected_0[row]) begin
$display("FAIL AND2_X1 row=%d observed=%b expected=%b",row,out_0,expected_0[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/AND2_X2.mem", expected_1);
for (row=0;row<16;row=row+1) begin
in_1[0] = four_state((row >> 2) & 3);
in_1[1] = four_state((row >> 0) & 3);
#1;
if (out_1 !== expected_1[row]) begin
$display("FAIL AND2_X2 row=%d observed=%b expected=%b",row,out_1,expected_1[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/AND2_X4.mem", expected_2);
for (row=0;row<16;row=row+1) begin
in_2[0] = four_state((row >> 2) & 3);
in_2[1] = four_state((row >> 0) & 3);
#1;
if (out_2 !== expected_2[row]) begin
$display("FAIL AND2_X4 row=%d observed=%b expected=%b",row,out_2,expected_2[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/AND3_X1.mem", expected_3);
for (row=0;row<64;row=row+1) begin
in_3[0] = four_state((row >> 4) & 3);
in_3[1] = four_state((row >> 2) & 3);
in_3[2] = four_state((row >> 0) & 3);
#1;
if (out_3 !== expected_3[row]) begin
$display("FAIL AND3_X1 row=%d observed=%b expected=%b",row,out_3,expected_3[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/AND3_X2.mem", expected_4);
for (row=0;row<64;row=row+1) begin
in_4[0] = four_state((row >> 4) & 3);
in_4[1] = four_state((row >> 2) & 3);
in_4[2] = four_state((row >> 0) & 3);
#1;
if (out_4 !== expected_4[row]) begin
$display("FAIL AND3_X2 row=%d observed=%b expected=%b",row,out_4,expected_4[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/AND3_X4.mem", expected_5);
for (row=0;row<64;row=row+1) begin
in_5[0] = four_state((row >> 4) & 3);
in_5[1] = four_state((row >> 2) & 3);
in_5[2] = four_state((row >> 0) & 3);
#1;
if (out_5 !== expected_5[row]) begin
$display("FAIL AND3_X4 row=%d observed=%b expected=%b",row,out_5,expected_5[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/AND4_X1.mem", expected_6);
for (row=0;row<256;row=row+1) begin
in_6[0] = four_state((row >> 6) & 3);
in_6[1] = four_state((row >> 4) & 3);
in_6[2] = four_state((row >> 2) & 3);
in_6[3] = four_state((row >> 0) & 3);
#1;
if (out_6 !== expected_6[row]) begin
$display("FAIL AND4_X1 row=%d observed=%b expected=%b",row,out_6,expected_6[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/AND4_X2.mem", expected_7);
for (row=0;row<256;row=row+1) begin
in_7[0] = four_state((row >> 6) & 3);
in_7[1] = four_state((row >> 4) & 3);
in_7[2] = four_state((row >> 2) & 3);
in_7[3] = four_state((row >> 0) & 3);
#1;
if (out_7 !== expected_7[row]) begin
$display("FAIL AND4_X2 row=%d observed=%b expected=%b",row,out_7,expected_7[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/AND4_X4.mem", expected_8);
for (row=0;row<256;row=row+1) begin
in_8[0] = four_state((row >> 6) & 3);
in_8[1] = four_state((row >> 4) & 3);
in_8[2] = four_state((row >> 2) & 3);
in_8[3] = four_state((row >> 0) & 3);
#1;
if (out_8 !== expected_8[row]) begin
$display("FAIL AND4_X4 row=%d observed=%b expected=%b",row,out_8,expected_8[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/AOI211_X1.mem", expected_10);
for (row=0;row<256;row=row+1) begin
in_10[0] = four_state((row >> 6) & 3);
in_10[1] = four_state((row >> 4) & 3);
in_10[2] = four_state((row >> 2) & 3);
in_10[3] = four_state((row >> 0) & 3);
#1;
if (out_10 !== expected_10[row]) begin
$display("FAIL AOI211_X1 row=%d observed=%b expected=%b",row,out_10,expected_10[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/AOI211_X2.mem", expected_11);
for (row=0;row<256;row=row+1) begin
in_11[0] = four_state((row >> 6) & 3);
in_11[1] = four_state((row >> 4) & 3);
in_11[2] = four_state((row >> 2) & 3);
in_11[3] = four_state((row >> 0) & 3);
#1;
if (out_11 !== expected_11[row]) begin
$display("FAIL AOI211_X2 row=%d observed=%b expected=%b",row,out_11,expected_11[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/AOI211_X4.mem", expected_12);
for (row=0;row<256;row=row+1) begin
in_12[0] = four_state((row >> 6) & 3);
in_12[1] = four_state((row >> 4) & 3);
in_12[2] = four_state((row >> 2) & 3);
in_12[3] = four_state((row >> 0) & 3);
#1;
if (out_12 !== expected_12[row]) begin
$display("FAIL AOI211_X4 row=%d observed=%b expected=%b",row,out_12,expected_12[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/AOI21_X1.mem", expected_13);
for (row=0;row<64;row=row+1) begin
in_13[0] = four_state((row >> 4) & 3);
in_13[1] = four_state((row >> 2) & 3);
in_13[2] = four_state((row >> 0) & 3);
#1;
if (out_13 !== expected_13[row]) begin
$display("FAIL AOI21_X1 row=%d observed=%b expected=%b",row,out_13,expected_13[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/AOI21_X2.mem", expected_14);
for (row=0;row<64;row=row+1) begin
in_14[0] = four_state((row >> 4) & 3);
in_14[1] = four_state((row >> 2) & 3);
in_14[2] = four_state((row >> 0) & 3);
#1;
if (out_14 !== expected_14[row]) begin
$display("FAIL AOI21_X2 row=%d observed=%b expected=%b",row,out_14,expected_14[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/AOI21_X4.mem", expected_15);
for (row=0;row<64;row=row+1) begin
in_15[0] = four_state((row >> 4) & 3);
in_15[1] = four_state((row >> 2) & 3);
in_15[2] = four_state((row >> 0) & 3);
#1;
if (out_15 !== expected_15[row]) begin
$display("FAIL AOI21_X4 row=%d observed=%b expected=%b",row,out_15,expected_15[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/AOI221_X1.mem", expected_16);
for (row=0;row<1024;row=row+1) begin
in_16[0] = four_state((row >> 8) & 3);
in_16[1] = four_state((row >> 6) & 3);
in_16[2] = four_state((row >> 4) & 3);
in_16[3] = four_state((row >> 2) & 3);
in_16[4] = four_state((row >> 0) & 3);
#1;
if (out_16 !== expected_16[row]) begin
$display("FAIL AOI221_X1 row=%d observed=%b expected=%b",row,out_16,expected_16[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/AOI221_X2.mem", expected_17);
for (row=0;row<1024;row=row+1) begin
in_17[0] = four_state((row >> 8) & 3);
in_17[1] = four_state((row >> 6) & 3);
in_17[2] = four_state((row >> 4) & 3);
in_17[3] = four_state((row >> 2) & 3);
in_17[4] = four_state((row >> 0) & 3);
#1;
if (out_17 !== expected_17[row]) begin
$display("FAIL AOI221_X2 row=%d observed=%b expected=%b",row,out_17,expected_17[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/AOI221_X4.mem", expected_18);
for (row=0;row<1024;row=row+1) begin
in_18[0] = four_state((row >> 8) & 3);
in_18[1] = four_state((row >> 6) & 3);
in_18[2] = four_state((row >> 4) & 3);
in_18[3] = four_state((row >> 2) & 3);
in_18[4] = four_state((row >> 0) & 3);
#1;
if (out_18 !== expected_18[row]) begin
$display("FAIL AOI221_X4 row=%d observed=%b expected=%b",row,out_18,expected_18[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/AOI222_X1.mem", expected_19);
for (row=0;row<4096;row=row+1) begin
in_19[0] = four_state((row >> 10) & 3);
in_19[1] = four_state((row >> 8) & 3);
in_19[2] = four_state((row >> 6) & 3);
in_19[3] = four_state((row >> 4) & 3);
in_19[4] = four_state((row >> 2) & 3);
in_19[5] = four_state((row >> 0) & 3);
#1;
if (out_19 !== expected_19[row]) begin
$display("FAIL AOI222_X1 row=%d observed=%b expected=%b",row,out_19,expected_19[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/AOI222_X2.mem", expected_20);
for (row=0;row<4096;row=row+1) begin
in_20[0] = four_state((row >> 10) & 3);
in_20[1] = four_state((row >> 8) & 3);
in_20[2] = four_state((row >> 6) & 3);
in_20[3] = four_state((row >> 4) & 3);
in_20[4] = four_state((row >> 2) & 3);
in_20[5] = four_state((row >> 0) & 3);
#1;
if (out_20 !== expected_20[row]) begin
$display("FAIL AOI222_X2 row=%d observed=%b expected=%b",row,out_20,expected_20[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/AOI222_X4.mem", expected_21);
for (row=0;row<4096;row=row+1) begin
in_21[0] = four_state((row >> 10) & 3);
in_21[1] = four_state((row >> 8) & 3);
in_21[2] = four_state((row >> 6) & 3);
in_21[3] = four_state((row >> 4) & 3);
in_21[4] = four_state((row >> 2) & 3);
in_21[5] = four_state((row >> 0) & 3);
#1;
if (out_21 !== expected_21[row]) begin
$display("FAIL AOI222_X4 row=%d observed=%b expected=%b",row,out_21,expected_21[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/AOI22_X1.mem", expected_22);
for (row=0;row<256;row=row+1) begin
in_22[0] = four_state((row >> 6) & 3);
in_22[1] = four_state((row >> 4) & 3);
in_22[2] = four_state((row >> 2) & 3);
in_22[3] = four_state((row >> 0) & 3);
#1;
if (out_22 !== expected_22[row]) begin
$display("FAIL AOI22_X1 row=%d observed=%b expected=%b",row,out_22,expected_22[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/AOI22_X2.mem", expected_23);
for (row=0;row<256;row=row+1) begin
in_23[0] = four_state((row >> 6) & 3);
in_23[1] = four_state((row >> 4) & 3);
in_23[2] = four_state((row >> 2) & 3);
in_23[3] = four_state((row >> 0) & 3);
#1;
if (out_23 !== expected_23[row]) begin
$display("FAIL AOI22_X2 row=%d observed=%b expected=%b",row,out_23,expected_23[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/AOI22_X4.mem", expected_24);
for (row=0;row<256;row=row+1) begin
in_24[0] = four_state((row >> 6) & 3);
in_24[1] = four_state((row >> 4) & 3);
in_24[2] = four_state((row >> 2) & 3);
in_24[3] = four_state((row >> 0) & 3);
#1;
if (out_24 !== expected_24[row]) begin
$display("FAIL AOI22_X4 row=%d observed=%b expected=%b",row,out_24,expected_24[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/BUF_X1.mem", expected_25);
for (row=0;row<4;row=row+1) begin
in_25[0] = four_state((row >> 0) & 3);
#1;
if (out_25 !== expected_25[row]) begin
$display("FAIL BUF_X1 row=%d observed=%b expected=%b",row,out_25,expected_25[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/BUF_X16.mem", expected_26);
for (row=0;row<4;row=row+1) begin
in_26[0] = four_state((row >> 0) & 3);
#1;
if (out_26 !== expected_26[row]) begin
$display("FAIL BUF_X16 row=%d observed=%b expected=%b",row,out_26,expected_26[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/BUF_X2.mem", expected_27);
for (row=0;row<4;row=row+1) begin
in_27[0] = four_state((row >> 0) & 3);
#1;
if (out_27 !== expected_27[row]) begin
$display("FAIL BUF_X2 row=%d observed=%b expected=%b",row,out_27,expected_27[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/BUF_X32.mem", expected_28);
for (row=0;row<4;row=row+1) begin
in_28[0] = four_state((row >> 0) & 3);
#1;
if (out_28 !== expected_28[row]) begin
$display("FAIL BUF_X32 row=%d observed=%b expected=%b",row,out_28,expected_28[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/BUF_X4.mem", expected_29);
for (row=0;row<4;row=row+1) begin
in_29[0] = four_state((row >> 0) & 3);
#1;
if (out_29 !== expected_29[row]) begin
$display("FAIL BUF_X4 row=%d observed=%b expected=%b",row,out_29,expected_29[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/BUF_X8.mem", expected_30);
for (row=0;row<4;row=row+1) begin
in_30[0] = four_state((row >> 0) & 3);
#1;
if (out_30 !== expected_30[row]) begin
$display("FAIL BUF_X8 row=%d observed=%b expected=%b",row,out_30,expected_30[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/CLKBUF_X1.mem", expected_31);
for (row=0;row<4;row=row+1) begin
in_31[0] = four_state((row >> 0) & 3);
#1;
if (out_31 !== expected_31[row]) begin
$display("FAIL CLKBUF_X1 row=%d observed=%b expected=%b",row,out_31,expected_31[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/CLKBUF_X2.mem", expected_32);
for (row=0;row<4;row=row+1) begin
in_32[0] = four_state((row >> 0) & 3);
#1;
if (out_32 !== expected_32[row]) begin
$display("FAIL CLKBUF_X2 row=%d observed=%b expected=%b",row,out_32,expected_32[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/CLKBUF_X3.mem", expected_33);
for (row=0;row<4;row=row+1) begin
in_33[0] = four_state((row >> 0) & 3);
#1;
if (out_33 !== expected_33[row]) begin
$display("FAIL CLKBUF_X3 row=%d observed=%b expected=%b",row,out_33,expected_33[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/FA_X1.mem", expected_46);
for (row=0;row<64;row=row+1) begin
in_46[0] = four_state((row >> 4) & 3);
in_46[1] = four_state((row >> 2) & 3);
in_46[2] = four_state((row >> 0) & 3);
#1;
if (out_46 !== expected_46[row]) begin
$display("FAIL FA_X1 row=%d observed=%b expected=%b",row,out_46,expected_46[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/HA_X1.mem", expected_53);
for (row=0;row<16;row=row+1) begin
in_53[0] = four_state((row >> 2) & 3);
in_53[1] = four_state((row >> 0) & 3);
#1;
if (out_53 !== expected_53[row]) begin
$display("FAIL HA_X1 row=%d observed=%b expected=%b",row,out_53,expected_53[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/INV_X1.mem", expected_54);
for (row=0;row<4;row=row+1) begin
in_54[0] = four_state((row >> 0) & 3);
#1;
if (out_54 !== expected_54[row]) begin
$display("FAIL INV_X1 row=%d observed=%b expected=%b",row,out_54,expected_54[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/INV_X16.mem", expected_55);
for (row=0;row<4;row=row+1) begin
in_55[0] = four_state((row >> 0) & 3);
#1;
if (out_55 !== expected_55[row]) begin
$display("FAIL INV_X16 row=%d observed=%b expected=%b",row,out_55,expected_55[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/INV_X2.mem", expected_56);
for (row=0;row<4;row=row+1) begin
in_56[0] = four_state((row >> 0) & 3);
#1;
if (out_56 !== expected_56[row]) begin
$display("FAIL INV_X2 row=%d observed=%b expected=%b",row,out_56,expected_56[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/INV_X32.mem", expected_57);
for (row=0;row<4;row=row+1) begin
in_57[0] = four_state((row >> 0) & 3);
#1;
if (out_57 !== expected_57[row]) begin
$display("FAIL INV_X32 row=%d observed=%b expected=%b",row,out_57,expected_57[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/INV_X4.mem", expected_58);
for (row=0;row<4;row=row+1) begin
in_58[0] = four_state((row >> 0) & 3);
#1;
if (out_58 !== expected_58[row]) begin
$display("FAIL INV_X4 row=%d observed=%b expected=%b",row,out_58,expected_58[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/INV_X8.mem", expected_59);
for (row=0;row<4;row=row+1) begin
in_59[0] = four_state((row >> 0) & 3);
#1;
if (out_59 !== expected_59[row]) begin
$display("FAIL INV_X8 row=%d observed=%b expected=%b",row,out_59,expected_59[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/MUX2_X1.mem", expected_62);
for (row=0;row<64;row=row+1) begin
in_62[0] = four_state((row >> 4) & 3);
in_62[1] = four_state((row >> 2) & 3);
in_62[2] = four_state((row >> 0) & 3);
#1;
if (out_62 !== expected_62[row]) begin
$display("FAIL MUX2_X1 row=%d observed=%b expected=%b",row,out_62,expected_62[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/MUX2_X2.mem", expected_63);
for (row=0;row<64;row=row+1) begin
in_63[0] = four_state((row >> 4) & 3);
in_63[1] = four_state((row >> 2) & 3);
in_63[2] = four_state((row >> 0) & 3);
#1;
if (out_63 !== expected_63[row]) begin
$display("FAIL MUX2_X2 row=%d observed=%b expected=%b",row,out_63,expected_63[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/NAND2_X1.mem", expected_64);
for (row=0;row<16;row=row+1) begin
in_64[0] = four_state((row >> 2) & 3);
in_64[1] = four_state((row >> 0) & 3);
#1;
if (out_64 !== expected_64[row]) begin
$display("FAIL NAND2_X1 row=%d observed=%b expected=%b",row,out_64,expected_64[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/NAND2_X2.mem", expected_65);
for (row=0;row<16;row=row+1) begin
in_65[0] = four_state((row >> 2) & 3);
in_65[1] = four_state((row >> 0) & 3);
#1;
if (out_65 !== expected_65[row]) begin
$display("FAIL NAND2_X2 row=%d observed=%b expected=%b",row,out_65,expected_65[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/NAND2_X4.mem", expected_66);
for (row=0;row<16;row=row+1) begin
in_66[0] = four_state((row >> 2) & 3);
in_66[1] = four_state((row >> 0) & 3);
#1;
if (out_66 !== expected_66[row]) begin
$display("FAIL NAND2_X4 row=%d observed=%b expected=%b",row,out_66,expected_66[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/NAND3_X1.mem", expected_67);
for (row=0;row<64;row=row+1) begin
in_67[0] = four_state((row >> 4) & 3);
in_67[1] = four_state((row >> 2) & 3);
in_67[2] = four_state((row >> 0) & 3);
#1;
if (out_67 !== expected_67[row]) begin
$display("FAIL NAND3_X1 row=%d observed=%b expected=%b",row,out_67,expected_67[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/NAND3_X2.mem", expected_68);
for (row=0;row<64;row=row+1) begin
in_68[0] = four_state((row >> 4) & 3);
in_68[1] = four_state((row >> 2) & 3);
in_68[2] = four_state((row >> 0) & 3);
#1;
if (out_68 !== expected_68[row]) begin
$display("FAIL NAND3_X2 row=%d observed=%b expected=%b",row,out_68,expected_68[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/NAND3_X4.mem", expected_69);
for (row=0;row<64;row=row+1) begin
in_69[0] = four_state((row >> 4) & 3);
in_69[1] = four_state((row >> 2) & 3);
in_69[2] = four_state((row >> 0) & 3);
#1;
if (out_69 !== expected_69[row]) begin
$display("FAIL NAND3_X4 row=%d observed=%b expected=%b",row,out_69,expected_69[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/NAND4_X1.mem", expected_70);
for (row=0;row<256;row=row+1) begin
in_70[0] = four_state((row >> 6) & 3);
in_70[1] = four_state((row >> 4) & 3);
in_70[2] = four_state((row >> 2) & 3);
in_70[3] = four_state((row >> 0) & 3);
#1;
if (out_70 !== expected_70[row]) begin
$display("FAIL NAND4_X1 row=%d observed=%b expected=%b",row,out_70,expected_70[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/NAND4_X2.mem", expected_71);
for (row=0;row<256;row=row+1) begin
in_71[0] = four_state((row >> 6) & 3);
in_71[1] = four_state((row >> 4) & 3);
in_71[2] = four_state((row >> 2) & 3);
in_71[3] = four_state((row >> 0) & 3);
#1;
if (out_71 !== expected_71[row]) begin
$display("FAIL NAND4_X2 row=%d observed=%b expected=%b",row,out_71,expected_71[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/NAND4_X4.mem", expected_72);
for (row=0;row<256;row=row+1) begin
in_72[0] = four_state((row >> 6) & 3);
in_72[1] = four_state((row >> 4) & 3);
in_72[2] = four_state((row >> 2) & 3);
in_72[3] = four_state((row >> 0) & 3);
#1;
if (out_72 !== expected_72[row]) begin
$display("FAIL NAND4_X4 row=%d observed=%b expected=%b",row,out_72,expected_72[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/NOR2_X1.mem", expected_73);
for (row=0;row<16;row=row+1) begin
in_73[0] = four_state((row >> 2) & 3);
in_73[1] = four_state((row >> 0) & 3);
#1;
if (out_73 !== expected_73[row]) begin
$display("FAIL NOR2_X1 row=%d observed=%b expected=%b",row,out_73,expected_73[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/NOR2_X2.mem", expected_74);
for (row=0;row<16;row=row+1) begin
in_74[0] = four_state((row >> 2) & 3);
in_74[1] = four_state((row >> 0) & 3);
#1;
if (out_74 !== expected_74[row]) begin
$display("FAIL NOR2_X2 row=%d observed=%b expected=%b",row,out_74,expected_74[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/NOR2_X4.mem", expected_75);
for (row=0;row<16;row=row+1) begin
in_75[0] = four_state((row >> 2) & 3);
in_75[1] = four_state((row >> 0) & 3);
#1;
if (out_75 !== expected_75[row]) begin
$display("FAIL NOR2_X4 row=%d observed=%b expected=%b",row,out_75,expected_75[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/NOR3_X1.mem", expected_76);
for (row=0;row<64;row=row+1) begin
in_76[0] = four_state((row >> 4) & 3);
in_76[1] = four_state((row >> 2) & 3);
in_76[2] = four_state((row >> 0) & 3);
#1;
if (out_76 !== expected_76[row]) begin
$display("FAIL NOR3_X1 row=%d observed=%b expected=%b",row,out_76,expected_76[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/NOR3_X2.mem", expected_77);
for (row=0;row<64;row=row+1) begin
in_77[0] = four_state((row >> 4) & 3);
in_77[1] = four_state((row >> 2) & 3);
in_77[2] = four_state((row >> 0) & 3);
#1;
if (out_77 !== expected_77[row]) begin
$display("FAIL NOR3_X2 row=%d observed=%b expected=%b",row,out_77,expected_77[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/NOR3_X4.mem", expected_78);
for (row=0;row<64;row=row+1) begin
in_78[0] = four_state((row >> 4) & 3);
in_78[1] = four_state((row >> 2) & 3);
in_78[2] = four_state((row >> 0) & 3);
#1;
if (out_78 !== expected_78[row]) begin
$display("FAIL NOR3_X4 row=%d observed=%b expected=%b",row,out_78,expected_78[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/NOR4_X1.mem", expected_79);
for (row=0;row<256;row=row+1) begin
in_79[0] = four_state((row >> 6) & 3);
in_79[1] = four_state((row >> 4) & 3);
in_79[2] = four_state((row >> 2) & 3);
in_79[3] = four_state((row >> 0) & 3);
#1;
if (out_79 !== expected_79[row]) begin
$display("FAIL NOR4_X1 row=%d observed=%b expected=%b",row,out_79,expected_79[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/NOR4_X2.mem", expected_80);
for (row=0;row<256;row=row+1) begin
in_80[0] = four_state((row >> 6) & 3);
in_80[1] = four_state((row >> 4) & 3);
in_80[2] = four_state((row >> 2) & 3);
in_80[3] = four_state((row >> 0) & 3);
#1;
if (out_80 !== expected_80[row]) begin
$display("FAIL NOR4_X2 row=%d observed=%b expected=%b",row,out_80,expected_80[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/NOR4_X4.mem", expected_81);
for (row=0;row<256;row=row+1) begin
in_81[0] = four_state((row >> 6) & 3);
in_81[1] = four_state((row >> 4) & 3);
in_81[2] = four_state((row >> 2) & 3);
in_81[3] = four_state((row >> 0) & 3);
#1;
if (out_81 !== expected_81[row]) begin
$display("FAIL NOR4_X4 row=%d observed=%b expected=%b",row,out_81,expected_81[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/OAI211_X1.mem", expected_82);
for (row=0;row<256;row=row+1) begin
in_82[0] = four_state((row >> 6) & 3);
in_82[1] = four_state((row >> 4) & 3);
in_82[2] = four_state((row >> 2) & 3);
in_82[3] = four_state((row >> 0) & 3);
#1;
if (out_82 !== expected_82[row]) begin
$display("FAIL OAI211_X1 row=%d observed=%b expected=%b",row,out_82,expected_82[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/OAI211_X2.mem", expected_83);
for (row=0;row<256;row=row+1) begin
in_83[0] = four_state((row >> 6) & 3);
in_83[1] = four_state((row >> 4) & 3);
in_83[2] = four_state((row >> 2) & 3);
in_83[3] = four_state((row >> 0) & 3);
#1;
if (out_83 !== expected_83[row]) begin
$display("FAIL OAI211_X2 row=%d observed=%b expected=%b",row,out_83,expected_83[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/OAI211_X4.mem", expected_84);
for (row=0;row<256;row=row+1) begin
in_84[0] = four_state((row >> 6) & 3);
in_84[1] = four_state((row >> 4) & 3);
in_84[2] = four_state((row >> 2) & 3);
in_84[3] = four_state((row >> 0) & 3);
#1;
if (out_84 !== expected_84[row]) begin
$display("FAIL OAI211_X4 row=%d observed=%b expected=%b",row,out_84,expected_84[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/OAI21_X1.mem", expected_85);
for (row=0;row<64;row=row+1) begin
in_85[0] = four_state((row >> 4) & 3);
in_85[1] = four_state((row >> 2) & 3);
in_85[2] = four_state((row >> 0) & 3);
#1;
if (out_85 !== expected_85[row]) begin
$display("FAIL OAI21_X1 row=%d observed=%b expected=%b",row,out_85,expected_85[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/OAI21_X2.mem", expected_86);
for (row=0;row<64;row=row+1) begin
in_86[0] = four_state((row >> 4) & 3);
in_86[1] = four_state((row >> 2) & 3);
in_86[2] = four_state((row >> 0) & 3);
#1;
if (out_86 !== expected_86[row]) begin
$display("FAIL OAI21_X2 row=%d observed=%b expected=%b",row,out_86,expected_86[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/OAI21_X4.mem", expected_87);
for (row=0;row<64;row=row+1) begin
in_87[0] = four_state((row >> 4) & 3);
in_87[1] = four_state((row >> 2) & 3);
in_87[2] = four_state((row >> 0) & 3);
#1;
if (out_87 !== expected_87[row]) begin
$display("FAIL OAI21_X4 row=%d observed=%b expected=%b",row,out_87,expected_87[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/OAI221_X1.mem", expected_88);
for (row=0;row<1024;row=row+1) begin
in_88[0] = four_state((row >> 8) & 3);
in_88[1] = four_state((row >> 6) & 3);
in_88[2] = four_state((row >> 4) & 3);
in_88[3] = four_state((row >> 2) & 3);
in_88[4] = four_state((row >> 0) & 3);
#1;
if (out_88 !== expected_88[row]) begin
$display("FAIL OAI221_X1 row=%d observed=%b expected=%b",row,out_88,expected_88[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/OAI221_X2.mem", expected_89);
for (row=0;row<1024;row=row+1) begin
in_89[0] = four_state((row >> 8) & 3);
in_89[1] = four_state((row >> 6) & 3);
in_89[2] = four_state((row >> 4) & 3);
in_89[3] = four_state((row >> 2) & 3);
in_89[4] = four_state((row >> 0) & 3);
#1;
if (out_89 !== expected_89[row]) begin
$display("FAIL OAI221_X2 row=%d observed=%b expected=%b",row,out_89,expected_89[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/OAI221_X4.mem", expected_90);
for (row=0;row<1024;row=row+1) begin
in_90[0] = four_state((row >> 8) & 3);
in_90[1] = four_state((row >> 6) & 3);
in_90[2] = four_state((row >> 4) & 3);
in_90[3] = four_state((row >> 2) & 3);
in_90[4] = four_state((row >> 0) & 3);
#1;
if (out_90 !== expected_90[row]) begin
$display("FAIL OAI221_X4 row=%d observed=%b expected=%b",row,out_90,expected_90[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/OAI222_X1.mem", expected_91);
for (row=0;row<4096;row=row+1) begin
in_91[0] = four_state((row >> 10) & 3);
in_91[1] = four_state((row >> 8) & 3);
in_91[2] = four_state((row >> 6) & 3);
in_91[3] = four_state((row >> 4) & 3);
in_91[4] = four_state((row >> 2) & 3);
in_91[5] = four_state((row >> 0) & 3);
#1;
if (out_91 !== expected_91[row]) begin
$display("FAIL OAI222_X1 row=%d observed=%b expected=%b",row,out_91,expected_91[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/OAI222_X2.mem", expected_92);
for (row=0;row<4096;row=row+1) begin
in_92[0] = four_state((row >> 10) & 3);
in_92[1] = four_state((row >> 8) & 3);
in_92[2] = four_state((row >> 6) & 3);
in_92[3] = four_state((row >> 4) & 3);
in_92[4] = four_state((row >> 2) & 3);
in_92[5] = four_state((row >> 0) & 3);
#1;
if (out_92 !== expected_92[row]) begin
$display("FAIL OAI222_X2 row=%d observed=%b expected=%b",row,out_92,expected_92[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/OAI222_X4.mem", expected_93);
for (row=0;row<4096;row=row+1) begin
in_93[0] = four_state((row >> 10) & 3);
in_93[1] = four_state((row >> 8) & 3);
in_93[2] = four_state((row >> 6) & 3);
in_93[3] = four_state((row >> 4) & 3);
in_93[4] = four_state((row >> 2) & 3);
in_93[5] = four_state((row >> 0) & 3);
#1;
if (out_93 !== expected_93[row]) begin
$display("FAIL OAI222_X4 row=%d observed=%b expected=%b",row,out_93,expected_93[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/OAI22_X1.mem", expected_94);
for (row=0;row<256;row=row+1) begin
in_94[0] = four_state((row >> 6) & 3);
in_94[1] = four_state((row >> 4) & 3);
in_94[2] = four_state((row >> 2) & 3);
in_94[3] = four_state((row >> 0) & 3);
#1;
if (out_94 !== expected_94[row]) begin
$display("FAIL OAI22_X1 row=%d observed=%b expected=%b",row,out_94,expected_94[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/OAI22_X2.mem", expected_95);
for (row=0;row<256;row=row+1) begin
in_95[0] = four_state((row >> 6) & 3);
in_95[1] = four_state((row >> 4) & 3);
in_95[2] = four_state((row >> 2) & 3);
in_95[3] = four_state((row >> 0) & 3);
#1;
if (out_95 !== expected_95[row]) begin
$display("FAIL OAI22_X2 row=%d observed=%b expected=%b",row,out_95,expected_95[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/OAI22_X4.mem", expected_96);
for (row=0;row<256;row=row+1) begin
in_96[0] = four_state((row >> 6) & 3);
in_96[1] = four_state((row >> 4) & 3);
in_96[2] = four_state((row >> 2) & 3);
in_96[3] = four_state((row >> 0) & 3);
#1;
if (out_96 !== expected_96[row]) begin
$display("FAIL OAI22_X4 row=%d observed=%b expected=%b",row,out_96,expected_96[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/OAI33_X1.mem", expected_97);
for (row=0;row<4096;row=row+1) begin
in_97[0] = four_state((row >> 10) & 3);
in_97[1] = four_state((row >> 8) & 3);
in_97[2] = four_state((row >> 6) & 3);
in_97[3] = four_state((row >> 4) & 3);
in_97[4] = four_state((row >> 2) & 3);
in_97[5] = four_state((row >> 0) & 3);
#1;
if (out_97 !== expected_97[row]) begin
$display("FAIL OAI33_X1 row=%d observed=%b expected=%b",row,out_97,expected_97[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/OR2_X1.mem", expected_98);
for (row=0;row<16;row=row+1) begin
in_98[0] = four_state((row >> 2) & 3);
in_98[1] = four_state((row >> 0) & 3);
#1;
if (out_98 !== expected_98[row]) begin
$display("FAIL OR2_X1 row=%d observed=%b expected=%b",row,out_98,expected_98[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/OR2_X2.mem", expected_99);
for (row=0;row<16;row=row+1) begin
in_99[0] = four_state((row >> 2) & 3);
in_99[1] = four_state((row >> 0) & 3);
#1;
if (out_99 !== expected_99[row]) begin
$display("FAIL OR2_X2 row=%d observed=%b expected=%b",row,out_99,expected_99[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/OR2_X4.mem", expected_100);
for (row=0;row<16;row=row+1) begin
in_100[0] = four_state((row >> 2) & 3);
in_100[1] = four_state((row >> 0) & 3);
#1;
if (out_100 !== expected_100[row]) begin
$display("FAIL OR2_X4 row=%d observed=%b expected=%b",row,out_100,expected_100[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/OR3_X1.mem", expected_101);
for (row=0;row<64;row=row+1) begin
in_101[0] = four_state((row >> 4) & 3);
in_101[1] = four_state((row >> 2) & 3);
in_101[2] = four_state((row >> 0) & 3);
#1;
if (out_101 !== expected_101[row]) begin
$display("FAIL OR3_X1 row=%d observed=%b expected=%b",row,out_101,expected_101[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/OR3_X2.mem", expected_102);
for (row=0;row<64;row=row+1) begin
in_102[0] = four_state((row >> 4) & 3);
in_102[1] = four_state((row >> 2) & 3);
in_102[2] = four_state((row >> 0) & 3);
#1;
if (out_102 !== expected_102[row]) begin
$display("FAIL OR3_X2 row=%d observed=%b expected=%b",row,out_102,expected_102[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/OR3_X4.mem", expected_103);
for (row=0;row<64;row=row+1) begin
in_103[0] = four_state((row >> 4) & 3);
in_103[1] = four_state((row >> 2) & 3);
in_103[2] = four_state((row >> 0) & 3);
#1;
if (out_103 !== expected_103[row]) begin
$display("FAIL OR3_X4 row=%d observed=%b expected=%b",row,out_103,expected_103[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/OR4_X1.mem", expected_104);
for (row=0;row<256;row=row+1) begin
in_104[0] = four_state((row >> 6) & 3);
in_104[1] = four_state((row >> 4) & 3);
in_104[2] = four_state((row >> 2) & 3);
in_104[3] = four_state((row >> 0) & 3);
#1;
if (out_104 !== expected_104[row]) begin
$display("FAIL OR4_X1 row=%d observed=%b expected=%b",row,out_104,expected_104[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/OR4_X2.mem", expected_105);
for (row=0;row<256;row=row+1) begin
in_105[0] = four_state((row >> 6) & 3);
in_105[1] = four_state((row >> 4) & 3);
in_105[2] = four_state((row >> 2) & 3);
in_105[3] = four_state((row >> 0) & 3);
#1;
if (out_105 !== expected_105[row]) begin
$display("FAIL OR4_X2 row=%d observed=%b expected=%b",row,out_105,expected_105[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/OR4_X4.mem", expected_106);
for (row=0;row<256;row=row+1) begin
in_106[0] = four_state((row >> 6) & 3);
in_106[1] = four_state((row >> 4) & 3);
in_106[2] = four_state((row >> 2) & 3);
in_106[3] = four_state((row >> 0) & 3);
#1;
if (out_106 !== expected_106[row]) begin
$display("FAIL OR4_X4 row=%d observed=%b expected=%b",row,out_106,expected_106[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/TBUF_X1.mem", expected_116);
for (row=0;row<16;row=row+1) begin
in_116[0] = four_state((row >> 2) & 3);
in_116[1] = four_state((row >> 0) & 3);
#1;
if (out_116 !== expected_116[row]) begin
$display("FAIL TBUF_X1 row=%d observed=%b expected=%b",row,out_116,expected_116[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/TBUF_X16.mem", expected_117);
for (row=0;row<16;row=row+1) begin
in_117[0] = four_state((row >> 2) & 3);
in_117[1] = four_state((row >> 0) & 3);
#1;
if (out_117 !== expected_117[row]) begin
$display("FAIL TBUF_X16 row=%d observed=%b expected=%b",row,out_117,expected_117[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/TBUF_X2.mem", expected_118);
for (row=0;row<16;row=row+1) begin
in_118[0] = four_state((row >> 2) & 3);
in_118[1] = four_state((row >> 0) & 3);
#1;
if (out_118 !== expected_118[row]) begin
$display("FAIL TBUF_X2 row=%d observed=%b expected=%b",row,out_118,expected_118[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/TBUF_X4.mem", expected_119);
for (row=0;row<16;row=row+1) begin
in_119[0] = four_state((row >> 2) & 3);
in_119[1] = four_state((row >> 0) & 3);
#1;
if (out_119 !== expected_119[row]) begin
$display("FAIL TBUF_X4 row=%d observed=%b expected=%b",row,out_119,expected_119[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/TBUF_X8.mem", expected_120);
for (row=0;row<16;row=row+1) begin
in_120[0] = four_state((row >> 2) & 3);
in_120[1] = four_state((row >> 0) & 3);
#1;
if (out_120 !== expected_120[row]) begin
$display("FAIL TBUF_X8 row=%d observed=%b expected=%b",row,out_120,expected_120[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/TINV_X1.mem", expected_121);
for (row=0;row<16;row=row+1) begin
in_121[0] = four_state((row >> 2) & 3);
in_121[1] = four_state((row >> 0) & 3);
#1;
if (out_121 !== expected_121[row]) begin
$display("FAIL TINV_X1 row=%d observed=%b expected=%b",row,out_121,expected_121[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/XNOR2_X1.mem", expected_123);
for (row=0;row<16;row=row+1) begin
in_123[0] = four_state((row >> 2) & 3);
in_123[1] = four_state((row >> 0) & 3);
#1;
if (out_123 !== expected_123[row]) begin
$display("FAIL XNOR2_X1 row=%d observed=%b expected=%b",row,out_123,expected_123[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/XNOR2_X2.mem", expected_124);
for (row=0;row<16;row=row+1) begin
in_124[0] = four_state((row >> 2) & 3);
in_124[1] = four_state((row >> 0) & 3);
#1;
if (out_124 !== expected_124[row]) begin
$display("FAIL XNOR2_X2 row=%d observed=%b expected=%b",row,out_124,expected_124[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/XOR2_X1.mem", expected_125);
for (row=0;row<16;row=row+1) begin
in_125[0] = four_state((row >> 2) & 3);
in_125[1] = four_state((row >> 0) & 3);
#1;
if (out_125 !== expected_125[row]) begin
$display("FAIL XOR2_X1 row=%d observed=%b expected=%b",row,out_125,expected_125[row]); $fatal(1); end
end
$readmemb("/mnt/d/CS2420/Project/validation/results/cell_truth_table_simulation/XOR2_X2.mem", expected_126);
for (row=0;row<16;row=row+1) begin
in_126[0] = four_state((row >> 2) & 3);
in_126[1] = four_state((row >> 0) & 3);
#1;
if (out_126 !== expected_126[row]) begin
$display("FAIL XOR2_X2 row=%d observed=%b expected=%b",row,out_126,expected_126[row]); $fatal(1); end
end
$display("PASS cells=96 combinations=42732"); $finish; end
endmodule
