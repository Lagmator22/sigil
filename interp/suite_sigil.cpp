// SIGIL3 threaded interpreter + suite runner ("suite_sigil").
//
// Loads a lifted .sg3 program (pure data, produced by analyzer/lift_x64.py from
// the very x86_64 Mach-O that Rosetta 2 runs) and executes kernels with
// computed-goto, pointer-threaded dispatch. No executable memory is ever
// created: the only mmaps are PROT_READ|PROT_WRITE (guest image, guest stack).
// Every gadget is a one-line call into the shared semantics in
// sigil_semantics.h -- that header is the single definition of what each
// micro-op means, and is what a static recompiler reuses.
//
// CLI (same as the native runners):
//   suite_sigil [--prog F.sg3] --list
//   suite_sigil [--prog F.sg3] [--stats] [--profile OUT] [--trace] <kernel> <n> <seed>
//   suite_sigil [--prog F.sg3] --bench <kernel> <n> <seed> <reps>

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
#include <algorithm>
#include <chrono>
#include <map>
#include <sys/mman.h>
#include <unistd.h>
#include <mach-o/dyld.h>
#include <libgen.h>

#include "sigil_semantics.h"
#include "../bench/suite/harness.h"
#include "../bench/suite/registry.h"

// ---- op ids from sigil_ops.def ------------------------------------------
enum {
#define SG(n)  OP_##n,
#define SGW(n) OP_##n,
#define SGC(n) OP_##n,
#include "sigil_ops.def"
#undef SG
#undef SGW
#undef SGC
    N_FAM
};
static const char *const OPNAME[N_FAM] = {
#define SG(n)  #n,
#define SGW(n) #n,
#define SGC(n) #n,
#include "sigil_ops.def"
#undef SG
#undef SGW
#undef SGC
};
static const bool OP_WIDTHED[N_FAM] = {
#define SG(n)  false,
#define SGW(n) true,
#define SGC(n) false,
#include "sigil_ops.def"
#undef SG
#undef SGW
#undef SGC
};

static inline int widx(int w) { return w == 1 ? 0 : w == 2 ? 1 : w == 4 ? 2 : 3; }

// ---- threaded program ------------------------------------------------------
struct TI {
    const void *h;      // gadget address (direct threading)
    const TI *tgt;      // resolved branch/call target
    sg_insn in;         // the record; gadgets pass &in to the shared semantics
    uint32_t key;       // op*4 + width index (profiling only)
};

struct Program {
    std::vector<sg_insn> insns;
    std::vector<uint64_t> addrs;
    std::vector<std::string> strs;
    std::vector<std::vector<uint32_t>> tables;
    std::map<std::string, uint32_t> entries;
    uint64_t lo = 0, hi = 0, text_lo = 0, text_hi = 0;
    uint8_t *image = nullptr;     // guest image (host memory)
    uint64_t delta = 0;           // host address = guest VA + delta
    std::vector<int32_t> codemap; // (va - map_lo) -> insn index + 1
    uint64_t map_lo = 0, map_hi = 0;
    std::vector<TI> tp;           // threaded program (+1 sentinel)
};

static Program P;
static const TI *g_fault_ip = nullptr;

extern "C" void sg_fatal(const char *msg) {
    fprintf(stderr, "sigil: FATAL: %s", msg);
    if (g_fault_ip && !P.tp.empty()) {
        size_t i = g_fault_ip - P.tp.data();
        if (i < P.addrs.size()) fprintf(stderr, " (micro-op %zu, guest 0x%llx)", i, (unsigned long long)P.addrs[i]);
    }
    fprintf(stderr, "\n");
    fflush(stdout);
    _exit(70);
}

struct Reader {
    const uint8_t *p, *end;
    template <class T> T get() {
        if (p + sizeof(T) > end) { fprintf(stderr, "sigil: truncated program file\n"); exit(1); }
        T v; memcpy(&v, p, sizeof(T)); p += sizeof(T); return v;
    }
    const uint8_t *bytes(size_t n) {
        if (p + n > end) { fprintf(stderr, "sigil: truncated program file\n"); exit(1); }
        const uint8_t *r = p; p += n; return r;
    }
};

