/* SIGIL3 shared micro-op semantics.
 *
 * This header is the ONE definition of what every micro-op means. It is
 * deliberately independent of the dispatch loop: each op is a `static inline`
 * function over an explicit guest-state struct plus the op's record. The
 * threaded interpreter (interp/suite_sigil.cpp) calls these from its gadgets;
 * a static recompiler can emit C that includes this header and calls the very
 * same functions with the (constant) record of each program point, i.e. the
 * interpreter partially evaluated over a program.
 *
 * C99 / C++ compatible. Needs from the embedding program:
 *     void sg_fatal(const char *msg) __attribute__((noreturn));
 *
 * Control-transfer ops (JMP, JCC, CALL*, RET, JMP_IND*) are NOT here as whole
 * ops, because "where next" is the embedder's business; this header gives the
 * pieces: sg_cond() for JCC, sg_push()/sg_pop() for CALL/RET.
 *
 * Model notes (exact x86-64 semantics unless listed in ir/SIGIL_IR.md section
 * "Known approximations"):
 *  - Flags CF ZF SF OF are stored eagerly; PF is derived from the low byte of
 *    the last result (pfv). AF is not modelled (nothing in the suite consumes it).
 *  - Register fields: 0..15 GPR, 16 = constant zero (used as "no base/index"),
 *    17..19 scratch temps, 24..27 = AH,CH,DH,BH (byte ops only).
 *  - 32-bit writes zero-extend to 64; 8/16-bit writes preserve the upper bits.
 *  - Guest pointers are host pointers. */
#ifndef SIGIL_SEMANTICS_H
#define SIGIL_SEMANTICS_H
#include <stdint.h>
#include <string.h>
#include <math.h>

