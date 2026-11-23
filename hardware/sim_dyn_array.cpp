// Verilator C++ harness for fp16_dyn_array: runs a whole linear layer tile by tile, cycle by cycle.
// Per tile: ROWS*ALPHA weight-fill clocks through one 16-bit chain per column, then T tokens
// streamed with the systolic skew; partial sums of one input tile feed the next tile's left edge.
// Inputs are applied while clk=0 and outputs are read just before each rising edge.
// Usage: Vfp16_dyn_array W.hex X.hex Y.hex NOUT NG T
#include "Vfp16_dyn_array.h"
#include "verilated.h"
#include <cstdio>
#include <cstdint>
#include <cstdlib>
#include <vector>

#ifndef ALPHA
#define ALPHA 4
#endif
#ifndef ROWS
#define ROWS 16
#endif
#ifndef COLS
#define COLS 16
#endif
static const int EDGE_LAT = (ALPHA > 1 ? 2 : 0);

template <class W> static void set16(W& w, int lane, uint16_t v) {
    uint32_t& word = w[lane / 2];
    int sh = (lane % 2) * 16;
    word = (word & ~(0xFFFFu << sh)) | (uint32_t(v) << sh);
}

static std::vector<uint32_t> readhex(const char* path) {
    std::vector<uint32_t> v;
    FILE* f = fopen(path, "r");
    if (!f) { fprintf(stderr, "cannot open %s\n", path); exit(1); }
    unsigned x;
    while (fscanf(f, "%x", &x) == 1) v.push_back(x);
    fclose(f);
    return v;
}

int main(int argc, char** argv) {
    if (argc < 7) { fprintf(stderr, "usage: W X Y NOUT NG T\n"); return 1; }
    Verilated::commandArgs(argc, argv);
    std::vector<uint32_t> Wm = readhex(argv[1]), Xm = readhex(argv[2]);
    const long NOUT = atol(argv[4]), NG = atol(argv[5]), T = atol(argv[6]);
    if ((long)Wm.size() != NOUT * NG * ALPHA || (long)Xm.size() != NG * ALPHA * T || NOUT % ROWS || NG % COLS) {
        fprintf(stderr, "bad shape\n"); return 1;
    }
    std::vector<uint32_t> Ym(NOUT * T, 0);
    Vfp16_dyn_array* top = new Vfp16_dyn_array;
    long long cyc = 0, load_cycles = 0, stream_cycles = 0, tiles = 0;
    auto tick = [&]() { top->clk = 1; top->eval(); top->clk = 0; top->eval(); cyc++; };
    top->clk = 0; top->rst = 1; top->load_en = 0; top->eval();
    for (int i = 0; i < 3; i++) tick();
    top->rst = 0; top->eval();
    for (long rt = 0; rt < NOUT / ROWS; rt++) {
        for (long ct = 0; ct < NG / COLS; ct++) {
            top->load_en = 1;
            for (int k = 0; k < ROWS * ALPHA; k++) {
                int p = ROWS * ALPHA - 1 - k, r = p / ALPHA, a = p % ALPHA;
                for (int c = 0; c < COLS; c++)
                    set16(top->load_words, c, Wm[((rt * ROWS + r) * NG + ct * COLS + c) * ALPHA + a]);
                top->eval(); tick(); load_cycles++;
            }
            top->load_en = 0;
            for (int c = 0; c < COLS; c++) set16(top->load_words, c, 0);
            for (long k = 0; k < T + ROWS + COLS + EDGE_LAT; k++) {
                for (int c = 0; c < COLS; c++) {
                    long j = k - c;
                    for (int a = 0; a < ALPHA; a++)
                        set16(top->bottom_x, c * ALPHA + a,
                              (j >= 0 && j < T) ? Xm[((ct * COLS + c) * ALPHA + a) * T + j] : 0);
                }
                for (int r = 0; r < ROWS; r++) {
                    long o = rt * ROWS + r;
                    long j = k - r - EDGE_LAT;
                    top->left_sums[r] = (j >= 0 && j < T) ? Ym[o * T + j] : 0;
                }
                top->eval();
                for (int r = 0; r < ROWS; r++) {           // registered outputs: result of token j leaves row r
                    long j = k - r - COLS - EDGE_LAT;
                    if (j >= 0 && j < T) Ym[(rt * ROWS + r) * T + j] = top->right_sums[r];
                }
                tick(); stream_cycles++;
            }
            tiles++;
        }
    }
    FILE* f = fopen(argv[3], "w");
    for (long i = 0; i < NOUT * T; i++) fprintf(f, "%08x\n", Ym[i]);
    fclose(f);
    printf("ARRAY ALPHA=%d ROWS=%d COLS=%d NOUT=%ld NG=%ld T=%ld tiles=%lld load_cycles=%lld stream_cycles=%lld total_cycles=%lld\n",
           ALPHA, ROWS, COLS, NOUT, NG, T, tiles, load_cycles, stream_cycles, load_cycles + stream_cycles);
    top->final(); delete top;
    return 0;
}