static void load_program(const char *path) {
    FILE *f = fopen(path, "rb");
    if (!f) { fprintf(stderr, "sigil: cannot open %s\n", path); exit(1); }
    fseek(f, 0, SEEK_END); long sz = ftell(f); fseek(f, 0, SEEK_SET);
    std::vector<uint8_t> buf(sz);
    if (fread(buf.data(), 1, sz, f) != (size_t)sz) { fprintf(stderr, "sigil: read error\n"); exit(1); }
    fclose(f);
    Reader r{buf.data(), buf.data() + sz};
    if (memcmp(r.bytes(8), "SIGIL3\0\0", 8) != 0) { fprintf(stderr, "sigil: bad magic (expected SIGIL3)\n"); exit(1); }
    uint32_t ver = r.get<uint32_t>(), n = r.get<uint32_t>(), nent = r.get<uint32_t>(), nseg = r.get<uint32_t>(),
             ntab = r.get<uint32_t>(), nstr = r.get<uint32_t>(), nmap = r.get<uint32_t>();
    if (ver != 3) { fprintf(stderr, "sigil: unsupported version %u\n", ver); exit(1); }
    P.lo = r.get<uint64_t>(); P.hi = r.get<uint64_t>(); P.text_lo = r.get<uint64_t>(); P.text_hi = r.get<uint64_t>();
    static_assert(sizeof(sg_insn) == 32, "sg_insn layout");
    P.insns.resize(n);
    memcpy(P.insns.data(), r.bytes((size_t)n * 32), (size_t)n * 32);
    P.addrs.resize(n);
    memcpy(P.addrs.data(), r.bytes((size_t)n * 8), (size_t)n * 8);
    for (uint32_t i = 0; i < nent; i++) {
        uint32_t len = r.get<uint32_t>();
        std::string name((const char *)r.bytes(len), len);
        P.entries[name] = r.get<uint32_t>();
    }
    // guest image: one RW (never executable) mapping preserving relative layout
    size_t span = (size_t)(P.hi - P.lo);
    void *m = mmap(nullptr, span, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0);
    if (m == MAP_FAILED) { perror("mmap image"); exit(1); }
    P.image = (uint8_t *)m;
    P.delta = (uint64_t)m - P.lo;
    for (uint32_t i = 0; i < nseg; i++) {
        uint64_t va = r.get<uint64_t>(), msz = r.get<uint64_t>(), fsz = r.get<uint64_t>();
        const uint8_t *d = r.bytes(fsz);
        if (va < P.lo || va + msz > P.hi || fsz > msz) { fprintf(stderr, "sigil: bad segment\n"); exit(1); }
        memcpy(P.image + (va - P.lo), d, fsz);
    }
    {   // dyld rebases: slots hold preferred-base VAs; add the image delta (pure data relocation)
        uint32_t nrb = r.get<uint32_t>();
        for (uint32_t i = 0; i < nrb; i++) {
            uint64_t slot = r.get<uint64_t>();
            if (slot < P.lo || slot + 8 > P.hi) { fprintf(stderr, "sigil: bad rebase slot\n"); exit(1); }
            uint64_t v; memcpy(&v, P.image + (slot - P.lo), 8); v += P.delta; memcpy(P.image + (slot - P.lo), &v, 8);
        }
        uint32_t nb = r.get<uint32_t>();                       // binds (imports): left zero; any use traps
        for (uint32_t i = 0; i < nb; i++) { r.get<uint64_t>(); r.get<uint32_t>(); }
    }
    P.tables.resize(ntab);
    for (uint32_t i = 0; i < ntab; i++) {
        uint32_t c = r.get<uint32_t>();
        P.tables[i].resize(c);
        for (uint32_t k = 0; k < c; k++) P.tables[i][k] = r.get<uint32_t>();
    }
    for (uint32_t i = 0; i < nstr; i++) {
        uint32_t len = r.get<uint32_t>();
        P.strs.emplace_back((const char *)r.bytes(len), len);
    }
    std::vector<std::pair<uint64_t, uint32_t>> mp(nmap);
    for (uint32_t i = 0; i < nmap; i++) { mp[i].first = r.get<uint64_t>(); mp[i].second = r.get<uint32_t>(); }
    if (!mp.empty()) {
        P.map_lo = mp.front().first; P.map_hi = mp.back().first + 1;
        for (auto &e : mp) { P.map_lo = std::min(P.map_lo, e.first); P.map_hi = std::max(P.map_hi, e.first + 1); }
        P.codemap.assign((size_t)(P.map_hi - P.map_lo), 0);
        for (auto &e : mp) P.codemap[e.first - P.map_lo] = (int32_t)e.second + 1;
    }
    // data relocations + validation (program is data; check it once, here)
    for (uint32_t i = 0; i < n; i++) {
        sg_insn &in = P.insns[i];
        if (in.op >= N_FAM) { fprintf(stderr, "sigil: bad op %u at %u\n", in.op, i); exit(1); }
        if (in.flags & SG_F_DISP_RELOC) in.disp += (int64_t)P.delta;
        if (in.flags & SG_F_IMM_RELOC) in.imm += (int64_t)P.delta;
        bool wok = in.w == 0 || in.w == 1 || in.w == 2 || in.w == 4 || in.w == 8;
        if (!wok || in.d >= 28 || in.d == SG_R_ZERO || in.s >= 28 || in.base > 16 || in.idx > 16 ||
            !(in.scale == 1 || in.scale == 2 || in.scale == 4 || in.scale == 8) || in.cc > 15) {
            fprintf(stderr, "sigil: malformed record %u\n", i); exit(1);
        }
        if ((in.op == OP_JMP || in.op == OP_JCC || in.op == OP_CALL_D) && (in.tgt < 0 || (uint32_t)in.tgt >= n)) {
            fprintf(stderr, "sigil: branch target out of range at %u\n", i); exit(1);
        }
        if (in.op == OP_UNSUP && (uint64_t)in.imm >= P.strs.size()) { fprintf(stderr, "sigil: bad UNSUP at %u\n", i); exit(1); }
        if ((in.op == OP_JMP_IND_R || in.op == OP_JMP_IND_M) && in.tgt >= (int32_t)ntab) {
            fprintf(stderr, "sigil: bad jump table id at %u\n", i); exit(1);
        }
    }
}