#ifdef __cplusplus
extern "C" {
#endif
void sg_fatal(const char *msg) __attribute__((noreturn));

typedef struct sg_insn {
    uint16_t op;      /* family id (order in sigil_ops.def) */
    uint8_t  w;       /* operand width in bytes (1,2,4,8); source width for movzx/movsx */
    uint8_t  w2;      /* destination width for movzx/movsx */
    uint8_t  cc;      /* x86 condition code 0..15 (O NO B AE E NE BE A S NS P NP L GE LE G) */
    uint8_t  d;       /* destination register / xmm index */
    uint8_t  s;       /* source register / xmm index */
    uint8_t  base;    /* address base reg (16 = none) */
    uint8_t  idx;     /* address index reg (16 = none) */
    uint8_t  scale;   /* 1,2,4,8 */
    uint8_t  flags;   /* SG_F_* relocation bits (consumed at load time) */
    uint8_t  pad;
    int32_t  tgt;     /* program index (JMP/JCC/CALL_D) or jump-table id (JMP_IND*) */
    int64_t  disp;    /* address displacement; guest VA when SG_F_DISP_RELOC */
    int64_t  imm;     /* immediate; return address VA for CALL_* (SG_F_IMM_RELOC) */
} sg_insn;

#define SG_F_DISP_RELOC 1   /* disp is a guest VA: loader adds image delta */
#define SG_F_IMM_RELOC  2   /* imm  is a guest VA: loader adds image delta */

#define SG_R_ZERO 16
#define SG_R_T0   17
#define SG_R_T1   18
#define SG_R_T2   19
#define SG_R_HI8  24

typedef struct sg_state {
    uint64_t r[32];
    uint64_t x[16][2];
    uint8_t cf, zf, sf, of;
    uint8_t pfv;          /* PF = even parity of this byte */
} sg_state;

#define SG_INL static inline __attribute__((always_inline))

/* ---- operand access --------------------------------------------------- */
SG_INL uint64_t sg_mask(int w) { return w == 8 ? ~0ull : ((1ull << (8 * w)) - 1); }
SG_INL uint64_t sg_sext(uint64_t v, int w) {          /* sign-extend a w-byte value to 64 */
    switch (w) { case 1: return (uint64_t)(int64_t)(int8_t)v; case 2: return (uint64_t)(int64_t)(int16_t)v;
                 case 4: return (uint64_t)(int64_t)(int32_t)v; default: return v; }
}
SG_INL uint64_t sg_get(const sg_state *s, unsigned r, int w) {
    if (w == 1 && r >= SG_R_HI8) return (s->r[r - SG_R_HI8] >> 8) & 0xff;
    return s->r[r] & sg_mask(w);
}
SG_INL void sg_set(sg_state *s, unsigned r, uint64_t v, int w) {
    switch (w) {
    case 8: s->r[r] = v; break;
    case 4: s->r[r] = (uint32_t)v; break;                                   /* zero-extends */
    case 2: s->r[r] = (s->r[r] & ~0xffffull) | (v & 0xffff); break;         /* preserves */
    default:
        if (r >= SG_R_HI8) s->r[r - SG_R_HI8] = (s->r[r - SG_R_HI8] & ~0xff00ull) | ((v & 0xff) << 8);
        else s->r[r] = (s->r[r] & ~0xffull) | (v & 0xff);
    }
}
SG_INL uint64_t sg_ea(const sg_state *s, const sg_insn *i) {
    return s->r[i->base] + s->r[i->idx] * i->scale + (uint64_t)i->disp;
}
SG_INL uint64_t sg_ld(uint64_t a, int w) {
    switch (w) {
    case 1: return *(const uint8_t *)a;
    case 2: { uint16_t v; memcpy(&v, (const void *)a, 2); return v; }
    case 4: { uint32_t v; memcpy(&v, (const void *)a, 4); return v; }
    default: { uint64_t v; memcpy(&v, (const void *)a, 8); return v; }
    }
}
SG_INL void sg_st(uint64_t a, uint64_t v, int w) {
    switch (w) {
    case 1: *(uint8_t *)a = (uint8_t)v; break;
    case 2: { uint16_t t = (uint16_t)v; memcpy((void *)a, &t, 2); break; }
    case 4: { uint32_t t = (uint32_t)v; memcpy((void *)a, &t, 4); break; }
    default: memcpy((void *)a, &v, 8);
    }
}

/* ---- flags ------------------------------------------------------------ */
SG_INL void sg_szp(sg_state *s, uint64_t r, int w) {
    r &= sg_mask(w);
    s->zf = (r == 0); s->sf = (uint8_t)((r >> (8 * w - 1)) & 1); s->pfv = (uint8_t)r;
}
SG_INL int sg_pf(const sg_state *s) { return !(__builtin_popcount(s->pfv) & 1); }
SG_INL int sg_cond(const sg_state *s, unsigned cc) {
    int r;
    switch (cc >> 1) {
    case 0: r = s->of; break;                                  /* O  */
    case 1: r = s->cf; break;                                  /* B  */
    case 2: r = s->zf; break;                                  /* E  */
    case 3: r = s->cf | s->zf; break;                          /* BE */
    case 4: r = s->sf; break;                                  /* S  */
    case 5: r = sg_pf(s); break;                               /* P  */
    case 6: r = s->sf != s->of; break;                         /* L  */
    default: r = s->zf | (s->sf != s->of); break;              /* LE */
    }
    return (cc & 1) ? !r : r;
}

/* ---- ALU kernels: compute result at width w and set flags -------------- */
SG_INL uint64_t sg_alu_ADD(sg_state *s, uint64_t a, uint64_t b, int w) {
    uint64_t m = sg_mask(w); a &= m; b &= m;
    uint64_t r = (a + b) & m;
    s->cf = r < a; s->of = (uint8_t)((((a ^ r) & (b ^ r)) >> (8 * w - 1)) & 1); sg_szp(s, r, w);
    return r;
}
SG_INL uint64_t sg_alu_ADC(sg_state *s, uint64_t a, uint64_t b, int w) {
    uint64_t m = sg_mask(w), c = s->cf; a &= m; b &= m;
    uint64_t r = (a + b + c) & m;
    s->cf = c ? (r <= a) : (r < a); s->of = (uint8_t)((((a ^ r) & (b ^ r)) >> (8 * w - 1)) & 1); sg_szp(s, r, w);
    return r;
}
SG_INL uint64_t sg_alu_SUB(sg_state *s, uint64_t a, uint64_t b, int w) {
    uint64_t m = sg_mask(w); a &= m; b &= m;
    uint64_t r = (a - b) & m;
#ifndef SG_NAIVE_FLAGS
    s->cf = a < b; sg_szp(s, r, w);
    s->zf = (a == b);
    s->of = (uint8_t)(s->sf ^ ((int64_t)sg_sext(a, w) < (int64_t)sg_sext(b, w)));
#else
    s->cf = a < b; s->of = (uint8_t)((((a ^ b) & (a ^ r)) >> (8 * w - 1)) & 1); sg_szp(s, r, w);
#endif
    return r;
}
SG_INL uint64_t sg_alu_SBB(sg_state *s, uint64_t a, uint64_t b, int w) {
    uint64_t m = sg_mask(w), c = s->cf; a &= m; b &= m;
    uint64_t r = (a - b - c) & m;
    s->cf = c ? (a <= b) : (a < b); s->of = (uint8_t)((((a ^ b) & (a ^ r)) >> (8 * w - 1)) & 1); sg_szp(s, r, w);
    return r;
}
SG_INL uint64_t sg_alu_CMP(sg_state *s, uint64_t a, uint64_t b, int w) { return sg_alu_SUB(s, a, b, w); }
SG_INL uint64_t sg_alu_AND(sg_state *s, uint64_t a, uint64_t b, int w) {
    uint64_t r = (a & b) & sg_mask(w); s->cf = 0; s->of = 0; sg_szp(s, r, w); return r;
}
SG_INL uint64_t sg_alu_TEST(sg_state *s, uint64_t a, uint64_t b, int w) { return sg_alu_AND(s, a, b, w); }
SG_INL uint64_t sg_alu_OR(sg_state *s, uint64_t a, uint64_t b, int w) {
    uint64_t r = (a | b) & sg_mask(w); s->cf = 0; s->of = 0; sg_szp(s, r, w); return r;
}
SG_INL uint64_t sg_alu_XOR(sg_state *s, uint64_t a, uint64_t b, int w) {
    uint64_t r = (a ^ b) & sg_mask(w); s->cf = 0; s->of = 0; sg_szp(s, r, w); return r;
}

#define SG_DEF_ALU(K, WB)                                                                     \
SG_INL void sg_op_##K##_RR(sg_state *s, const sg_insn *i, const int w) {                      \
    uint64_t r = sg_alu_##K(s, sg_get(s, i->d, w), sg_get(s, i->s, w), w);                    \
    if (WB) sg_set(s, i->d, r, w); }                                                          \
