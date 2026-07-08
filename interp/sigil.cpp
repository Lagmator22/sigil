// SIGIL signed interpreter: executes a pure-data threaded-gadget program (.stp).
//
// This is the "sign the interpreter, not the code" core. All machine code lives
// here, as pre-compiled gadgets. A lifted program is pure DATA (a table of
// micro-ops with branch targets already resolved to program indices), so the
// interpreter never disassembles x86 at runtime and never creates an executable
// page. Dispatch is GNU computed-goto direct threading (the iSH technique):
// each instruction's handler ends by jumping straight to the next handler
// through a data table of label addresses. No JIT, App-Store-legal by
// construction.
//
// CLI:  sigil program.stp <arg0>
//   arg0 -> RCX (Win64 first integer arg). On RET, prints EAX (int32) + newline.
//   exit 0 ok, 2 UNSUP micro-op, 3 runaway/pc-out-of-range, 4 divide-by-zero.
//
// Scope: 32-bit GPR integer subset (Phase-1 kernels). Memory/SSE: TODO.

#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>

struct Instr {
    int op, dst, src, target;
    long long imm;
    int src2, scale;   // LEA only: effective addr = base(src) + index(src2)*scale + disp(imm)
};

// micro-op ids -- MUST match analyzer/lift.py's OPS table
enum {
    NOP = 0, MOV_RI, MOV_RR, ADD_RI, ADD_RR, SUB_RI, SUB_RR, IMUL_RR,
    CMP_RI, CMP_RR, TEST_RR, CLTD, IDIV_R, JMP, JE, JNE, JLE, JG, JL, JGE,
    RET, UNSUP, XOR_RR, AND_RR, OR_RR, LEA, INC_R, DEC_R, NEG_R, SHL_RI,
    SAR_RI, MOVZX_RR, MOVSXD_RR,
    // fused superinstructions (SIGIL2, emitted by optimizer/superblock.py):
    // one dispatch instead of two on every compare-and-branch. Flags are still
    // fully written so a second jcc chained off the same cmp stays correct.
    CMPRI_JE, CMPRI_JNE, CMPRI_JLE, CMPRI_JG, CMPRI_JL, CMPRI_JGE,
    CMPRR_JE, CMPRR_JNE, CMPRR_JLE, CMPRR_JG, CMPRR_JL, CMPRR_JGE,
    TESTRR_JE, TESTRR_JNE, DEC_JNZ,
    JS, JNS,   // sign-flag branches (x < 0 / x >= 0 after test)
    N_OPS
};

static bool getline_nonblank(std::ifstream& f, std::string& out) {
    while (std::getline(f, out)) {
        // trim leading whitespace; skip blank lines
        size_t p = out.find_first_not_of(" \t\r\n");
        if (p != std::string::npos) { out = out.substr(p); return true; }
    }
    return false;
}

static bool load_stp(const char* path, std::vector<Instr>& prog, size_t& entry) {
    std::ifstream f(path);
    if (!f) { fprintf(stderr, "sigil: cannot open %s\n", path); return false; }
    std::string line;

    if (!getline_nonblank(f, line) ||
        (line.rfind("SIGIL1", 0) != 0 && line.rfind("SIGIL2", 0) != 0)) {
        fprintf(stderr, "sigil: bad magic (expected SIGIL1 or SIGIL2)\n");
        return false;
    }
    long long ecount = -1, entry_ll = -1;
    if (getline_nonblank(f, line)) {
        std::istringstream s(line);
        std::string k; s >> k >> entry_ll;
        if (k != "entry") { fprintf(stderr, "sigil: expected 'entry'\n"); return false; }
    }
    if (getline_nonblank(f, line)) {
        std::istringstream s(line);
        std::string k; s >> k >> ecount;
        if (k != "count") { fprintf(stderr, "sigil: expected 'count'\n"); return false; }
    }
    entry = (size_t)entry_ll;
    prog.reserve(ecount > 0 ? ecount : 16);
    for (long long i = 0; i < ecount; i++) {
        if (!getline_nonblank(f, line)) {
            fprintf(stderr, "sigil: truncated program (%lld/%lld)\n", i, ecount);
            return false;
        }
        // parse 7 leading ints; a trailing "\t; comment" is ignored by >>.
        // src2/scale are LEA-only; older 5-field lines leave them 0 -> scale
        // is normalized to 1 below so it's never a bogus zero.
        std::istringstream s(line);
        Instr in{};
        in.scale = 1;
        s >> in.op >> in.dst >> in.src >> in.imm >> in.target;
        if (s.fail()) { fprintf(stderr, "sigil: parse error at %lld\n", i); return false; }
        s >> in.src2 >> in.scale;   // may fail on 5-field lines; that's fine
        if (in.scale == 0) in.scale = 1;
        if (in.op < 0 || in.op >= N_OPS) { fprintf(stderr, "sigil: bad op %d\n", in.op); return false; }
        prog.push_back(in);
    }
    // Validate every branch target once, here, so the hot loop never has to.
    // The program is data; nothing can change these at runtime.
    for (size_t i = 0; i < prog.size(); i++) {
        int op = prog[i].op;
        if ((op >= JMP && op <= JGE) || (op >= CMPRI_JE && op <= JNS)) {
            if (prog[i].target < 0 || (size_t)prog[i].target >= prog.size()) {
                fprintf(stderr, "sigil: branch target out of range at %zu\n", i);
                return false;
            }
        }
    }
    return true;
}

