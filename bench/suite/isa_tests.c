/* ISA conformance kernels: x86-64 inline asm exercising individual instruction
 * semantics (all widths, all condition codes, flags, partial registers, memory
 * forms, scalar SSE2) on random AND adversarial operands. x86_64 only: the oracle
 * is Rosetta 2 running the compiled bytes; the SIGIL interpreter must reproduce
 * every result and every *architecturally defined* flag bit. Flags that are
 * undefined on x86 (AF always; OF for multi-bit shifts; SF/ZF/PF after mul/div;
 * shift flags for counts >= operand width) are masked out here.
 * Same signature as the suite kernels: uint64_t k_isa_<name>(buf, n, seed). */
#include <stdint.h>
typedef uint8_t u8; typedef uint16_t u16; typedef uint32_t u32; typedef uint64_t u64;
typedef int8_t i8; typedef int16_t i16; typedef int32_t i32; typedef int64_t i64;
#define K(name) uint64_t k_isa_##name(uint8_t *buf, uint64_t n, uint64_t seed)

static inline u64 fold(u64 h, u64 v) { h = (h ^ v) * 0x100000001b3ull; return h ^ (h >> 29); }
static inline u64 rnd(u64 *s) {
    *s += 0x9E3779B97F4A7C15ull;
    u64 z = *s;
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBull;
    return z ^ (z >> 31);
}
/* random operand biased towards boundary values for a `bits`-wide quantity */
static inline u64 pick(u64 *s, int bits) {
    u64 r = rnd(s), m = bits == 64 ? ~0ull : ((1ull << bits) - 1);
    switch ((r >> 61) & 7) {
    case 0: return 0;
    case 1: return 1 & m;
    case 2: return m;
    case 3: return (1ull << (bits - 1)) & m;
    case 4: return ((1ull << (bits - 1)) - 1) & m;
    case 5: return (r >> 8) & 0xff & m;
    default: return r & m;
    }
}
#define FLAGS5(cf, zf, sf, of, pf) ((u64)(cf) | (u64)(zf) << 1 | (u64)(sf) << 2 | (u64)(of) << 3 | (u64)(pf) << 4)
#define FLAG_OUT "=@ccc"(cf), "=@ccz"(zf), "=@ccs"(sf), "=@cco"(of), "=@ccp"(pf)
#define SETCF "cmpq $1, %[c]\n\t"      /* CF = !c  (c is 0/1) */

/* ---- two-operand ALU: reg/reg, reg/mem, mem/reg, mem/imm, reg/imm at 4 widths ---- */
#define ALU_W(MN, T, SFX, CON, BITS, MASKFL)                                                   \
    do {                                                                                       \
        T a = (T)pick(&s, BITS), b = (T)pick(&s, BITS), a0 = a; u8 cf, zf, sf, of, pf;         \
        u64 c = rnd(&s) & 1;                                                                   \
        asm(SETCF MN SFX " %[b], %[a]" : [a] "+" CON(a), FLAG_OUT : [b] CON(b), [c] "r"(c) : "cc"); \
        h = fold(h, (u64)a ^ (FLAGS5(cf, zf, sf, of, pf) & (MASKFL)) << 56);                   \
        /* register <- memory */                                                               \
        T *mp = (T *)(buf + ((rnd(&s) & 0x3ff) * 8)); *mp = b; a = a0;                        \
        asm(SETCF MN SFX " %[m], %[a]" : [a] "+" CON(a), FLAG_OUT : [m] "m"(*mp), [c] "r"(c) : "cc"); \
        h = fold(h, (u64)a ^ (FLAGS5(cf, zf, sf, of, pf) & (MASKFL)) << 56);                   \
        /* memory <- register */                                                               \
        *mp = a0;                                                                              \
        asm(SETCF MN SFX " %[b], %[m]" : [m] "+m"(*mp), FLAG_OUT : [b] CON(b), [c] "r"(c) : "cc"); \
        h = fold(h, (u64)*mp ^ (FLAGS5(cf, zf, sf, of, pf) & (MASKFL)) << 56);                 \
    } while (0)