// ---- execution -----------------------------------------------------------
enum Mode { M_PLAIN = 0, M_PROF = 1, M_TRACE = 2 };

struct Prof {
    std::vector<uint64_t> rec;     // per micro-op record
    std::vector<uint64_t> pair;    // key x key
    uint64_t total = 0;
    uint32_t prev = 0;
};
static Prof g_prof;
static const uint32_t NKEY = N_FAM * 4;

static const void *g_gtab[N_FAM][4];
static const void *g_jcc[16];
static int g_gtab_mode = -1;

static const uint64_t SENTINEL = 0xDEAD0000DEAD0000ull;

template <int MODE>
static uint64_t run(const TI *entry, sg_state &S, bool init_only) {
    static const void *const gtab[N_FAM][4] = {
#define SG(n)  { &&G_##n, &&G_##n, &&G_##n, &&G_##n },
#define SGW(n) { &&G_##n##_1, &&G_##n##_2, &&G_##n##_4, &&G_##n##_8 },
#define SGC(n) { &&G_##n, &&G_##n, &&G_##n, &&G_##n },
#include "sigil_ops.def"
#undef SG
#undef SGW
#undef SGC
    };
    static const void *const jcc[16] = {
        &&G_JCC_0, &&G_JCC_1, &&G_JCC_2, &&G_JCC_3, &&G_JCC_4, &&G_JCC_5, &&G_JCC_6, &&G_JCC_7,
        &&G_JCC_8, &&G_JCC_9, &&G_JCC_10, &&G_JCC_11, &&G_JCC_12, &&G_JCC_13, &&G_JCC_14, &&G_JCC_15 };
    if (init_only) {
        memcpy(g_gtab, gtab, sizeof gtab); memcpy(g_jcc, jcc, sizeof jcc); g_gtab_mode = MODE;
        return 0;
    }
    const TI *const base = P.tp.data();
    const TI *ip = entry;
    const int64_t delta = (int64_t)P.delta;

#define DISPATCH()  goto *ip->h
#define NEXT()      do { ip++; DISPATCH(); } while (0)
#define PRE()                                                                              \
    do {                                                                                   \
        if (MODE == M_PROF) {                                                              \
            g_prof.total++; g_prof.rec[ip - base]++;                                       \
            g_prof.pair[(size_t)g_prof.prev * NKEY + ip->key]++; g_prof.prev = ip->key;    \
        } else if (MODE == M_TRACE) {                                                      \
            fprintf(stderr, "T %zu %llx %-10s", (size_t)(ip - base), (unsigned long long)P.addrs[ip - base], OPNAME[ip->in.op]); \
            for (int q = 0; q < 16; q++) fprintf(stderr, " %llx", (unsigned long long)S.r[q]); \
            fprintf(stderr, " | c%d z%d s%d o%d p%d\n", S.cf, S.zf, S.sf, S.of, sg_pf(&S));    \
        }                                                                                  \
    } while (0)
#define LOOKUP(va_host, out)                                                               \
    do {                                                                                   \
        uint64_t va_ = (uint64_t)(va_host) - (uint64_t)delta;                              \
        if (va_ - P.map_lo >= P.map_hi - P.map_lo || P.codemap[va_ - P.map_lo] == 0)       \
            { g_fault_ip = ip; char b_[96]; snprintf(b_, sizeof b_, "indirect transfer to unknown guest address 0x%llx", (unsigned long long)va_); sg_fatal(b_); } \
        (out) = base + (P.codemap[va_ - P.map_lo] - 1);                                    \
    } while (0)

    DISPATCH();

    // data ops: one line each, straight into the shared semantics
#define SG(n)  G_##n: PRE(); sg_op_##n(&S, &ip->in); NEXT();
#define TRAPPY(n) (OP_##n == OP_DIV_R || OP_##n == OP_DIV_M || OP_##n == OP_IDIV_R || OP_##n == OP_IDIV_M)
#define SGW(n)                                                                             \
    G_##n##_1: PRE(); if (TRAPPY(n)) g_fault_ip = ip; sg_op_##n(&S, &ip->in, 1); NEXT();   \
    G_##n##_2: PRE(); if (TRAPPY(n)) g_fault_ip = ip; sg_op_##n(&S, &ip->in, 2); NEXT();   \
    G_##n##_4: PRE(); if (TRAPPY(n)) g_fault_ip = ip; sg_op_##n(&S, &ip->in, 4); NEXT();   \
    G_##n##_8: PRE(); if (TRAPPY(n)) g_fault_ip = ip; sg_op_##n(&S, &ip->in, 8); NEXT();
#define SGC(n)
#include "sigil_ops.def"
#undef SG
#undef SGW
#undef SGC

    // ---- control transfer (where-next is the dispatcher's job) ----
G_UNSUP:
    PRE(); fflush(stdout);
    fprintf(stderr, "sigil: UNSUP executed: %s\n", P.strs[(size_t)ip->in.imm].c_str());
    _exit(2);
G_JMP: PRE(); ip = ip->tgt; DISPATCH();
#define JCC_G(N) G_JCC_##N: PRE(); ip = sg_cond(&S, N) ? ip->tgt : ip + 1; DISPATCH();
    JCC_G(0) JCC_G(1) JCC_G(2) JCC_G(3) JCC_G(4) JCC_G(5) JCC_G(6) JCC_G(7)
    JCC_G(8) JCC_G(9) JCC_G(10) JCC_G(11) JCC_G(12) JCC_G(13) JCC_G(14) JCC_G(15)
G_JCC: PRE(); ip = sg_cond(&S, ip->in.cc) ? ip->tgt : ip + 1; DISPATCH();   // not used by the loader
G_JMP_IND_R: { PRE(); const TI *t; LOOKUP(S.r[ip->in.s], t); ip = t; DISPATCH(); }
G_JMP_IND_M: { PRE(); const TI *t; LOOKUP(sg_ld(sg_ea(&S, &ip->in), 8), t); ip = t; DISPATCH(); }
G_CALL_D: PRE(); sg_push(&S, (uint64_t)ip->in.imm); ip = ip->tgt; DISPATCH();
G_CALL_IND_R: { PRE(); uint64_t v = S.r[ip->in.s]; const TI *t; LOOKUP(v, t); sg_push(&S, (uint64_t)ip->in.imm); ip = t; DISPATCH(); }
G_CALL_IND_M: { PRE(); uint64_t v = sg_ld(sg_ea(&S, &ip->in), 8); const TI *t; LOOKUP(v, t); sg_push(&S, (uint64_t)ip->in.imm); ip = t; DISPATCH(); }
G_RET: {
    PRE();
    uint64_t v = sg_pop(&S);
    if (v == SENTINEL) return S.r[0];
    const TI *t; LOOKUP(v, t); ip = t; DISPATCH();
}
#undef DISPATCH
#undef NEXT
#undef PRE
#undef LOOKUP
}