SG_INL void sg_op_##K##_RI(sg_state *s, const sg_insn *i, const int w) {                      \
    uint64_t r = sg_alu_##K(s, sg_get(s, i->d, w), (uint64_t)i->imm, w);                      \
    if (WB) sg_set(s, i->d, r, w); }                                                          \
SG_INL void sg_op_##K##_RM(sg_state *s, const sg_insn *i, const int w) {                      \
    uint64_t r = sg_alu_##K(s, sg_get(s, i->d, w), sg_ld(sg_ea(s, i), w), w);                 \
    if (WB) sg_set(s, i->d, r, w); }                                                          \
SG_INL void sg_op_##K##_MR(sg_state *s, const sg_insn *i, const int w) {                      \
    uint64_t ea = sg_ea(s, i);                                                                \
    uint64_t r = sg_alu_##K(s, sg_ld(ea, w), sg_get(s, i->s, w), w);                          \
    if (WB) sg_st(ea, r, w); }                                                                \
SG_INL void sg_op_##K##_MI(sg_state *s, const sg_insn *i, const int w) {                      \
    uint64_t ea = sg_ea(s, i);                                                                \
    uint64_t r = sg_alu_##K(s, sg_ld(ea, w), (uint64_t)i->imm, w);                            \
    if (WB) sg_st(ea, r, w); }
SG_DEF_ALU(ADD, 1) SG_DEF_ALU(OR, 1) SG_DEF_ALU(ADC, 1) SG_DEF_ALU(SBB, 1)
SG_DEF_ALU(AND, 1) SG_DEF_ALU(SUB, 1) SG_DEF_ALU(XOR, 1) SG_DEF_ALU(CMP, 0) SG_DEF_ALU(TEST, 0)

/* ---- unary ------------------------------------------------------------ */
SG_INL uint64_t sg_un_NOT(sg_state *s, uint64_t a, int w) { (void)s; return ~a & sg_mask(w); }
SG_INL uint64_t sg_un_NEG(sg_state *s, uint64_t a, int w) {
    a &= sg_mask(w); uint64_t r = (0 - a) & sg_mask(w);
    s->cf = a != 0; s->of = (a == (1ull << (8 * w - 1))); sg_szp(s, r, w); return r;
}
SG_INL uint64_t sg_un_INC(sg_state *s, uint64_t a, int w) {
    a &= sg_mask(w); uint64_t r = (a + 1) & sg_mask(w);
    s->of = (r == (1ull << (8 * w - 1))); sg_szp(s, r, w); return r;          /* CF unchanged */
}
SG_INL uint64_t sg_un_DEC(sg_state *s, uint64_t a, int w) {
    a &= sg_mask(w); uint64_t r = (a - 1) & sg_mask(w);
    s->of = (a == (1ull << (8 * w - 1))); sg_szp(s, r, w); return r;          /* CF unchanged */
}
#define SG_DEF_UN(K)                                                                          \
SG_INL void sg_op_##K##_R(sg_state *s, const sg_insn *i, const int w) {                       \
    sg_set(s, i->d, sg_un_##K(s, sg_get(s, i->d, w), w), w); }                                \
SG_INL void sg_op_##K##_M(sg_state *s, const sg_insn *i, const int w) {                       \
    uint64_t ea = sg_ea(s, i); sg_st(ea, sg_un_##K(s, sg_ld(ea, w), w), w); }
SG_DEF_UN(NOT) SG_DEF_UN(NEG) SG_DEF_UN(INC) SG_DEF_UN(DEC)

/* ---- shifts / rotates -------------------------------------------------- */
enum { SG_SHL, SG_SHR, SG_SAR, SG_ROL, SG_ROR };
SG_INL uint64_t sg_shift(sg_state *s, int kind, uint64_t a, uint64_t cnt, int w) {
    const int bits = 8 * w;
    uint64_t m = sg_mask(w);
    a &= m;
    cnt &= (w == 8) ? 63 : 31;
    if (cnt == 0) return a;                         /* flags untouched */
    uint64_t r;
    switch (kind) {
    case SG_SHL:
        r = (cnt >= (uint64_t)bits) ? 0 : (a << cnt) & m;
        s->cf = (cnt <= (uint64_t)bits) ? (uint8_t)((a >> (bits - cnt)) & 1) : 0;
        s->of = (uint8_t)(((r >> (bits - 1)) ^ s->cf) & 1); sg_szp(s, r, w); return r;
    case SG_SHR:
        r = (cnt >= (uint64_t)bits) ? 0 : a >> cnt;
        s->cf = (cnt <= (uint64_t)bits) ? (uint8_t)((a >> (cnt - 1)) & 1) : 0;
        s->of = (uint8_t)((a >> (bits - 1)) & 1); sg_szp(s, r, w); return r;
    case SG_SAR: {
        int64_t sa = (int64_t)sg_sext(a, w);
        uint64_t c = cnt >= (uint64_t)bits ? (uint64_t)(bits - 1) : cnt;     /* sign fill */
        r = (uint64_t)(sa >> c) & m;
        s->cf = (uint8_t)(((uint64_t)sa >> (cnt >= (uint64_t)bits ? bits - 1 : cnt - 1)) & 1);
        s->of = 0; sg_szp(s, r, w); return r; }
    case SG_ROL: {
        uint64_t c = cnt % (uint64_t)bits;
        r = c ? ((a << c) | (a >> (bits - c))) & m : a;
        s->cf = (uint8_t)(r & 1); s->of = (uint8_t)(((r >> (bits - 1)) ^ s->cf) & 1); return r; }
    default: {
        uint64_t c = cnt % (uint64_t)bits;
        r = c ? ((a >> c) | (a << (bits - c))) & m : a;
        s->cf = (uint8_t)((r >> (bits - 1)) & 1);
        s->of = (uint8_t)(((r >> (bits - 1)) ^ (r >> (bits - 2))) & 1); return r; }
    }
}
#define SG_DEF_SHIFT(NAME, KIND)                                                              \
SG_INL void sg_op_##NAME##_RI(sg_state *s, const sg_insn *i, const int w) {                   \
    sg_set(s, i->d, sg_shift(s, KIND, sg_get(s, i->d, w), (uint64_t)i->imm, w), w); }         \
SG_INL void sg_op_##NAME##_RC(sg_state *s, const sg_insn *i, const int w) {                   \
    sg_set(s, i->d, sg_shift(s, KIND, sg_get(s, i->d, w), s->r[1] & 0xff, w), w); }           \