#define R32(i)      ((uint32_t)regs[(i)])
#define SET32(i, v) (regs[(i)] = (uint32_t)(v))   // 32-bit write zero-extends

struct Flags { int zf, sf, of, cf; };
static inline void sub_flags(uint32_t a, uint32_t b, Flags& f) {
    uint32_t r = a - b;
    f.zf = (r == 0); f.sf = (r >> 31) & 1;
    f.cf = (a < b);
    f.of = (((a ^ b) & (a ^ r)) >> 31) & 1;
}
static inline void add_flags(uint32_t a, uint32_t b, Flags& f) {
    uint32_t r = a + b;
    f.zf = (r == 0); f.sf = (r >> 31) & 1;
    f.cf = (r < a);
    f.of = ((~(a ^ b) & (a ^ r)) >> 31) & 1;
}
static inline void logic_flags(uint32_t r, Flags& f) {
    f.zf = (r == 0); f.sf = (r >> 31) & 1; f.cf = 0; f.of = 0;
}

// Threaded form of an instruction: handler address inline (one indirection per
// dispatch instead of two parallel arrays), branch target pre-resolved to a
// node pointer. Built once at run() entry from the validated program.
struct TInstr {
    const void* handler;
    const TInstr* tgt;
    int dst, src, src2, scale;
    long long imm;
};