static void build_threaded(int mode) {
    // obtain label tables for this instantiation
    sg_state dummy;
    switch (mode) {
    case M_PLAIN: run<M_PLAIN>(nullptr, dummy, true); break;
    case M_PROF:  run<M_PROF>(nullptr, dummy, true); break;
    default:      run<M_TRACE>(nullptr, dummy, true); break;
    }
    size_t n = P.insns.size();
    P.tp.assign(n + 1, TI{});
    for (size_t i = 0; i < n; i++) {
        const sg_insn &in = P.insns[i];
        TI &t = P.tp[i];
        t.in = in;
        t.key = in.op * 4 + widx(in.w ? in.w : 8);
        if (in.op == OP_JCC) t.h = g_jcc[in.cc];
        else t.h = g_gtab[in.op][OP_WIDTHED[in.op] ? widx(in.w) : 0];
        t.tgt = (in.op == OP_JMP || in.op == OP_JCC || in.op == OP_CALL_D) ? &P.tp[in.tgt] : nullptr;
    }
    // sentinel: falling off the end is an UNSUP (the lifter also appends a guard record)
    TI &s = P.tp[n];
    memset(&s.in, 0, sizeof s.in);
    s.in.op = OP_UNSUP; s.in.imm = 0;
    s.h = g_gtab[OP_UNSUP][0];
    if (P.strs.empty()) P.strs.push_back("fell off end of program");
}