SG_INL void sg_op_##NAME##_MI(sg_state *s, const sg_insn *i, const int w) {                   \
    uint64_t ea = sg_ea(s, i); sg_st(ea, sg_shift(s, KIND, sg_ld(ea, w), (uint64_t)i->imm, w), w); } \
SG_INL void sg_op_##NAME##_MC(sg_state *s, const sg_insn *i, const int w) {                   \
    uint64_t ea = sg_ea(s, i); sg_st(ea, sg_shift(s, KIND, sg_ld(ea, w), s->r[1] & 0xff, w), w); }
SG_DEF_SHIFT(SHL, SG_SHL) SG_DEF_SHIFT(SHR, SG_SHR) SG_DEF_SHIFT(SAR, SG_SAR)
SG_DEF_SHIFT(ROL, SG_ROL) SG_DEF_SHIFT(ROR, SG_ROR)

/* ---- multiply / divide -------------------------------------------------- */
SG_INL void sg_mul_core(sg_state *s, uint64_t b, int w, int is_signed) {
    uint64_t lo, hi; int ovf;
    if (w == 8) {
        if (is_signed) {
            __int128 p = (__int128)(int64_t)s->r[0] * (__int128)(int64_t)b;
            lo = (uint64_t)p; hi = (uint64_t)((unsigned __int128)p >> 64);
            ovf = (p != (__int128)(int64_t)lo);
        } else {
            unsigned __int128 p = (unsigned __int128)s->r[0] * b;
            lo = (uint64_t)p; hi = (uint64_t)(p >> 64); ovf = hi != 0;
        }
    } else {
        uint64_t m = sg_mask(w), a = s->r[0] & m; b &= m;
        if (is_signed) {
            int64_t p = (int64_t)sg_sext(a, w) * (int64_t)sg_sext(b, w);
            lo = (uint64_t)p & m; hi = ((uint64_t)p >> (8 * w)) & m;
            ovf = (p != (int64_t)sg_sext(lo, w));
        } else {
            uint64_t p = a * b;
            lo = p & m; hi = (p >> (8 * w)) & m; ovf = hi != 0;
        }
    }
    switch (w) {
    case 1: s->r[0] = (s->r[0] & ~0xffffull) | (lo | (hi << 8)); break;            /* ax */
    case 2: s->r[0] = (s->r[0] & ~0xffffull) | lo; s->r[2] = (s->r[2] & ~0xffffull) | hi; break;
    default: s->r[0] = lo; s->r[2] = hi; break;                                      /* w=4 zero-extends */
    }
    s->cf = s->of = (uint8_t)ovf;
    sg_szp(s, lo, w);   /* SF/ZF/PF are architecturally undefined after MUL */
}
SG_INL void sg_div_core(sg_state *s, uint64_t dv, int w, int is_signed) {
    uint64_t m = sg_mask(w); dv &= m;
    if (dv == 0) sg_fatal("divide error (divisor 0)");
    if (w == 8) {
        if (is_signed) {
            __int128 n = (__int128)(((unsigned __int128)s->r[2] << 64) | s->r[0]);
            __int128 d = (__int128)(int64_t)dv, qq, rr;
            if (d == -1) {
                if ((unsigned __int128)n == ((unsigned __int128)1 << 127)) sg_fatal("divide error (quotient overflow)");
                qq = -n; rr = 0;
            } else { qq = n / d; rr = n % d; }
            if (qq != (__int128)(int64_t)qq) sg_fatal("divide error (quotient overflow)");
            s->r[0] = (uint64_t)qq; s->r[2] = (uint64_t)rr;
        } else {
            unsigned __int128 n = ((unsigned __int128)s->r[2] << 64) | s->r[0];
            unsigned __int128 qq = n / dv;
            if (qq >> 64) sg_fatal("divide error (quotient overflow)");
            s->r[0] = (uint64_t)qq; s->r[2] = (uint64_t)(n % dv);
        }
        return;
    }
    const int bits = 8 * w;
    uint64_t n = (w == 1) ? (s->r[0] & 0xffff) : (((s->r[2] & m) << bits) | (s->r[0] & m));
    uint64_t q, rem;
    if (is_signed) {
        int64_t nn = (int64_t)sg_sext(n, 2 * w), d = (int64_t)sg_sext(dv, w), qq, rr;
        if (d == -1) {
            if (w == 4 && nn == INT64_MIN) sg_fatal("divide error (quotient overflow)");
            qq = -nn; rr = 0;
        } else { qq = nn / d; rr = nn % d; }
        if (qq != (int64_t)sg_sext((uint64_t)qq & m, w)) sg_fatal("divide error (quotient overflow)");
        q = (uint64_t)qq & m; rem = (uint64_t)rr & m;
    } else {
        uint64_t qq = n / dv;
        if (qq >> bits) sg_fatal("divide error (quotient overflow)");
        q = qq; rem = n % dv;
    }
    switch (w) {
    case 1: s->r[0] = (s->r[0] & ~0xffffull) | q | (rem << 8); break;
    case 2: s->r[0] = (s->r[0] & ~0xffffull) | q; s->r[2] = (s->r[2] & ~0xffffull) | rem; break;
    default: s->r[0] = q; s->r[2] = rem; break;               /* w==4: zero-extending */
    }
}
SG_INL void sg_op_MUL_R(sg_state *s, const sg_insn *i, const int w)   { sg_mul_core(s, sg_get(s, i->s, w), w, 0); }
SG_INL void sg_op_MUL_M(sg_state *s, const sg_insn *i, const int w)   { sg_mul_core(s, sg_ld(sg_ea(s, i), w), w, 0); }
SG_INL void sg_op_IMUL1_R(sg_state *s, const sg_insn *i, const int w) { sg_mul_core(s, sg_get(s, i->s, w), w, 1); }
SG_INL void sg_op_IMUL1_M(sg_state *s, const sg_insn *i, const int w) { sg_mul_core(s, sg_ld(sg_ea(s, i), w), w, 1); }
SG_INL void sg_op_DIV_R(sg_state *s, const sg_insn *i, const int w)   { sg_div_core(s, sg_get(s, i->s, w), w, 0); }
SG_INL void sg_op_DIV_M(sg_state *s, const sg_insn *i, const int w)   { sg_div_core(s, sg_ld(sg_ea(s, i), w), w, 0); }
SG_INL void sg_op_IDIV_R(sg_state *s, const sg_insn *i, const int w)  { sg_div_core(s, sg_get(s, i->s, w), w, 1); }
SG_INL void sg_op_IDIV_M(sg_state *s, const sg_insn *i, const int w)  { sg_div_core(s, sg_ld(sg_ea(s, i), w), w, 1); }