#define ALU_IMM(MN, T, SFX, CON, BITS, IMM, MASKFL)                                            \
    do {                                                                                       \
        T a = (T)pick(&s, BITS); u8 cf, zf, sf, of, pf; u64 c = rnd(&s) & 1;                   \
        asm(SETCF MN SFX " $" #IMM ", %[a]" : [a] "+" CON(a), FLAG_OUT : [c] "r"(c) : "cc");  \
        h = fold(h, (u64)a ^ (FLAGS5(cf, zf, sf, of, pf) & (MASKFL)) << 56);                   \
        T *mp = (T *)(buf + ((rnd(&s) & 0x3ff) * 8)); *mp = (T)pick(&s, BITS);                \
        asm(SETCF MN SFX " $" #IMM ", %[m]" : [m] "+m"(*mp), FLAG_OUT : [c] "r"(c) : "cc");   \
        h = fold(h, (u64)*mp ^ (FLAGS5(cf, zf, sf, of, pf) & (MASKFL)) << 56);                 \
    } while (0)
#define ALU_ALL(MN, MASKFL)                                                                    \
    ALU_W(MN, u8, "b", "q", 8, MASKFL); ALU_W(MN, u16, "w", "r", 16, MASKFL);                  \
    ALU_W(MN, u32, "l", "r", 32, MASKFL); ALU_W(MN, u64, "q", "r", 64, MASKFL);                \
    ALU_IMM(MN, u8, "b", "q", 8, 0x5a, MASKFL); ALU_IMM(MN, u16, "w", "r", 16, 0x7f, MASKFL); \
    ALU_IMM(MN, u16, "w", "r", 16, -2, MASKFL); ALU_IMM(MN, u16, "w", "r", 16, 0x1234, MASKFL); \
    ALU_IMM(MN, u32, "l", "r", 32, 1, MASKFL); ALU_IMM(MN, u32, "l", "r", 32, -1, MASKFL);     \
    ALU_IMM(MN, u32, "l", "r", 32, 0x12345678, MASKFL); ALU_IMM(MN, u64, "q", "r", 64, -128, MASKFL); \
    ALU_IMM(MN, u64, "q", "r", 64, 0x7fffffff, MASKFL); ALU_IMM(MN, u64, "q", "r", 64, -0x12345678, MASKFL)

K(alu) {
    u64 s = seed, h = seed;
    for (u64 i = 0; i < n; i++) {
        ALU_ALL("add", 0x1f); ALU_ALL("adc", 0x1f); ALU_ALL("sub", 0x1f); ALU_ALL("sbb", 0x1f);
        ALU_ALL("and", 0x1f); ALU_ALL("or", 0x1f); ALU_ALL("xor", 0x1f); ALU_ALL("cmp", 0x1f);
        ALU_ALL("test", 0x1f);
    }
    return h;
}

/* ---- unary: not neg inc dec (CF preservation checked via the preset CF) ---- */
#define UN_W(MN, T, SFX, CON, BITS, MASKFL)                                                    \
    do {                                                                                       \
        T a = (T)pick(&s, BITS); u8 cf, zf, sf, of, pf; u64 c = rnd(&s) & 1;                   \
        asm(SETCF MN SFX " %[a]" : [a] "+" CON(a), FLAG_OUT : [c] "r"(c) : "cc");              \
        h = fold(h, (u64)a ^ (FLAGS5(cf, zf, sf, of, pf) & (MASKFL)) << 56);                   \
        T *mp = (T *)(buf + ((rnd(&s) & 0x3ff) * 8)); *mp = (T)pick(&s, BITS);                \
        asm(SETCF MN SFX " %[m]" : [m] "+m"(*mp), FLAG_OUT : [c] "r"(c) : "cc");               \
        h = fold(h, (u64)*mp ^ (FLAGS5(cf, zf, sf, of, pf) & (MASKFL)) << 56);                 \
    } while (0)
#define UN_ALL(MN, MASKFL) UN_W(MN, u8, "b", "q", 8, MASKFL); UN_W(MN, u16, "w", "r", 16, MASKFL); \
    UN_W(MN, u32, "l", "r", 32, MASKFL); UN_W(MN, u64, "q", "r", 64, MASKFL)
K(unary) {
    u64 s = seed, h = seed;
    for (u64 i = 0; i < n; i++) {
        UN_ALL("neg", 0x1f); UN_ALL("inc", 0x1f); UN_ALL("dec", 0x1f);
        /* NOT changes no flags: preset CF/flags must survive */
        UN_ALL("not", 0x1f);
    }
    return h;
}

/* ---- shifts / rotates, count in cl or immediate ---- */
/* defined: result; CF/ZF/SF/PF for shifts when 0 < count < bits; OF only for count==1;
 * rotates: CF, and OF for count==1. count==0: flags unchanged (defined). */
#define SH_W(MN, ISROT, T, SFX, CON, BITS)                                                     \
    do {                                                                                       \
        T a = (T)pick(&s, BITS), a0 = a; u8 cf, zf, sf, of, pf; u64 c = rnd(&s) & 1;           \
        u64 cnt = rnd(&s) % (BITS + 6);                                                        \
        u64 fm = 0x1f;                                                                         \
        if (cnt != 1) fm &= ~8ull;                       /* OF defined only for count 1 */      \
        if (cnt >= BITS && BITS < 32 && !ISROT) fm = 0;  /* 8/16-bit shift by >= width: flags undefined */ \
        asm(SETCF "movq %[cn], %%rcx\n\t" MN SFX " %%cl, %[a]" : [a] "+" CON(a), FLAG_OUT      \
            : [c] "r"(c), [cn] "r"(cnt) : "cc", "rcx");                                        \
        h = fold(h, (u64)a ^ (FLAGS5(cf, zf, sf, of, pf) & fm) << 56);                         \
        a = a0;                                                                                \
        T *mp = (T *)(buf + ((rnd(&s) & 0x3ff) * 8)); *mp = a0;                                \
        asm(SETCF "movq %[cn], %%rcx\n\t" MN SFX " %%cl, %[m]" : [m] "+m"(*mp), FLAG_OUT       \
            : [c] "r"(c), [cn] "r"(cnt) : "cc", "rcx");                                        \
        h = fold(h, (u64)*mp ^ (FLAGS5(cf, zf, sf, of, pf) & fm) << 56);                       \
    } while (0)
#define SH_I(MN, ISROT, T, SFX, CON, BITS, CNT)                                                \
    do {                                                                                       \
        T a = (T)pick(&s, BITS); u8 cf, zf, sf, of, pf; u64 c = rnd(&s) & 1;                   \
        u64 fm = 0x1f; if (CNT != 1) fm &= ~8ull;                   \
        asm(SETCF MN SFX " $" #CNT ", %[a]" : [a] "+" CON(a), FLAG_OUT : [c] "r"(c) : "cc");   \
        h = fold(h, (u64)a ^ (FLAGS5(cf, zf, sf, of, pf) & fm) << 56);                         \
        T *mp = (T *)(buf + ((rnd(&s) & 0x3ff) * 8)); *mp = (T)pick(&s, BITS);                \
        asm(SETCF MN SFX " $" #CNT ", %[m]" : [m] "+m"(*mp), FLAG_OUT : [c] "r"(c) : "cc");    \
        h = fold(h, (u64)*mp ^ (FLAGS5(cf, zf, sf, of, pf) & fm) << 56);                       \
    } while (0)
#define SH_ALL(MN, ISROT)                                                                      \
    SH_W(MN, ISROT, u8, "b", "q", 8); SH_W(MN, ISROT, u16, "w", "r", 16);                      \
    SH_W(MN, ISROT, u32, "l", "r", 32); SH_W(MN, ISROT, u64, "q", "r", 64);                    \
    SH_I(MN, ISROT, u8, "b", "q", 8, 1); SH_I(MN, ISROT, u8, "b", "q", 8, 3);                  \
    SH_I(MN, ISROT, u16, "w", "r", 16, 1); SH_I(MN, ISROT, u16, "w", "r", 16, 7);              \
    SH_I(MN, ISROT, u32, "l", "r", 32, 1); SH_I(MN, ISROT, u32, "l", "r", 32, 5);              \
    SH_I(MN, ISROT, u32, "l", "r", 32, 31); SH_I(MN, ISROT, u64, "q", "r", 64, 1);             \
    SH_I(MN, ISROT, u64, "q", "r", 64, 13); SH_I(MN, ISROT, u64, "q", "r", 64, 63)
K(shift) {
    u64 s = seed, h = seed;
    for (u64 i = 0; i < n; i++) {
        SH_ALL("shl", 0); SH_ALL("shr", 0); SH_ALL("sar", 0); SH_ALL("rol", 1); SH_ALL("ror", 1);
    }
    return h;
}

/* ---- multiply / divide, all widths ---- */
K(muldiv) {
    u64 s = seed, h = seed;
    for (u64 i = 0; i < n; i++) {
        { u8 a = pick(&s, 8), b = pick(&s, 8); u16 ax = a; u8 cf, of; /* mul/imul r8: ax = al*r8 */
          asm("mulb %[b]" : "+a"(ax), "=@ccc"(cf), "=@cco"(of) : [b] "q"(b) : "cc"); h = fold(h, ax ^ (u64)cf << 20 ^ (u64)of << 21);
          ax = a; asm("imulb %[b]" : "+a"(ax), "=@ccc"(cf), "=@cco"(of) : [b] "q"(b) : "cc"); h = fold(h, ax ^ (u64)cf << 20 ^ (u64)of << 21); }
        { u16 a = pick(&s, 16), b = pick(&s, 16), d = 0; u8 cf, of;
          asm("mulw %[b]" : "+a"(a), "+d"(d), "=@ccc"(cf), "=@cco"(of) : [b] "r"(b) : "cc"); h = fold(h, a ^ (u64)d << 16 ^ (u64)cf << 40 ^ (u64)of << 41);
          a = pick(&s, 16); d = pick(&s, 16);
          asm("imulw %[b]" : "+a"(a), "+d"(d), "=@ccc"(cf), "=@cco"(of) : [b] "r"(b) : "cc"); h = fold(h, a ^ (u64)d << 16 ^ (u64)cf << 40 ^ (u64)of << 41); }
        { u32 a = pick(&s, 32), b = pick(&s, 32), d = 0xdeadbeef; u8 cf, of;
          asm("mull %[b]" : "+a"(a), "+d"(d), "=@ccc"(cf), "=@cco"(of) : [b] "r"(b) : "cc"); h = fold(h, a ^ (u64)d << 32 ^ (u64)cf << 62 ^ (u64)of << 63);
          a = pick(&s, 32); d = 0x12345678;
          asm("imull %[b]" : "+a"(a), "+d"(d), "=@ccc"(cf), "=@cco"(of) : [b] "r"(b) : "cc"); h = fold(h, a ^ (u64)d << 32 ^ (u64)cf << 62 ^ (u64)of << 63); }
        { u64 a = pick(&s, 64), b = pick(&s, 64), d = 0x1122334455667788ull; u8 cf, of;
          asm("mulq %[b]" : "+a"(a), "+d"(d), "=@ccc"(cf), "=@cco"(of) : [b] "r"(b) : "cc"); h = fold(h, a ^ d ^ (u64)cf << 62 ^ (u64)of << 63);
          a = pick(&s, 64); d = 0x1122334455667788ull;
          asm("imulq %[b]" : "+a"(a), "+d"(d), "=@ccc"(cf), "=@cco"(of) : [b] "r"(b) : "cc"); h = fold(h, a ^ d ^ (u64)cf << 62 ^ (u64)of << 63); }
        /* two- and three-operand imul (CF=OF defined) */
        { u16 a = pick(&s, 16), b = pick(&s, 16); u8 cf, of;
          asm("imulw %[b], %[a]" : [a] "+r"(a), "=@ccc"(cf), "=@cco"(of) : [b] "r"(b) : "cc"); h = fold(h, a ^ (u64)cf << 40 ^ (u64)of << 41);
          asm("imulw $1234, %[b], %[a]" : [a] "=r"(a), "=@ccc"(cf), "=@cco"(of) : [b] "r"(b) : "cc"); h = fold(h, a ^ (u64)cf << 40 ^ (u64)of << 41); }
        { u32 a = pick(&s, 32), b = pick(&s, 32); u8 cf, of;
          asm("imull %[b], %[a]" : [a] "+r"(a), "=@ccc"(cf), "=@cco"(of) : [b] "r"(b) : "cc"); h = fold(h, a ^ (u64)cf << 40 ^ (u64)of << 41);
          asm("imull $-77, %[b], %[a]" : [a] "=r"(a), "=@ccc"(cf), "=@cco"(of) : [b] "r"(b) : "cc"); h = fold(h, a ^ (u64)cf << 40 ^ (u64)of << 41);
          asm("imull $0x12345, %[b], %[a]" : [a] "=r"(a), "=@ccc"(cf), "=@cco"(of) : [b] "r"(b) : "cc"); h = fold(h, a ^ (u64)cf << 40 ^ (u64)of << 41);
          u32 *mp = (u32 *)buf; *mp = b;
          asm("imull %[m], %[a]" : [a] "+r"(a), "=@ccc"(cf), "=@cco"(of) : [m] "m"(*mp) : "cc"); h = fold(h, a ^ (u64)cf << 40 ^ (u64)of << 41);
          asm("imull $99, %[m], %[a]" : [a] "=r"(a), "=@ccc"(cf), "=@cco"(of) : [m] "m"(*mp) : "cc"); h = fold(h, a ^ (u64)cf << 40 ^ (u64)of << 41); }
        { u64 a = pick(&s, 64), b = pick(&s, 64); u8 cf, of;
          asm("imulq %[b], %[a]" : [a] "+r"(a), "=@ccc"(cf), "=@cco"(of) : [b] "r"(b) : "cc"); h = fold(h, a ^ (u64)cf << 40 ^ (u64)of << 41);
          asm("imulq $-1000, %[b], %[a]" : [a] "=r"(a), "=@ccc"(cf), "=@cco"(of) : [b] "r"(b) : "cc"); h = fold(h, a ^ (u64)cf << 40 ^ (u64)of << 41); }
        /* unsigned division: dividend high half < divisor so no #DE */
        { u8 d = (u8)pick(&s, 8) | 1; u16 ax = (u16)(((rnd(&s) % d) << 8) | (rnd(&s) & 0xff));
          asm("divb %[d]" : "+a"(ax) : [d] "q"(d) : "cc"); h = fold(h, ax); }
        { u16 d = (u16)pick(&s, 16) | 1, lo = (u16)rnd(&s), hi = (u16)(rnd(&s) % d);
          asm("divw %[d]" : "+a"(lo), "+d"(hi) : [d] "r"(d) : "cc"); h = fold(h, lo ^ (u64)hi << 16); }
        { u32 d = (u32)pick(&s, 32) | 1, lo = (u32)rnd(&s), hi = (u32)(rnd(&s) % d);
          asm("divl %[d]" : "+a"(lo), "+d"(hi) : [d] "r"(d) : "cc"); h = fold(h, lo ^ (u64)hi << 32); }
        { u64 d = pick(&s, 64) | 1, lo = rnd(&s), hi = rnd(&s) % d;
          asm("divq %[d]" : "+a"(lo), "+d"(hi) : [d] "r"(d) : "cc"); h = fold(h, lo ^ hi); }
        { u32 *mp = (u32 *)buf; *mp = (u32)pick(&s, 32) | 1; u32 lo = (u32)rnd(&s), hi = (u32)(rnd(&s) % *mp);
          asm("divl %[m]" : "+a"(lo), "+d"(hi) : [m] "m"(*mp) : "cc"); h = fold(h, lo ^ (u64)hi << 32); }
        /* signed division: dividend = sign-extended value (cdq/cqo style), avoid MIN/-1 */
        { i8 d = (i8)pick(&s, 8); if (d == 0) d = 3; i16 ax = (i8)pick(&s, 8); if (d == -1 && ax == -128) d = 5;
          asm("idivb %[d]" : "+a"(ax) : [d] "q"(d) : "cc"); h = fold(h, (u16)ax); }
        { i16 d = (i16)pick(&s, 16); if (d == 0) d = 3; i16 lo = (i16)pick(&s, 16), hi = lo < 0 ? -1 : 0; if (d == -1 && lo == -32768) d = 5;
          asm("idivw %[d]" : "+a"(lo), "+d"(hi) : [d] "r"(d) : "cc"); h = fold(h, (u16)lo ^ (u64)(u16)hi << 16); }
        { i32 d = (i32)pick(&s, 32); if (d == 0) d = 3; i32 lo = (i32)pick(&s, 32), hi = lo < 0 ? -1 : 0; if (d == -1 && lo == INT32_MIN) d = 5;
          asm("idivl %[d]" : "+a"(lo), "+d"(hi) : [d] "r"(d) : "cc"); h = fold(h, (u32)lo ^ (u64)(u32)hi << 32); }
        { i64 d = (i64)pick(&s, 64); if (d == 0) d = 3; i64 lo = (i64)pick(&s, 64), hi = lo < 0 ? -1 : 0; if (d == -1 && lo == INT64_MIN) d = 5;
          asm("idivq %[d]" : "+a"(lo), "+d"(hi) : [d] "r"(d) : "cc"); h = fold(h, (u64)lo ^ (u64)hi); }
        /* idiv with a genuinely wide signed dividend: edx:eax = i32 hi, random lo, small divisor-safe */
        { i32 d = (i32)(0x10000 | (pick(&s, 32) & 0x7fffffff)); i32 lo = (i32)rnd(&s), hi = (i32)(rnd(&s) % 0x8000) * ((rnd(&s) & 1) ? -1 : 1);
          asm("idivl %[d]" : "+a"(lo), "+d"(hi) : [d] "r"(d) : "cc"); h = fold(h, (u32)lo ^ (u64)(u32)hi << 32); }
    }
    return h;
}

/* ---- data movement: extensions, conversions, partial registers, lea, xchg, bswap ---- */
K(move) {
    u64 s = seed, h = seed;
    for (u64 i = 0; i < n; i++) {
        u64 x = pick(&s, 64), y = pick(&s, 64), r;
        u8 b = (u8)x; u16 w = (u16)x; u32 d = (u32)x;
        u8 *mb = buf + 64; u16 *mw = (u16 *)(buf + 80); u32 *md = (u32 *)(buf + 96);
        *mb = b; *mw = w; *md = d;
        asm("movzbl %[s], %k[d]" : [d] "=r"(r) : [s] "q"(b)); h = fold(h, r);
        asm("movzwl %[s], %k[d]" : [d] "=r"(r) : [s] "r"(w)); h = fold(h, r);
        asm("movzbl %[m], %k[d]" : [d] "=r"(r) : [m] "m"(*mb)); h = fold(h, r);
        asm("movzwl %[m], %k[d]" : [d] "=r"(r) : [m] "m"(*mw)); h = fold(h, r);
        r = y; asm("movzbw %[s], %w[d]" : [d] "+r"(r) : [s] "q"(b)); h = fold(h, r);
        asm("movsbl %[s], %k[d]" : [d] "=r"(r) : [s] "q"(b)); h = fold(h, r);
        asm("movswl %[s], %k[d]" : [d] "=r"(r) : [s] "r"(w)); h = fold(h, r);
        asm("movsbq %[s], %[d]" : [d] "=r"(r) : [s] "q"(b)); h = fold(h, r);
        asm("movswq %[s], %[d]" : [d] "=r"(r) : [s] "r"(w)); h = fold(h, r);
        asm("movslq %[s], %[d]" : [d] "=r"(r) : [s] "r"(d)); h = fold(h, r);
        asm("movslq %[m], %[d]" : [d] "=r"(r) : [m] "m"(*md)); h = fold(h, r);
        asm("movsbl %[m], %k[d]" : [d] "=r"(r) : [m] "m"(*mb)); h = fold(h, r);
        asm("movswq %[m], %[d]" : [d] "=r"(r) : [m] "m"(*mw)); h = fold(h, r);
        r = y; asm("movsbw %[s], %w[d]" : [d] "+r"(r) : [s] "q"(b)); h = fold(h, r);
        { u64 a = x; asm("cltq" : "+a"(a)); h = fold(h, a); a = x; asm("cwtl" : "+a"(a)); h = fold(h, a);
          a = x; asm("cbtw" : "+a"(a)); h = fold(h, a);
          u64 dx = y; a = x; asm("cltd" : "+a"(a), "+d"(dx)); h = fold(h, a ^ dx);
          dx = y; a = x; asm("cqto" : "+a"(a), "+d"(dx)); h = fold(h, a ^ dx);
          dx = y; a = x; asm("cwtd" : "+a"(a), "+d"(dx)); h = fold(h, a ^ dx); }
        { u64 a = x; asm("bswapq %[a]" : [a] "+r"(a)); h = fold(h, a);
          u32 a4 = (u32)y; asm("bswapl %[a]" : [a] "+r"(a4)); h = fold(h, a4);
          u64 a8 = y; asm("bswapl %k[a]" : [a] "+r"(a8)); h = fold(h, a8); }
        { u64 a = x, c = y; asm("xchgq %[a], %[c]" : [a] "+r"(a), [c] "+r"(c)); h = fold(h, a ^ c * 3);
          a = x; c = y; asm("xchgl %k[a], %k[c]" : [a] "+r"(a), [c] "+r"(c)); h = fold(h, a ^ c * 3);
          a = x; c = y; asm("xchgw %w[a], %w[c]" : [a] "+r"(a), [c] "+r"(c)); h = fold(h, a ^ c * 3);
          a = x; c = y; asm("xchgb %b[a], %b[c]" : [a] "+q"(a), [c] "+q"(c)); h = fold(h, a ^ c * 3); }
        /* partial-register writes and high-byte registers */
        { u64 a = x; asm("movb %b[c], %%ah" : "+a"(a) : [c] "Q"(y)); h = fold(h, a);
          a = x; asm("movb $0x5c, %%al" : "+a"(a)); h = fold(h, a);
          a = x; asm("movw $0x1234, %%ax" : "+a"(a)); h = fold(h, a);
          a = x; asm("movl $0x12345678, %%eax" : "+a"(a)); h = fold(h, a);
          a = x; asm("movq $-5, %%rax" : "+a"(a)); h = fold(h, a);
          a = x; asm("movw %w[c], %%ax" : "+a"(a) : [c] "r"(y)); h = fold(h, a);
          a = x; asm("movl %k[c], %%eax" : "+a"(a) : [c] "r"(y)); h = fold(h, a);
          a = x; asm("movb %%ah, %%al" : "+a"(a)); h = fold(h, a);
          a = x; asm("addb %%ah, %%al" : "+a"(a) : : "cc"); h = fold(h, a);
          a = x; u64 c = y; asm("movzbl %%ah, %%ecx" : "=c"(c) : "a"(a)); h = fold(h, c);
          a = x; asm("xorb %%dh, %%ah" : "+a"(a) : "d"(y) : "cc"); h = fold(h, a);
          a = x; asm("cmpb %%bh, %%ah\n\tmovb $7, %%al\n\tsete %%bl" : "+a"(a), "+b"(c) : : "cc"); h = fold(h, a ^ c); }
        /* lea: base/index/scale/disp, 32 and 64-bit destinations */
        { u64 bs = x, ix = y, a;
          asm("leaq 0x12345(%[b],%[i],4), %[d]" : [d] "=r"(a) : [b] "r"(bs), [i] "r"(ix)); h = fold(h, a);
          asm("leaq -7(,%[i],8), %[d]" : [d] "=r"(a) : [i] "r"(ix)); h = fold(h, a);
          asm("leal 3(%[b],%[i],2), %k[d]" : [d] "=r"(a) : [b] "r"(bs), [i] "r"(ix)); h = fold(h, a);
          asm("leaq (%[b],%[i]), %[d]" : [d] "=r"(a) : [b] "r"(bs), [i] "r"(ix)); h = fold(h, a);
          asm("leaq -1(%[b]), %[d]" : [d] "=r"(a) : [b] "r"(bs)); h = fold(h, a);
          asm("leal (%[b],%[b],2), %k[d]" : [d] "=r"(a) : [b] "r"(bs)); h = fold(h, a); }
        /* mov variants through memory at every width */
        { u64 *p = (u64 *)(buf + 128); *p = x; *(u8 *)(buf + 130) = (u8)y; *(u16 *)(buf + 134) = (u16)y; h = fold(h, *p);
          asm("movq $0x123456, 136(%[p])" : : [p] "r"(buf) : "memory"); asm("movb $-3, 144(%[p])" : : [p] "r"(buf) : "memory");
          asm("movw $0x4455, 146(%[p])" : : [p] "r"(buf) : "memory"); asm("movl $-9, 152(%[p])" : : [p] "r"(buf) : "memory");
          h = fold(h, *(u64 *)(buf + 136) ^ *(u64 *)(buf + 144) ^ *(u64 *)(buf + 152)); }
    }
    return h;
}

/* ---- condition codes: setcc / cmovcc for all 16 conditions, on flags from sub/add/test ---- */
#define CCASE(CC)                                                                              \
    do {                                                                                       \
        u8 sv; u64 mv = y;                                                                     \
        asm("cmpq %[b], %[a]\n\tset" #CC " %[sv]" : [sv] "=q"(sv) : [a] "r"(x), [b] "r"(y) : "cc"); \
        h = fold(h, sv);                                                                       \
        asm("cmpl %k[b], %k[a]\n\tcmov" #CC "q %[m], %[o]" : [o] "+r"(mv) : [a] "r"(x), [b] "r"(y), [m] "r"(x ^ y) : "cc"); \
        h = fold(h, mv);                                                                       \
        u32 m32 = (u32)y; asm("testl %k[b], %k[a]\n\tcmov" #CC "l %k[m], %k[o]" : [o] "+r"(m32) : [a] "r"(x), [b] "r"(y), [m] "r"(x) : "cc"); \
        h = fold(h, m32);                                                                      \
        u64 w64 = y; asm("addw %w[b], %w[a]\n\tcmov" #CC "w %w[m], %w[o]" : [o] "+r"(w64) : [a] "r"(x), [b] "r"(y), [m] "r"(~x) : "cc"); \
        h = fold(h, w64);                                                                      \
        u8 *mp = buf + 200; *mp = 0xff; asm("subb %[b], %[a]\n\tset" #CC " %[m]" : [m] "=m"(*mp) : [a] "q"((u8)x), [b] "q"((u8)y) : "cc"); h = fold(h, *mp); \
        u64 ld = 0x5555; *(u64 *)(buf + 208) = x; asm("cmpq %[b], %[a]\n\tcmov" #CC "q 208(%[p]), %[o]" : [o] "+r"(ld) : [a] "r"(y), [b] "r"(x), [p] "r"(buf) : "cc", "memory"); h = fold(h, ld); \
    } while (0)
K(cc) {
    u64 s = seed, h = seed;
    for (u64 i = 0; i < n; i++) {
        u64 x = pick(&s, 64), y = (rnd(&s) & 3) ? pick(&s, 64) : x;
        CCASE(o); CCASE(no); CCASE(b); CCASE(ae); CCASE(e); CCASE(ne); CCASE(be); CCASE(a);
        CCASE(s); CCASE(ns); CCASE(p); CCASE(np); CCASE(l); CCASE(ge); CCASE(le); CCASE(g);
    }
    return h;
}

/* ---- control flow with every jcc on random compare outcomes ---- */
#define JCASE(CC)                                                                              \
    do { u64 r1 = 0;                                                                           \
        asm("cmpq %[b], %[a]\n\tj" #CC " 1f\n\tmovq $1, %[r]\n\tjmp 2f\n1:\tmovq $2, %[r]\n2:" : [r] "=&r"(r1) : [a] "r"(x), [b] "r"(y) : "cc"); \
        h = fold(h, r1);                                                                       \
        asm("addl %k[b], %k[a]\n\tj" #CC " 1f\n\tmovq $3, %[r]\n\tjmp 2f\n1:\tmovq $4, %[r]\n2:" : [r] "=&r"(r1) : [a] "r"(x), [b] "r"(y) : "cc"); \
        h = fold(h, r1); } while (0)
K(jcc) {
    u64 s = seed, h = seed;
    for (u64 i = 0; i < n; i++) {
        u64 x = pick(&s, 64), y = (rnd(&s) & 3) ? pick(&s, 64) : x;
        JCASE(o); JCASE(no); JCASE(b); JCASE(ae); JCASE(e); JCASE(ne); JCASE(be); JCASE(a);
        JCASE(s); JCASE(ns); JCASE(p); JCASE(np); JCASE(l); JCASE(ge); JCASE(le); JCASE(g);
    }
    return h;
}

/* ---- scalar double: arithmetic, NaN/inf/zero/denormal operands, compare, convert ---- */
static const u64 SPECIAL[] = {
    0x0000000000000000ull, 0x8000000000000000ull, 0x3ff0000000000000ull, 0xbff0000000000000ull,
    0x7ff0000000000000ull, 0xfff0000000000000ull, 0x7ff8000000000000ull, 0xfff8000000000000ull,
    0x7ff0000000000001ull, 0xfff0000000000001ull, 0x7ff8000000000123ull, 0x0000000000000001ull,
    0x000fffffffffffffull, 0x0010000000000000ull, 0x7fefffffffffffffull, 0x4340000000000000ull,
    0x41dfffffffc00000ull, 0xc1e0000000000000ull, 0x43e0000000000000ull, 0xc3e0000000000000ull,
    0x3fe0000000000000ull, 0x4004000000000000ull, 0x400c000000000000ull, 0xc00c000000000000ull };
static inline u64 fpick(u64 *s) {
    u64 r = rnd(s);
    if ((r & 3) != 0) return SPECIAL[(r >> 8) % (sizeof SPECIAL / 8)];
    /* random finite value in a moderate exponent range */
    return (r & 0x800fffffffffffffull) | ((0x3e8 + (rnd(s) % 0x30)) << 52);
}
typedef union { double d; u64 u; } dbl;
#define FP2(MN)                                                                                \
    do { dbl a, b, t; a.u = x; b.u = y;                                                        \
        asm(MN " %[b], %[a]" : [a] "+x"(a.d) : [b] "x"(b.d)); h = fold(h, a.u);               \
        a.u = x; *(u64 *)(buf + 256) = y;                                                      \
        asm(MN " 256(%[p]), %[a]" : [a] "+x"(a.d) : [p] "r"(buf) : "memory"); h = fold(h, a.u); \
        (void)t; } while (0)
K(fp) {
    u64 s = seed, h = seed;
    for (u64 i = 0; i < n; i++) {
        u64 x = fpick(&s), y = fpick(&s);
        FP2("addsd"); FP2("subsd"); FP2("mulsd"); FP2("divsd"); FP2("minsd"); FP2("maxsd");
        { dbl a, b; a.u = x; b.u = y; asm("sqrtsd %[b], %[a]" : [a] "+x"(a.d) : [b] "x"(b.d)); h = fold(h, a.u); }
        { dbl a, b; u8 cf, zf, pf; a.u = x; b.u = y;
          asm("ucomisd %[b], %[a]" : "=@ccc"(cf), "=@ccz"(zf), "=@ccp"(pf) : [a] "x"(a.d), [b] "x"(b.d)); h = fold(h, cf | zf << 1 | pf << 2);
          asm("comisd %[b], %[a]" : "=@ccc"(cf), "=@ccz"(zf), "=@ccp"(pf) : [a] "x"(a.d), [b] "x"(b.d)); h = fold(h, cf | zf << 1 | pf << 2);
          u8 sf, of; asm("ucomisd %[b], %[a]" : "=@ccs"(sf), "=@cco"(of) : [a] "x"(a.d), [b] "x"(b.d)); h = fold(h, sf | of << 1);
          *(u64 *)(buf + 264) = y;
          asm("ucomisd 264(%[p]), %[a]" : "=@ccc"(cf), "=@ccz"(zf), "=@ccp"(pf) : [a] "x"(a.d), [p] "r"(buf) : "memory"); h = fold(h, cf | zf << 1 | pf << 2); }
        { dbl a; a.u = x; i32 r32; i64 r64;
          asm("cvttsd2si %[a], %k[r]" : [r] "=r"(r32) : [a] "x"(a.d)); h = fold(h, (u32)r32);
          asm("cvttsd2si %[a], %q[r]" : [r] "=r"(r64) : [a] "x"(a.d)); h = fold(h, (u64)r64);
          *(u64 *)(buf + 272) = x;
          asm("cvttsd2si 272(%[p]), %k[r]" : [r] "=r"(r32) : [p] "r"(buf) : "memory"); h = fold(h, (u32)r32);
          asm("cvttsd2si 272(%[p]), %q[r]" : [r] "=r"(r64) : [p] "r"(buf) : "memory"); h = fold(h, (u64)r64); }
        { dbl a; u64 v = pick(&s, 64); a.u = y; i32 v32 = (i32)v; i64 v64 = (i64)v;
          asm("cvtsi2sdl %[v], %[a]" : [a] "+x"(a.d) : [v] "r"(v32)); h = fold(h, a.u);
          a.u = y; asm("cvtsi2sdq %[v], %[a]" : [a] "+x"(a.d) : [v] "r"(v64)); h = fold(h, a.u);
          *(i32 *)(buf + 280) = v32; a.u = y; asm("cvtsi2sdl 280(%[p]), %[a]" : [a] "+x"(a.d) : [p] "r"(buf) : "memory"); h = fold(h, a.u);
          *(i64 *)(buf + 288) = v64; a.u = y; asm("cvtsi2sdq 288(%[p]), %[a]" : [a] "+x"(a.d) : [p] "r"(buf) : "memory"); h = fold(h, a.u); }
        { dbl a, b; a.u = x; b.u = y;
          asm("xorpd %[b], %[a]" : [a] "+x"(a.d) : [b] "x"(b.d)); h = fold(h, a.u); a.u = x;
          asm("andpd %[b], %[a]" : [a] "+x"(a.d) : [b] "x"(b.d)); h = fold(h, a.u); a.u = x;
          asm("andnpd %[b], %[a]" : [a] "+x"(a.d) : [b] "x"(b.d)); h = fold(h, a.u); a.u = x;
          asm("orpd %[b], %[a]" : [a] "+x"(a.d) : [b] "x"(b.d)); h = fold(h, a.u); a.u = x;
          asm("xorps %[b], %[a]" : [a] "+x"(a.d) : [b] "x"(b.d)); h = fold(h, a.u); }
        { dbl a, b; u64 g; a.u = x; b.u = y;
          asm("movq %[a], %[g]" : [g] "=r"(g) : [a] "x"(a.d)); h = fold(h, g);
          asm("movq %[g], %[a]" : [a] "=x"(b.d) : [g] "r"(y)); h = fold(h, b.u);
          u32 g32; asm("movd %[a], %[g]" : [g] "=r"(g32) : [a] "x"(a.d)); h = fold(h, g32);
          asm("movd %k[g], %[a]" : [a] "=x"(b.d) : [g] "r"(y)); h = fold(h, b.u);
          *(u64 *)(buf + 296) = x; a.u = 0;
          asm("movsd 296(%[p]), %[a]" : [a] "=x"(a.d) : [p] "r"(buf) : "memory"); h = fold(h, a.u);
          asm("movsd %[a], 304(%[p])" : : [a] "x"(b.d), [p] "r"(buf) : "memory"); h = fold(h, *(u64 *)(buf + 304));
          asm("movapd %[a], %[b]" : [b] "=x"(b.d) : [a] "x"(a.d)); h = fold(h, b.u); }
    }
    return h;
}

/* ---- stack ops, indirect calls/jumps (runtime lookup path), assorted forms ---- */
typedef u64 (*fn3)(u64, u64, u64);
static __attribute__((noinline)) u64 hf1(u64 a, u64 b, u64 c) { return (a * 3 + b) ^ c; }
static __attribute__((noinline)) u64 hf2(u64 a, u64 b, u64 c) { return (a << 1) - b + (c >> 3); }
static __attribute__((noinline)) u64 hf3(u64 a, u64 b, u64 c) { return a ^ (b * 0x9E3779B1u) ^ (c + 7); }
K(ctl) {
    u64 s = seed, h = seed;
    for (u64 i = 0; i < n; i++) {
        u64 a = pick(&s, 64), b = pick(&s, 64), c = pick(&s, 64), r;
        asm volatile("pushq $-7\n\tpopq %[r]" : [r] "=r"(r) : : "memory"); h = fold(h, r);
        asm volatile("pushq $0x1234567\n\tpushq %[a]\n\tpopq %[r]\n\taddq $8, %%rsp" : [r] "=r"(r) : [a] "r"(a) : "memory", "cc"); h = fold(h, r);
        /* indirect call through a register and through memory (function addresses taken at run time) */
        fn3 volatile tab[3]; tab[0] = hf1; tab[1] = hf2; tab[2] = hf3;
        fn3 f = tab[rnd(&s) % 3];
        h = fold(h, f(a, b, c));
        u64 fp = (u64)tab[rnd(&s) % 3];
        *(u64 *)(buf + 400) = fp;
        asm volatile("callq *400(%[p])" : "=a"(r), "+D"(a), "+S"(b), "+d"(c) : [p] "r"(buf)
                     : "rcx", "r8", "r9", "r10", "r11", "memory", "cc", "xmm0", "xmm1", "xmm2", "xmm3", "xmm4", "xmm5", "xmm6", "xmm7",
                       "xmm8", "xmm9", "xmm10", "xmm11", "xmm12", "xmm13", "xmm14", "xmm15");
        h = fold(h, r);
        /* indirect jumps to labels that are only reachable indirectly */
        void *tg[3] = {&&L0, &&L1, &&L2};
        void *t = tg[rnd(&s) % 3];
        *(void **)(buf + 408) = t;
        if (a & 1) asm goto("jmpq *%[t]" : : [t] "r"(t) : : L0, L1, L2);
        else asm goto("jmpq *408(%[p])" : : [p] "r"(buf) : "memory" : L0, L1, L2);
        L0: h = fold(h, 100); goto done;
        L1: h = fold(h, 200); goto done;
        L2: h = fold(h, 300);
        done:
        *(u64 *)(buf + 400) = 0; *(u64 *)(buf + 408) = 0;   /* no host addresses may leak into the buffer hash */
    }
    return h;
}

/* ---- remaining operand forms ---- */
K(forms) {
    u64 s = seed, h = seed;
    for (u64 i = 0; i < n; i++) {
        u64 x = pick(&s, 64), y = pick(&s, 64), r;
        u64 *p = (u64 *)(buf + 512); *p = y; *(u64 *)(buf + 520) = ~y;
        /* loads at byte/word width preserve the upper bits of the destination */
        r = x; asm("movb 512(%[p]), %%al" : "+a"(r) : [p] "r"(buf) : "memory"); h = fold(h, r);
        r = x; asm("movw 512(%[p]), %%ax" : "+a"(r) : [p] "r"(buf) : "memory"); h = fold(h, r);
        r = x; asm("movb 512(%[p]), %%ah" : "+a"(r) : [p] "r"(buf) : "memory"); h = fold(h, r);
        r = x; asm("movl 512(%[p]), %%eax" : "+a"(r) : [p] "r"(buf) : "memory"); h = fold(h, r);
        r = x; asm("movb %%al, 530(%[p])" : : "a"(r), [p] "r"(buf) : "memory"); h = fold(h, *(u64 *)(buf + 528));
        r = x; asm("movb %%ah, 531(%[p])" : : "a"(r), [p] "r"(buf) : "memory"); h = fold(h, *(u64 *)(buf + 528));
        /* one-operand mul/imul/div through memory */
        { u64 a = x, d = 0x13; *(u64 *)(buf + 536) = y; u8 cf, of;
          asm("mulq 536(%[p])" : "+a"(a), "+d"(d), "=@ccc"(cf), "=@cco"(of) : [p] "r"(buf) : "memory", "cc"); h = fold(h, a ^ d ^ (u64)cf << 63);
          a = x; d = 0x13; asm("imulq 536(%[p])" : "+a"(a), "+d"(d), "=@ccc"(cf), "=@cco"(of) : [p] "r"(buf) : "memory", "cc"); h = fold(h, a ^ d ^ (u64)cf << 63);
          i64 sa = (i64)x, sd = sa < 0 ? -1 : 0, dv = (i64)(y | 3); if (dv == -1) dv = 5; *(i64 *)(buf + 536) = dv;
          asm("idivq 536(%[p])" : "+a"(sa), "+d"(sd) : [p] "r"(buf) : "memory", "cc"); h = fold(h, (u64)sa ^ (u64)sd);
          u32 ua = (u32)x, ud = 0; *(u32 *)(buf + 536) = (u32)y | 1;
          asm("mull 536(%[p])" : "+a"(ua), "+d"(ud) : [p] "r"(buf) : "memory", "cc"); h = fold(h, ua ^ (u64)ud << 32);
          u8 al = (u8)x; u16 ax = al; *(u8 *)(buf + 536) = (u8)y;
          asm("mulb 536(%[p])" : "+a"(ax) : [p] "r"(buf) : "memory", "cc"); h = fold(h, ax);
          ax = (u16)(i16)(i8)x; asm("imulb 536(%[p])" : "+a"(ax) : [p] "r"(buf) : "memory", "cc"); h = fold(h, ax); }
        /* reg,mem test; sse logic/sqrt/movsd reg forms through memory */
        { u8 cf, zf, sf, of, pf; u64 a = x; *(u64 *)(buf + 544) = y;
          asm("testq 544(%[p]), %[a]" : FLAG_OUT : [a] "r"(a), [p] "r"(buf) : "memory", "cc"); h = fold(h, FLAGS5(cf, zf, sf, of, pf)); }
        { dbl a, b; a.u = fpick(&s); b.u = fpick(&s); u64 *q = (u64 *)(buf + 560); q[0] = b.u; q[1] = fpick(&s);
          asm("sqrtsd 560(%[p]), %[a]" : [a] "+x"(a.d) : [p] "r"(buf) : "memory"); h = fold(h, a.u); a.u = fpick(&s);
          asm("xorpd 560(%[p]), %[a]" : [a] "+x"(a.d) : [p] "r"(buf) : "memory"); h = fold(h, a.u); a.u = fpick(&s);
          asm("andpd 560(%[p]), %[a]" : [a] "+x"(a.d) : [p] "r"(buf) : "memory"); h = fold(h, a.u); a.u = fpick(&s);
          asm("andnpd 560(%[p]), %[a]" : [a] "+x"(a.d) : [p] "r"(buf) : "memory"); h = fold(h, a.u); a.u = fpick(&s);
          asm("orpd 560(%[p]), %[a]" : [a] "+x"(a.d) : [p] "r"(buf) : "memory"); h = fold(h, a.u);
          dbl t = a; a.u = fpick(&s); asm("movsd %[b], %[a]" : [a] "+x"(a.d) : [b] "x"(t.d)); h = fold(h, a.u);
          /* 128-bit moves and bitwise ops move both lanes */
          asm("movups 560(%[p]), %[a]\n\tmovups %[a], 576(%[p])" : [a] "=x"(t.d) : [p] "r"(buf) : "memory"); h = fold(h, *(u64 *)(buf + 576) ^ *(u64 *)(buf + 584)); }
    }
    return h;
}