// ---- kernel invocation ---------------------------------------------------
static uint8_t *g_stack = nullptr;
static const size_t STACK_BYTES = 8u << 20;

static uint64_t call_kernel(const TI *entry, int mode, uint8_t *buf, uint64_t n, uint64_t seed) {
    sg_state S;
    memset(&S, 0, sizeof S);
    S.r[7] = (uint64_t)buf; S.r[6] = n; S.r[2] = seed;               // SysV: rdi, rsi, rdx
    S.r[4] = ((uint64_t)g_stack + STACK_BYTES - 64) & ~15ull;        // 16-aligned top
    sg_push(&S, SENTINEL);                                           // return address of the outermost call
    switch (mode) {
    case M_PLAIN: return run<M_PLAIN>(entry, S, false);
    case M_PROF:  return run<M_PROF>(entry, S, false);
    default:      return run<M_TRACE>(entry, S, false);
    }
}

static uint64_t now_ns() {
    return (uint64_t)std::chrono::duration_cast<std::chrono::nanoseconds>(
        std::chrono::steady_clock::now().time_since_epoch()).count();
}

static void dump_profile(const char *path, const char *kname, uint64_t n, uint64_t seed) {
    FILE *f = fopen(path, "w");
    if (!f) { perror("profile"); return; }
    fprintf(f, "# sigil profile kernel=%s n=%llu seed=%llu total_microops=%llu\n", kname,
            (unsigned long long)n, (unsigned long long)seed, (unsigned long long)g_prof.total);
    fprintf(f, "# section ops: 'op <FAMILY>/<width> <count>'\n");
    std::vector<uint64_t> byk(NKEY, 0);
    for (size_t i = 0; i < P.insns.size(); i++) byk[P.tp[i].key] += g_prof.rec[i];
    auto kname_of = [&](uint32_t k, char *b, size_t bl) {
        uint32_t op = k / 4, wi = k % 4; static const int W[4] = {1, 2, 4, 8};
        if (OP_WIDTHED[op]) snprintf(b, bl, "%s/%d", OPNAME[op], W[wi]); else snprintf(b, bl, "%s", OPNAME[op]);
    };
    char a[64], b[64];
    for (uint32_t k = 0; k < NKEY; k++) if (byk[k]) { kname_of(k, a, sizeof a); fprintf(f, "op %s %llu\n", a, (unsigned long long)byk[k]); }
    fprintf(f, "# section pairs: 'pair <A> <B> <count>' = A executed immediately before B\n");
    for (uint32_t x = 0; x < NKEY; x++)
        for (uint32_t y = 0; y < NKEY; y++) {
            uint64_t c = g_prof.pair[(size_t)x * NKEY + y];
            if (c) { kname_of(x, a, sizeof a); kname_of(y, b, sizeof b); fprintf(f, "pair %s %s %llu\n", a, b, (unsigned long long)c); }
        }
    fprintf(f, "# section records: 'rec <index> <guest_va_hex> <FAMILY>/<width> <count>'\n");
    for (size_t i = 0; i < P.insns.size(); i++)
        if (g_prof.rec[i]) { kname_of(P.tp[i].key, a, sizeof a); fprintf(f, "rec %zu %llx %s %llu\n", i, (unsigned long long)P.addrs[i], a, (unsigned long long)g_prof.rec[i]); }
    fclose(f);
}

static std::string default_prog() {
    char p[4096]; uint32_t sz = sizeof p;
    if (_NSGetExecutablePath(p, &sz) != 0) return "suite.sg3";
    char *d = dirname(p);
    return std::string(d) + "/suite.sg3";
}