/* two/three-operand imul: result truncated to w, CF=OF=signed overflow */
SG_INL uint64_t sg_imul2(sg_state *s, uint64_t a, uint64_t b, int w) {
    uint64_t m = sg_mask(w), r; int ovf;
    if (w == 8) {
        __int128 p = (__int128)(int64_t)a * (__int128)(int64_t)b;
        r = (uint64_t)p; ovf = (p != (__int128)(int64_t)r);
    } else {
        int64_t p = (int64_t)sg_sext(a, w) * (int64_t)sg_sext(b, w);
        r = (uint64_t)p & m; ovf = (p != (int64_t)sg_sext(r, w));
    }
    s->cf = s->of = (uint8_t)ovf; sg_szp(s, r, w);
    return r;
}
SG_INL void sg_op_IMUL_RR(sg_state *s, const sg_insn *i, const int w)  { sg_set(s, i->d, sg_imul2(s, sg_get(s, i->d, w), sg_get(s, i->s, w), w), w); }
SG_INL void sg_op_IMUL_RM(sg_state *s, const sg_insn *i, const int w)  { sg_set(s, i->d, sg_imul2(s, sg_get(s, i->d, w), sg_ld(sg_ea(s, i), w), w), w); }
SG_INL void sg_op_IMUL_RRI(sg_state *s, const sg_insn *i, const int w) { sg_set(s, i->d, sg_imul2(s, sg_get(s, i->s, w), (uint64_t)i->imm, w), w); }
SG_INL void sg_op_IMUL_RMI(sg_state *s, const sg_insn *i, const int w) { sg_set(s, i->d, sg_imul2(s, sg_ld(sg_ea(s, i), w), (uint64_t)i->imm, w), w); }