static int run(const std::vector<Instr>& prog, size_t entry, long long arg0, bool stats) {
    const size_t N = prog.size();
    // label table: gadget[op] is where that micro-op is handled (direct threading)
    static const void* const gadget[N_OPS] = {
        &&G_NOP, &&G_MOV_RI, &&G_MOV_RR, &&G_ADD_RI, &&G_ADD_RR, &&G_SUB_RI,
        &&G_SUB_RR, &&G_IMUL_RR, &&G_CMP_RI, &&G_CMP_RR, &&G_TEST_RR, &&G_CLTD,
        &&G_IDIV_R, &&G_JMP, &&G_JE, &&G_JNE, &&G_JLE, &&G_JG, &&G_JL, &&G_JGE,
        &&G_RET, &&G_UNSUP, &&G_XOR_RR, &&G_AND_RR, &&G_OR_RR, &&G_LEA,
        &&G_INC_R, &&G_DEC_R, &&G_NEG_R, &&G_SHL_RI, &&G_SAR_RI, &&G_MOVZX_RR,
        &&G_MOVSXD_RR,
        &&G_CMPRI_JE, &&G_CMPRI_JNE, &&G_CMPRI_JLE, &&G_CMPRI_JG,
        &&G_CMPRI_JL, &&G_CMPRI_JGE,
        &&G_CMPRR_JE, &&G_CMPRR_JNE, &&G_CMPRR_JLE, &&G_CMPRR_JG,
        &&G_CMPRR_JL, &&G_CMPRR_JGE,
        &&G_TESTRR_JE, &&G_TESTRR_JNE, &&G_DEC_JNZ,
        &&G_JS, &&G_JNS,
    };
    // Build the threaded program. One extra sentinel at the end so a
    // straight-line gadget can always fall through to ip+1 without a bounds
    // check: falling off the end lands on UNSUP instead of out-of-bounds.
    std::vector<TInstr> tp(N + 1);
    for (size_t i = 0; i < N; i++) {
        const Instr& in = prog[i];
        tp[i].handler = gadget[in.op];
        tp[i].tgt = &tp[in.target >= 0 && (size_t)in.target < N ? (size_t)in.target : N];
        tp[i].dst = in.dst; tp[i].src = in.src;
        tp[i].src2 = in.src2; tp[i].scale = in.scale;
        tp[i].imm = in.imm;
    }
    tp[N].handler = gadget[UNSUP];
    tp[N].tgt = &tp[N];

    uint64_t regs[16] = {0};
    Flags fl = {0, 0, 0, 0};
    regs[1] = (uint64_t)arg0;             // RCX = Win64 first integer arg
    regs[4] = 0x00007ffffff00000ULL;      // plausible RSP (no memory ops yet)

    const TInstr* const base = tp.data();
    const TInstr* ip = base + entry;
    long long steps = 0;
    // Runaway guard: every loop must cross a branch, so decrementing fuel only
    // in branch gadgets still bounds total execution; straight-line code is
    // finite by construction (sentinel-terminated).
    long long fuel = 1000000000LL;
    auto t0 = std::chrono::steady_clock::now();

    // NEXT: straight-line dispatch (no checks). BRANCH_TO: control transfer
    // (fuel-checked). steps is a plain register increment kept for --stats.
#define NEXT()                                                                 \
    do { steps++; ip++; goto *ip->handler; } while (0)
#define BRANCH_TO(node)                                                        \
    do {                                                                       \
        steps++;                                                               \
        if (--fuel <= 0) { fprintf(stderr, "sigil: step cap hit\n"); return 3; } \
        ip = (node); goto *ip->handler;                                        \
    } while (0)
#define I (*ip)

    goto *ip->handler;

G_NOP:       NEXT();
G_MOV_RI:    SET32(I.dst, (uint32_t)I.imm); NEXT();
G_MOV_RR:    SET32(I.dst, R32(I.src)); NEXT();
G_ADD_RI:    { uint32_t a = R32(I.dst), b = (uint32_t)I.imm; add_flags(a, b, fl); SET32(I.dst, a + b); } NEXT();
G_ADD_RR:    { uint32_t a = R32(I.dst), b = R32(I.src);      add_flags(a, b, fl); SET32(I.dst, a + b); } NEXT();
G_SUB_RI:    { uint32_t a = R32(I.dst), b = (uint32_t)I.imm; sub_flags(a, b, fl); SET32(I.dst, a - b); } NEXT();
G_SUB_RR:    { uint32_t a = R32(I.dst), b = R32(I.src);      sub_flags(a, b, fl); SET32(I.dst, a - b); } NEXT();
G_IMUL_RR:   { int32_t a = (int32_t)R32(I.dst), b = (int32_t)R32(I.src);
               int64_t full = (int64_t)a * (int64_t)b;
               int32_t r = (int32_t)full;
               fl.of = fl.cf = (full != (int64_t)r);   // x86: OF=CF=1 on 32-bit overflow
               fl.zf = (r == 0); fl.sf = ((uint32_t)r >> 31) & 1;  // x86 leaves these undefined
               SET32(I.dst, (uint32_t)r); } NEXT();
G_CMP_RI:    { uint32_t a = R32(I.dst), b = (uint32_t)I.imm; sub_flags(a, b, fl); } NEXT();
G_CMP_RR:    { uint32_t a = R32(I.dst), b = R32(I.src);      sub_flags(a, b, fl); } NEXT();
G_TEST_RR:   { logic_flags(R32(I.dst) & R32(I.src), fl); } NEXT();
G_CLTD:      SET32(2, ((int32_t)R32(0) < 0) ? 0xFFFFFFFFu : 0u); NEXT();
G_IDIV_R:    { int64_t dividend = ((int64_t)(int32_t)R32(2) << 32) | (uint32_t)R32(0);
               int32_t d = (int32_t)R32(I.src);
               if (d == 0) { fprintf(stderr, "sigil: divide by zero\n"); return 4; }
               int32_t q = (int32_t)(dividend / d), rem = (int32_t)(dividend % d);
               SET32(0, (uint32_t)q); SET32(2, (uint32_t)rem); } NEXT();
G_JMP:       BRANCH_TO(I.tgt);
G_JE:        BRANCH_TO(fl.zf ? I.tgt : ip + 1);
G_JNE:       BRANCH_TO(!fl.zf ? I.tgt : ip + 1);
G_JLE:       BRANCH_TO((fl.zf || (fl.sf != fl.of)) ? I.tgt : ip + 1);
G_JG:        BRANCH_TO((!fl.zf && (fl.sf == fl.of)) ? I.tgt : ip + 1);
G_JL:        BRANCH_TO((fl.sf != fl.of) ? I.tgt : ip + 1);
G_JGE:       BRANCH_TO((fl.sf == fl.of) ? I.tgt : ip + 1);
G_JS:        BRANCH_TO(fl.sf ? I.tgt : ip + 1);
G_JNS:       BRANCH_TO(!fl.sf ? I.tgt : ip + 1);
G_XOR_RR:    { uint32_t r = R32(I.dst) ^ R32(I.src); logic_flags(r, fl); SET32(I.dst, r); } NEXT();
G_AND_RR:    { uint32_t r = R32(I.dst) & R32(I.src); logic_flags(r, fl); SET32(I.dst, r); } NEXT();
G_OR_RR:     { uint32_t r = R32(I.dst) | R32(I.src); logic_flags(r, fl); SET32(I.dst, r); } NEXT();
G_INC_R:     { uint32_t a = R32(I.dst), r = a + 1; fl.zf = (r == 0); fl.sf = (r >> 31) & 1;
               fl.of = (a == 0x7FFFFFFFu); SET32(I.dst, r); } NEXT();  // CF preserved
G_DEC_R:     { uint32_t a = R32(I.dst), r = a - 1; fl.zf = (r == 0); fl.sf = (r >> 31) & 1;
               fl.of = (a == 0x80000000u); SET32(I.dst, r); } NEXT();
G_NEG_R:     { uint32_t a = R32(I.dst); sub_flags(0, a, fl); SET32(I.dst, (uint32_t)(-(int32_t)a)); } NEXT();
G_SHL_RI:    { uint32_t a = R32(I.dst); int s = I.imm & 31; uint32_t r = a << s;
               if (s) fl.cf = (a >> (32 - s)) & 1;      // x86: CF = last bit shifted out
               fl.zf = (r == 0); fl.sf = (r >> 31) & 1; SET32(I.dst, r); } NEXT();
G_SAR_RI:    { uint32_t a = R32(I.dst); int s = I.imm & 31; uint32_t r = (uint32_t)((int32_t)a >> s);
               fl.zf = (r == 0); fl.sf = (r >> 31) & 1; SET32(I.dst, r); } NEXT();
G_MOVZX_RR:  // imm = source width in bits (8 or 16); 0 from old .stp means 8
             SET32(I.dst, R32(I.src) & ((I.imm == 16) ? 0xFFFFu : 0xFFu)); NEXT();
G_MOVSXD_RR: regs[I.dst] = (uint64_t)(int64_t)(int32_t)R32(I.src); NEXT();  // full 64-bit write

G_RET:       steps++;
             if (stats) {
                 auto t1 = std::chrono::steady_clock::now();
                 double ms = std::chrono::duration<double, std::milli>(t1 - t0).count();
                 double mips = ms > 0 ? (steps / 1000.0) / ms : 0.0;
                 fprintf(stderr, "sigil: %lld micro-ops in %.3f ms = %.1f M micro-ops/s "
                         "(direct-threaded dispatch)\n", steps, ms, mips);
             }
             printf("%d\n", (int32_t)R32(0)); return 0;
G_LEA:       { // effective address arithmetic, no flags touched, no memory read.
               // 64-bit address components; 32-bit dst truncates+zero-extends.
               int64_t addr = I.imm;                                   // disp
               if (I.src  >= 0) addr += (int64_t)regs[I.src];          // base
               if (I.src2 >= 0) addr += (int64_t)regs[I.src2] * I.scale; // index*scale
               SET32(I.dst, (uint32_t)addr);   // TODO: 64-bit-dst LEA needs a size flag
             } NEXT();
// Fused compare-and-branch gadgets: the flag-setter's work + the jcc's
// transfer in one dispatch. Flags are written exactly as the unfused pair
// would, so any second jcc reading the same cmp remains correct.
G_CMPRI_JE:  { uint32_t a = R32(I.dst), b = (uint32_t)I.imm; sub_flags(a, b, fl);
               BRANCH_TO(fl.zf ? I.tgt : ip + 1); }
G_CMPRI_JNE: { uint32_t a = R32(I.dst), b = (uint32_t)I.imm; sub_flags(a, b, fl);
               BRANCH_TO(!fl.zf ? I.tgt : ip + 1); }
G_CMPRI_JLE: { uint32_t a = R32(I.dst), b = (uint32_t)I.imm; sub_flags(a, b, fl);
               BRANCH_TO((fl.zf || (fl.sf != fl.of)) ? I.tgt : ip + 1); }
G_CMPRI_JG:  { uint32_t a = R32(I.dst), b = (uint32_t)I.imm; sub_flags(a, b, fl);
               BRANCH_TO((!fl.zf && (fl.sf == fl.of)) ? I.tgt : ip + 1); }
G_CMPRI_JL:  { uint32_t a = R32(I.dst), b = (uint32_t)I.imm; sub_flags(a, b, fl);
               BRANCH_TO((fl.sf != fl.of) ? I.tgt : ip + 1); }
G_CMPRI_JGE: { uint32_t a = R32(I.dst), b = (uint32_t)I.imm; sub_flags(a, b, fl);
               BRANCH_TO((fl.sf == fl.of) ? I.tgt : ip + 1); }
G_CMPRR_JE:  { uint32_t a = R32(I.dst), b = R32(I.src); sub_flags(a, b, fl);
               BRANCH_TO(fl.zf ? I.tgt : ip + 1); }
G_CMPRR_JNE: { uint32_t a = R32(I.dst), b = R32(I.src); sub_flags(a, b, fl);
               BRANCH_TO(!fl.zf ? I.tgt : ip + 1); }
G_CMPRR_JLE: { uint32_t a = R32(I.dst), b = R32(I.src); sub_flags(a, b, fl);
               BRANCH_TO((fl.zf || (fl.sf != fl.of)) ? I.tgt : ip + 1); }
G_CMPRR_JG:  { uint32_t a = R32(I.dst), b = R32(I.src); sub_flags(a, b, fl);
               BRANCH_TO((!fl.zf && (fl.sf == fl.of)) ? I.tgt : ip + 1); }
G_CMPRR_JL:  { uint32_t a = R32(I.dst), b = R32(I.src); sub_flags(a, b, fl);
               BRANCH_TO((fl.sf != fl.of) ? I.tgt : ip + 1); }
G_CMPRR_JGE: { uint32_t a = R32(I.dst), b = R32(I.src); sub_flags(a, b, fl);
               BRANCH_TO((fl.sf == fl.of) ? I.tgt : ip + 1); }
G_TESTRR_JE: { logic_flags(R32(I.dst) & R32(I.src), fl);
               BRANCH_TO(fl.zf ? I.tgt : ip + 1); }
G_TESTRR_JNE:{ logic_flags(R32(I.dst) & R32(I.src), fl);
               BRANCH_TO(!fl.zf ? I.tgt : ip + 1); }
G_DEC_JNZ:   { uint32_t a = R32(I.dst), r = a - 1; fl.zf = (r == 0); fl.sf = (r >> 31) & 1;
               fl.of = (a == 0x80000000u); SET32(I.dst, r);   // CF preserved (dec semantics)
               BRANCH_TO(!fl.zf ? I.tgt : ip + 1); }

G_UNSUP:     fprintf(stderr, "sigil: UNSUP at %td\n", ip - base); return 2;

#undef I
#undef BRANCH_TO
#undef NEXT
}

int main(int argc, char** argv) {
    bool stats = false;
    const char* path = nullptr;
    const char* arg0s = nullptr;
    for (int i = 1; i < argc; i++) {
        if (std::string(argv[i]) == "--stats") stats = true;
        else if (!path) path = argv[i];
        else if (!arg0s) arg0s = argv[i];
    }
    if (!path || !arg0s) {
        fprintf(stderr, "usage: %s [--stats] program.stp <arg0>\n", argv[0]);
        return 1;
    }
    std::vector<Instr> prog;
    size_t entry = 0;
    if (!load_stp(path, prog, entry)) return 1;
    long long arg0 = strtoll(arg0s, nullptr, 0);
    if (entry >= prog.size()) { fprintf(stderr, "sigil: entry out of range\n"); return 1; }
    return run(prog, entry, arg0, stats);
}