int main(int argc, char **argv) {
    std::string prog = default_prog();
    const char *profile = nullptr;
    bool stats = false, trace = false, list = false, bench = false;
    std::vector<std::string> pos;
    for (int i = 1; i < argc; i++) {
        std::string a = argv[i];
        if (a == "--prog" && i + 1 < argc) prog = argv[++i];
        else if (a == "--profile" && i + 1 < argc) profile = argv[++i];
        else if (a == "--stats") stats = true;
        else if (a == "--trace") trace = true;
        else if (a == "--list") list = true;
        else if (a == "--bench") bench = true;
        else pos.push_back(a);
    }
    if (const char *e = getenv("SIGIL_PROG")) prog = e;
    if (list) {
#define LST(name, dn, ...) printf("%s %llu\n", #name, (unsigned long long)(dn));
        SUITE_KERNELS(LST)
        return 0;
    }
    size_t need = bench ? 4 : 3;
    if (pos.size() < need) {
        fprintf(stderr, "usage: %s [--prog F.sg3] [--stats] [--profile OUT] [--trace] --list | <kernel> <n> <seed> | --bench <kernel> <n> <seed> <reps>\n", argv[0]);
        return 1;
    }
    load_program(prog.c_str());
    int mode = trace ? M_TRACE : (stats || profile) ? M_PROF : M_PLAIN;
    build_threaded(mode);
    std::string key = "k_" + pos[0];
    auto it = P.entries.find(key);
    if (it == P.entries.end()) { fprintf(stderr, "sigil: kernel %s not in program\n", pos[0].c_str()); return 1; }
    const TI *entry = &P.tp[it->second];
    uint64_t n = strtoull(pos[1].c_str(), nullptr, 0), seed = strtoull(pos[2].c_str(), nullptr, 0);
    int reps = bench ? atoi(pos[3].c_str()) : 1;
    if (reps < 1) reps = 1;
    g_stack = (uint8_t *)mmap(nullptr, STACK_BYTES, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0);
    if (g_stack == MAP_FAILED) { perror("mmap stack"); return 1; }
    uint8_t *buf;
    if (posix_memalign((void **)&buf, 4096, SUITE_BUF_BYTES)) return 1;
    if (mode == M_PROF) { g_prof.rec.assign(P.insns.size() + 1, 0); g_prof.pair.assign((size_t)NKEY * NKEY, 0); }

    std::vector<uint64_t> ts(reps);
    uint64_t ret = 0, hash = 0;
    for (int r = 0; r < reps; r++) {
        suite_fill(buf, seed);
        if (mode == M_PROF) { std::fill(g_prof.rec.begin(), g_prof.rec.end(), 0); std::fill(g_prof.pair.begin(), g_prof.pair.end(), 0); g_prof.total = 0; g_prof.prev = 0; }
        uint64_t t0 = now_ns();
        ret = call_kernel(entry, mode, buf, n, seed);
        ts[r] = now_ns() - t0;
        hash = suite_hash(buf);
    }
    if (!bench) {
        printf("ret=%016llx bufhash=%016llx\n", (unsigned long long)ret, (unsigned long long)hash);
        if (mode == M_PROF) {
            uint64_t x86 = 0;
            for (size_t i = 0; i < P.insns.size(); i++) if (i == 0 || P.addrs[i] != P.addrs[i - 1]) x86 += g_prof.rec[i];
            fprintf(stderr, "sigil-stats: kernel=%s n=%llu micro_ops=%llu x86_insns=%llu ms=%.3f (profiled build; time includes counting)\n",
                    pos[0].c_str(), (unsigned long long)n, (unsigned long long)g_prof.total, (unsigned long long)x86, ts[0] / 1e6);
            if (profile) dump_profile(profile, pos[0].c_str(), n, seed);
        }
        return 0;
    }
    printf("{\"kernel\":\"%s\",\"n\":%llu,\"seed\":%llu,\"ns\":[", pos[0].c_str(), (unsigned long long)n, (unsigned long long)seed);
    for (int r = 0; r < reps; r++) printf("%s%llu", r ? "," : "", (unsigned long long)ts[r]);
    printf("],\"ret\":\"%016llx\",\"bufhash\":\"%016llx\"", (unsigned long long)ret, (unsigned long long)hash);
    if (mode == M_PROF) printf(",\"micro_ops\":%llu", (unsigned long long)g_prof.total);
    printf("}\n");
    return 0;
}