/* ---- integer data movement ------------------------------------------- */
SG_INL void sg_op_NOP(sg_state *s, const sg_insn *i) { (void)s; (void)i; }
SG_INL void sg_op_MOV_RR(sg_state *s, const sg_insn *i, const int w) { sg_set(s, i->d, sg_get(s, i->s, w), w); }
SG_INL void sg_op_MOV_RI(sg_state *s, const sg_insn *i, const int w) { sg_set(s, i->d, (uint64_t)i->imm, w); }
SG_INL void sg_op_LOAD(sg_state *s, const sg_insn *i, const int w)   { sg_set(s, i->d, sg_ld(sg_ea(s, i), w), w); }
SG_INL void sg_op_STORE(sg_state *s, const sg_insn *i, const int w)  { sg_st(sg_ea(s, i), sg_get(s, i->s, w), w); }
SG_INL void sg_op_STORE_I(sg_state *s, const sg_insn *i, const int w){ sg_st(sg_ea(s, i), (uint64_t)i->imm, w); }
SG_INL void sg_op_LEA(sg_state *s, const sg_insn *i, const int w)    { sg_set(s, i->d, sg_ea(s, i), w); }
SG_INL void sg_op_MOVZX_RR(sg_state *s, const sg_insn *i, const int w) { sg_set(s, i->d, sg_get(s, i->s, w), i->w2); }
SG_INL void sg_op_MOVZX_LD(sg_state *s, const sg_insn *i, const int w) { sg_set(s, i->d, sg_ld(sg_ea(s, i), w), i->w2); }
SG_INL void sg_op_MOVSX_RR(sg_state *s, const sg_insn *i, const int w) { sg_set(s, i->d, sg_sext(sg_get(s, i->s, w), w), i->w2); }
SG_INL void sg_op_MOVSX_LD(sg_state *s, const sg_insn *i, const int w) { sg_set(s, i->d, sg_sext(sg_ld(sg_ea(s, i), w), w), i->w2); }
SG_INL void sg_op_XCHG_RR(sg_state *s, const sg_insn *i, const int w) {
    uint64_t a = sg_get(s, i->d, w), b = sg_get(s, i->s, w);
    sg_set(s, i->d, b, w); sg_set(s, i->s, a, w);
}
SG_INL void sg_op_BSWAP(sg_state *s, const sg_insn *i, const int w) {
    uint64_t v = s->r[i->d];
    s->r[i->d] = (w == 8) ? __builtin_bswap64(v) : (uint64_t)__builtin_bswap32((uint32_t)v);
}
SG_INL void sg_op_CMOV_RR(sg_state *s, const sg_insn *i, const int w) {
    uint64_t v = sg_cond(s, i->cc) ? sg_get(s, i->s, w) : sg_get(s, i->d, w);
    sg_set(s, i->d, v, w);       /* 32-bit form zero-extends even when the condition is false */
}
SG_INL void sg_op_CMOV_LD(sg_state *s, const sg_insn *i, const int w) {
    uint64_t t = sg_ld(sg_ea(s, i), w);
    sg_set(s, i->d, sg_cond(s, i->cc) ? t : sg_get(s, i->d, w), w);
}
SG_INL void sg_op_SETCC_R(sg_state *s, const sg_insn *i) { sg_set(s, i->d, (uint64_t)sg_cond(s, i->cc), 1); }
SG_INL void sg_op_SETCC_M(sg_state *s, const sg_insn *i) { sg_st(sg_ea(s, i), (uint64_t)sg_cond(s, i->cc), 1); }
SG_INL void sg_op_CDQ(sg_state *s, const sg_insn *i, const int w) {   /* cwd / cdq / cqo: rdx = sign(rax) */
    (void)i;
    uint64_t neg = (s->r[0] >> (8 * w - 1)) & 1;
    sg_set(s, 2, neg ? sg_mask(w) : 0, w);
}

/* stack: guest rsp is a host pointer into the guest stack */
SG_INL void sg_push(sg_state *s, uint64_t v) { s->r[4] -= 8; sg_st(s->r[4], v, 8); }
SG_INL uint64_t sg_pop(sg_state *s) { uint64_t v = sg_ld(s->r[4], 8); s->r[4] += 8; return v; }
SG_INL void sg_op_PUSH_R(sg_state *s, const sg_insn *i) { sg_push(s, s->r[i->d]); }
SG_INL void sg_op_PUSH_I(sg_state *s, const sg_insn *i) { sg_push(s, (uint64_t)i->imm); }
SG_INL void sg_op_POP_R(sg_state *s, const sg_insn *i)  { uint64_t v = sg_pop(s); s->r[i->d] = v; }
SG_INL void sg_op_LEAVE(sg_state *s, const sg_insn *i)  { (void)i; s->r[4] = s->r[5]; s->r[5] = sg_pop(s); }

/* ---- scalar double / 128-bit SSE ------------------------------------- */
SG_INL double sg_f64(uint64_t u) { double d; memcpy(&d, &u, 8); return d; }
SG_INL uint64_t sg_u64(double d) { uint64_t u; memcpy(&u, &d, 8); return u; }
#define SG_IS_NAN64(u) ((((u) >> 52) & 0x7ff) == 0x7ff && ((u) << 12) != 0)
/* x86 scalar-double NaN rules: if the first operand is a NaN return it quieted,
 * else if the second is a NaN return it quieted, else (invalid operation) the
 * default "real indefinite" QNaN. Called only when the host result is a NaN. */
#ifndef SG_NAIVE_FLAGS
static __attribute__((noinline, cold)) uint64_t sg_nan_fix(uint64_t a, uint64_t b) {
    if (SG_IS_NAN64(a)) return a | 0x0008000000000000ull;
    if (SG_IS_NAN64(b)) return b | 0x0008000000000000ull;
    return 0xFFF8000000000000ull;
}
#define SG_FP_BIN(NAME, EXPR)                                                                 \
SG_INL uint64_t sg_fp_##NAME(uint64_t a, uint64_t b) {                                        \
    double x = sg_f64(a), y = sg_f64(b), r = (EXPR);                                          \
    if (__builtin_expect(r != r, 0)) return sg_nan_fix(a, b);                                 \
    return sg_u64(r); }
#else
SG_INL uint64_t sg_nan_fix(uint64_t a, uint64_t b) {
    if (SG_IS_NAN64(a)) return a | 0x0008000000000000ull;
    if (SG_IS_NAN64(b)) return b | 0x0008000000000000ull;
    return 0xFFF8000000000000ull;
}
#define SG_FP_BIN(NAME, EXPR)                                                                 \
SG_INL uint64_t sg_fp_##NAME(uint64_t a, uint64_t b) {                                        \
    double x = sg_f64(a), y = sg_f64(b), r = (EXPR);                                          \
    if (r != r) return sg_nan_fix(a, b);                                                      \
    return sg_u64(r); }
#endif
SG_FP_BIN(ADD, x + y) SG_FP_BIN(SUB, x - y) SG_FP_BIN(MUL, x * y) SG_FP_BIN(DIV, x / y)
/* min/max return the SECOND operand on NaN or equal-compare (x86 semantics) */
SG_INL uint64_t sg_fp_MIN(uint64_t a, uint64_t b) { return (sg_f64(a) < sg_f64(b)) ? a : b; }
SG_INL uint64_t sg_fp_MAX(uint64_t a, uint64_t b) { return (sg_f64(a) > sg_f64(b)) ? a : b; }
SG_INL uint64_t sg_fp_SQRT(uint64_t a, uint64_t b) {       /* sqrtsd xmm_d, src: uses src only */
    (void)a;
    double r = __builtin_sqrt(sg_f64(b));
#ifndef SG_NAIVE_FLAGS
    if (__builtin_expect(r != r, 0)) return sg_nan_fix(b, b);
#else
    if (r != r) return sg_nan_fix(b, b);
#endif
    return sg_u64(r);
}
#define SG_DEF_FP(NAME)                                                                       \
SG_INL void sg_op_##NAME##SD_RR(sg_state *s, const sg_insn *i) { s->x[i->d][0] = sg_fp_##NAME(s->x[i->d][0], s->x[i->s][0]); } \
SG_INL void sg_op_##NAME##SD_RM(sg_state *s, const sg_insn *i) { s->x[i->d][0] = sg_fp_##NAME(s->x[i->d][0], sg_ld(sg_ea(s, i), 8)); }
SG_DEF_FP(ADD) SG_DEF_FP(SUB) SG_DEF_FP(MUL) SG_DEF_FP(DIV) SG_DEF_FP(MIN) SG_DEF_FP(MAX) SG_DEF_FP(SQRT)

SG_INL void sg_op_MOVSD_LD(sg_state *s, const sg_insn *i) { s->x[i->d][0] = sg_ld(sg_ea(s, i), 8); s->x[i->d][1] = 0; }
SG_INL void sg_op_MOVSD_ST(sg_state *s, const sg_insn *i) { sg_st(sg_ea(s, i), s->x[i->s][0], 8); }
SG_INL void sg_op_MOVSD_RR(sg_state *s, const sg_insn *i) { s->x[i->d][0] = s->x[i->s][0]; }   /* upper preserved */
SG_INL void sg_op_MOV128_LD(sg_state *s, const sg_insn *i) { uint64_t a = sg_ea(s, i); s->x[i->d][0] = sg_ld(a, 8); s->x[i->d][1] = sg_ld(a + 8, 8); }
SG_INL void sg_op_MOV128_ST(sg_state *s, const sg_insn *i) { uint64_t a = sg_ea(s, i); sg_st(a, s->x[i->s][0], 8); sg_st(a + 8, s->x[i->s][1], 8); }
SG_INL void sg_op_MOV128_RR(sg_state *s, const sg_insn *i) { uint64_t lo = s->x[i->s][0], hi = s->x[i->s][1]; s->x[i->d][0] = lo; s->x[i->d][1] = hi; }
SG_INL void sg_op_MOVQ_XR(sg_state *s, const sg_insn *i) { s->x[i->d][0] = s->r[i->s]; s->x[i->d][1] = 0; }
SG_INL void sg_op_MOVQ_RX(sg_state *s, const sg_insn *i) { s->r[i->d] = s->x[i->s][0]; }
SG_INL void sg_op_MOVD_XR(sg_state *s, const sg_insn *i) { s->x[i->d][0] = (uint32_t)s->r[i->s]; s->x[i->d][1] = 0; }
SG_INL void sg_op_MOVD_RX(sg_state *s, const sg_insn *i) { s->r[i->d] = (uint32_t)s->x[i->s][0]; }

SG_INL void sg_ucomi(sg_state *s, uint64_t a, uint64_t b) {
    double x = sg_f64(a), y = sg_f64(b);
    s->of = 0; s->sf = 0;
#ifndef SG_NAIVE_FLAGS
    s->cf = !(x >= y);
    s->zf = !(x > y) & !(x < y);
    s->pfv = (x == x) & (y == y);
#else
    if (x != x || y != y) { s->zf = 1; s->cf = 1; s->pfv = 0; }   /* unordered: ZF=PF=CF=1 */
    else if (x > y)       { s->zf = 0; s->cf = 0; s->pfv = 1; }
    else if (x < y)       { s->zf = 0; s->cf = 1; s->pfv = 1; }
    else                  { s->zf = 1; s->cf = 0; s->pfv = 1; }
#endif
}
SG_INL void sg_op_UCOMISD_RR(sg_state *s, const sg_insn *i) { sg_ucomi(s, s->x[i->d][0], s->x[i->s][0]); }
SG_INL void sg_op_UCOMISD_RM(sg_state *s, const sg_insn *i) { sg_ucomi(s, s->x[i->d][0], sg_ld(sg_ea(s, i), 8)); }

SG_INL void sg_op_CVTSI2SD_R(sg_state *s, const sg_insn *i, const int w) {
    uint64_t v = sg_get(s, i->s, w);
    s->x[i->d][0] = sg_u64(w == 8 ? (double)(int64_t)v : (double)(int32_t)v);
}
SG_INL void sg_op_CVTSI2SD_M(sg_state *s, const sg_insn *i, const int w) {
    uint64_t v = sg_ld(sg_ea(s, i), w);
    s->x[i->d][0] = sg_u64(w == 8 ? (double)(int64_t)v : (double)(int32_t)v);
}
SG_INL uint64_t sg_cvtt(uint64_t src, int w) {          /* truncating double -> int; out of range => "integer indefinite" */
    double x = sg_f64(src);
    if (w == 8) {
        if (!(x > -9223372036854775809.0 && x < 9223372036854775808.0)) return 0x8000000000000000ull;
        return (uint64_t)(int64_t)x;
    }
    if (!(x > -2147483649.0 && x < 2147483648.0)) return 0x80000000u;
    return (uint32_t)(int32_t)x;
}
SG_INL void sg_op_CVTTSD2SI_R(sg_state *s, const sg_insn *i, const int w) { sg_set(s, i->d, sg_cvtt(s->x[i->s][0], w), w); }
SG_INL void sg_op_CVTTSD2SI_M(sg_state *s, const sg_insn *i, const int w) { sg_set(s, i->d, sg_cvtt(sg_ld(sg_ea(s, i), 8), w), w); }

#define SG_DEF_LOGIC(NAME, EXPR)                                                              \
SG_INL void sg_op_##NAME##_RR(sg_state *s, const sg_insn *i) {                                \
    uint64_t a0 = s->x[i->d][0], a1 = s->x[i->d][1], b0 = s->x[i->s][0], b1 = s->x[i->s][1];  \
    s->x[i->d][0] = EXPR(a0, b0); s->x[i->d][1] = EXPR(a1, b1); }                             \
SG_INL void sg_op_##NAME##_RM(sg_state *s, const sg_insn *i) {                                \
    uint64_t ea = sg_ea(s, i), b0 = sg_ld(ea, 8), b1 = sg_ld(ea + 8, 8);                      \
    uint64_t a0 = s->x[i->d][0], a1 = s->x[i->d][1];                                          \
    s->x[i->d][0] = EXPR(a0, b0); s->x[i->d][1] = EXPR(a1, b1); }
#define SG_L_AND(a, b)  ((a) & (b))
#define SG_L_ANDN(a, b) (~(a) & (b))
#define SG_L_OR(a, b)   ((a) | (b))
#define SG_L_XOR(a, b)  ((a) ^ (b))
SG_DEF_LOGIC(ANDPD, SG_L_AND) SG_DEF_LOGIC(ANDNPD, SG_L_ANDN) SG_DEF_LOGIC(ORPD, SG_L_OR) SG_DEF_LOGIC(XORPD, SG_L_XOR)

#ifdef __cplusplus
}
#endif
#endif
