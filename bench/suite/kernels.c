/* SIGIL benchmark suite kernels.
 *
 * Uniform signature: uint64_t k_<name>(uint8_t *buf, uint64_t n, uint64_t seed)
 * buf is a SUITE_BUF_BYTES scratch buffer pre-filled from `seed` by the harness.
 * Rules: no libc, no globals except static const tables, fixed-width types,
 * defined behaviour only (unsigned wraparound, no signed overflow), every n is
 * valid (sizes are clamped). Buffers never contain host pointers, so bufhash is
 * identical across engines. FP kernels build their own doubles from integers
 * (random bytes would be NaN/Inf), and never produce NaN.
 * Built for x86_64 (the artifact Rosetta runs and SIGIL lifts) and for arm64
 * (native reference) from this same file. */
#include <stdint.h>

#define BUFSZ (4u << 20)
#define K(name) uint64_t k_##name(uint8_t *buf, uint64_t n, uint64_t seed)

typedef uint8_t u8; typedef uint16_t u16; typedef uint32_t u32; typedef uint64_t u64;
typedef int32_t i32; typedef int64_t i64;

static inline u64 fold(u64 h, u64 v) { h = (h ^ v) * 0x100000001b3ull; return h ^ (h >> 29); }
static inline u64 clampn(u64 n, u64 mx) { return n > mx ? mx : n; }
typedef union { double d; u64 u; } dbl;

/* ---- register-only integer / control ---------------------------------- */
K(collatz) {
    u64 total = 0, best = 0, off = seed & 0xffff;
    for (u64 i = 1; i <= n; i++) {
        u64 x = i + off, steps = 0;
        while (x != 1) { x = (x & 1) ? 3 * x + 1 : x >> 1; steps++; }
        total += steps;
        if (steps > best) best = steps;
    }
    return total ^ (best << 48);
}

__attribute__((noinline)) static u64 gcd64(u64 a, u64 b) {
    while (b) { u64 t = a % b; a = b; b = t; }
    return a;
}
K(gcd) {
    u64 *p = (u64 *)buf, sum = 0;
    n = clampn(n, BUFSZ / 16);
    for (u64 i = 0; i < n; i++) {
        u64 g = gcd64(p[2 * i], p[2 * i + 1]);
        p[2 * i] = g;
        sum += g;
    }
    return sum;
}

K(isprime64) {
    u64 count = 0, h = seed;
    for (u64 x = 2; x <= n; x++) {
        int prime = 1;
        for (u64 d = 2; d * d <= x; d++)
            if (x % d == 0) { prime = 0; break; }
        if (prime) { count++; h = fold(h, x); }
    }
    return count ^ (h << 20);
}

K(isprime32) {
    u32 count = 0, h = (u32)seed;
    n = clampn(n, 0xfffffff0u);
    for (u32 x = 2; x <= (u32)n; x++) {
        int prime = 1;
        for (u32 d = 2; d * d <= x; d++)
            if (x % d == 0) { prime = 0; break; }
        if (prime) { count++; h = (h ^ x) * 16777619u; }
    }
    return ((u64)h << 32) | count;
}

/* signed 32- and 64-bit division: cdq/idiv, cqo/idiv */
K(sdiv) {
    u64 s = seed, acc = 0;
    for (u64 i = 0; i < n; i++) {
        s = s * 6364136223846793005ull + 1442695040888963407ull;
        i64 x = (i64)s;
        i32 d32 = (i32)(s >> 33) | 3;           /* never 0, never -1 */
        i64 d64 = (i64)(s >> 20) | 5;
        i32 a32 = (i32)(s >> 7);
        i64 q = x / d64, r = x % d64;
        i32 q32 = a32 / d32, r32 = a32 % d32;
        acc += (u64)q ^ (u64)r ^ ((u64)(u32)q32 << 8) ^ (u64)(u32)r32;
    }
    return acc;
}

K(mix64) {
    u64 s = seed, acc = 0, x = seed | 1;
    for (u64 i = 0; i < n; i++) {
        s += 0x9E3779B97F4A7C15ull;                       /* splitmix64 */
        u64 z = s;
        z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull;
        z = (z ^ (z >> 27)) * 0x94D049BB133111EBull;
        z ^= z >> 31;
        x ^= x << 13; x ^= x >> 7; x ^= x << 17;          /* xorshift64 */
        acc = ((acc << 5) | (acc >> 59)) ^ z ^ x;
    }
    return acc;
}

/* ---- memory-heavy integer --------------------------------------------- */
K(sieve) {
    n = clampn(n, BUFSZ - 1);
    u64 count = 0, h = 0;
    for (int pass = 0; pass < 4; pass++) {
        for (u64 i = 0; i <= n; i++) buf[i] = 1;
        buf[0] = 0; if (n >= 1) buf[1] = 0;
        for (u64 i = 2; i * i <= n; i++)
            if (buf[i])
                for (u64 j = i * i; j <= n; j += i) buf[j] = 0;
        count = 0;
        for (u64 i = 0; i <= n; i++) if (buf[i]) { count++; h += i; }
    }
    return (h << 24) ^ count;
}

K(isort) {
    i32 *a = (i32 *)buf;
    n = clampn(n, 1u << 20);
    for (u64 i = 1; i < n; i++) {
        i32 v = a[i];
        u64 j = i;
        while (j > 0 && a[j - 1] > v) { a[j] = a[j - 1]; j--; }
        a[j] = v;
    }
    u64 h = 0;
    for (u64 i = 0; i < n; i++) h = fold(h, (u32)a[i]);
    return h;
}

static void qs(i32 *a, i64 lo, i64 hi) {
    while (lo < hi) {
        i32 p = a[(lo + hi) >> 1];
        i64 i = lo, j = hi;
        while (i <= j) {
            while (a[i] < p) i++;
            while (a[j] > p) j--;
            if (i <= j) { i32 t = a[i]; a[i] = a[j]; a[j] = t; i++; j--; }
        }
        if (j - lo < hi - i) { qs(a, lo, j); lo = i; }
        else { qs(a, i, hi); hi = j; }
    }
}
K(qsort) {
    i32 *a = (i32 *)buf;
    n = clampn(n, 1u << 20);
    if (n > 1) qs(a, 0, (i64)n - 1);
    u64 h = 0; int sorted = 1;
    for (u64 i = 0; i < n; i++) {
        h = fold(h, (u32)a[i]);
        if (i && a[i - 1] > a[i]) sorted = 0;
    }
    return h ^ (u64)sorted;
}

K(bsearch) {
    u32 *a = (u32 *)buf;
    u64 m = 1u << 16, sum = 0, s = seed;
    for (u64 i = 0; i < m; i++) a[i] = (u32)(i * 7 + (seed & 7));
    for (u64 q = 0; q < n; q++) {
        s = s * 6364136223846793005ull + 1442695040888963407ull;
        u32 key = (u32)(s >> 40) % (u32)(m * 7 + 8);
        u64 lo = 0, hi = m;
        while (lo < hi) {
            u64 mid = (lo + hi) >> 1;
            if (a[mid] < key) lo = mid + 1; else hi = mid;
        }
        sum += lo;
    }
    return sum;
}

K(matmul_i32) {
    n = clampn(n, 512);
    u32 *A = (u32 *)buf, *B = A + n * n, *C = B + n * n;
    for (u64 i = 0; i < n; i++)
        for (u64 j = 0; j < n; j++) {
            u32 acc = 0;
            for (u64 k = 0; k < n; k++) acc += A[i * n + k] * B[k * n + j];
            C[i * n + j] = acc;
        }
    u64 h = 0;
    for (u64 i = 0; i < n * n; i++) h = fold(h, C[i]);
    return h;
}

K(crc32) {
    u32 *tbl = (u32 *)buf;
    const u8 *data = buf + 4096;
    for (u32 i = 0; i < 256; i++) {
        u32 c = i;
        for (int k = 0; k < 8; k++) c = (c & 1) ? (c >> 1) ^ 0xEDB88320u : c >> 1;
        tbl[i] = c;
    }
    u32 crc = (u32)seed ^ 0xFFFFFFFFu;
    for (u64 i = 0; i < n; i++)
        crc = tbl[(crc ^ data[i & 0xFFFFF]) & 0xFF] ^ (crc >> 8);
    return crc ^ 0xFFFFFFFFu;
}

K(fnv1a) {
    u64 h = 0xcbf29ce484222325ull ^ seed;
    for (u64 i = 0; i < n; i++) { h ^= buf[i & 0x3FFFFF]; h *= 0x100000001b3ull; }
    return h;
}

/* hand-written memcpy / memcmp / strlen */
static void my_memcpy(u8 *d, const u8 *s, u64 n) {
    while (n >= 8) { *(u64 *)d = *(const u64 *)s; d += 8; s += 8; n -= 8; }
    while (n--) *d++ = *s++;
}
static i32 my_memcmp(const u8 *a, const u8 *b, u64 n) {
    for (u64 i = 0; i < n; i++)
        if (a[i] != b[i]) return a[i] < b[i] ? -1 : 1;
    return 0;
}
static u64 my_strlen(const u8 *s) { u64 l = 0; while (s[l]) l++; return l; }
K(memops) {
    n = clampn(n, 1u << 20);
    u8 *src = buf, *dst = buf + (2u << 20);
    u64 acc = 0;
    for (int rep = 0; rep < 16; rep++) {
        my_memcpy(dst, src, n);
        acc += (u64)(i64)my_memcmp(src, dst, n);
        if (n) { dst[n - 1] ^= 0x55; acc += (u64)(i64)my_memcmp(src, dst, n); dst[n - 1] = 0; }
        acc += my_strlen(dst);
        src[(rep * 977) & 0xFFF] ^= 0x1;
    }
    return acc;
}

static const u32 SHA_K[64] = {
 0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
 0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
 0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
 0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
 0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
 0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
 0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
 0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2};
#define ROR32(x, r) (((x) >> (r)) | ((x) << (32 - (r))))
K(sha256) {
    u32 h[8] = {0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19};
    u32 w[64];
    for (u64 blk = 0; blk < n; blk++) {
        const u8 *p = buf + ((blk * 64) & 0xFFFFF);
        for (int i = 0; i < 16; i++)
            w[i] = ((u32)p[4*i] << 24) | ((u32)p[4*i+1] << 16) | ((u32)p[4*i+2] << 8) | p[4*i+3];
        for (int i = 16; i < 64; i++) {
            u32 s0 = ROR32(w[i-15], 7) ^ ROR32(w[i-15], 18) ^ (w[i-15] >> 3);
            u32 s1 = ROR32(w[i-2], 17) ^ ROR32(w[i-2], 19) ^ (w[i-2] >> 10);
            w[i] = w[i-16] + s0 + w[i-7] + s1;
        }
        u32 a=h[0],b=h[1],c=h[2],d=h[3],e=h[4],f=h[5],g=h[6],hh=h[7];
        for (int i = 0; i < 64; i++) {
            u32 S1 = ROR32(e, 6) ^ ROR32(e, 11) ^ ROR32(e, 25);
            u32 ch = (e & f) ^ (~e & g);
            u32 t1 = hh + S1 + ch + SHA_K[i] + w[i];
            u32 S0 = ROR32(a, 2) ^ ROR32(a, 13) ^ ROR32(a, 22);
            u32 mj = (a & b) ^ (a & c) ^ (b & c);
            u32 t2 = S0 + mj;
            hh = g; g = f; f = e; e = d + t1; d = c; c = b; b = a; a = t1 + t2;
        }
        h[0]+=a; h[1]+=b; h[2]+=c; h[3]+=d; h[4]+=e; h[5]+=f; h[6]+=g; h[7]+=hh;
    }
    u32 *out = (u32 *)(buf + BUFSZ - 32);
    u64 r = seed;
    for (int i = 0; i < 8; i++) { out[i] = h[i]; r = fold(r, h[i]); }
    return r;
}

K(rc4) {
    u8 *S = buf, *data = buf + 256;   /* stream window: 2 MiB, wraps */
    u8 key[16];
    for (int i = 0; i < 16; i++) key[i] = (u8)(seed >> ((i & 7) * 8)) + (u8)i;
    for (int i = 0; i < 256; i++) S[i] = (u8)i;
    u8 j = 0;
    for (int i = 0; i < 256; i++) {
        j = (u8)(j + S[i] + key[i & 15]);
        u8 t = S[i]; S[i] = S[j]; S[j] = t;
    }
    u8 a = 0, b = 0;
    u64 acc = 0;
    for (u64 k = 0; k < n; k++) {
        a = (u8)(a + 1);
        b = (u8)(b + S[a]);
        u8 t = S[a]; S[a] = S[b]; S[b] = t;
        u8 ks = S[(u8)(S[a] + S[b])];
        data[k & 0x1FFFFF] ^= ks;
        acc += data[k & 0x1FFFFF];
    }
    return acc ^ ((u64)a << 56) ^ ((u64)b << 48);
}

static const char B64[64] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
K(base64) {
    n = clampn(n, 1u << 20);
    u8 *out = buf + (2u << 20);
    u64 acc = 0;
    for (int rep = 0; rep < 16; rep++) {
        const u8 *in = buf + (rep & 3);
        u8 *o = out;
        u64 i = 0;
        for (; i + 3 <= n; i += 3) {
            u32 v = ((u32)in[i] << 16) | ((u32)in[i+1] << 8) | in[i+2];
            *o++ = (u8)B64[(v >> 18) & 63]; *o++ = (u8)B64[(v >> 12) & 63];
            *o++ = (u8)B64[(v >> 6) & 63];  *o++ = (u8)B64[v & 63];
        }
        if (n - i == 1) {
            u32 v = (u32)in[i] << 16;
            *o++ = (u8)B64[(v >> 18) & 63]; *o++ = (u8)B64[(v >> 12) & 63]; *o++ = '='; *o++ = '=';
        } else if (n - i == 2) {
            u32 v = ((u32)in[i] << 16) | ((u32)in[i+1] << 8);
            *o++ = (u8)B64[(v >> 18) & 63]; *o++ = (u8)B64[(v >> 12) & 63];
            *o++ = (u8)B64[(v >> 6) & 63]; *o++ = '=';
        }
        for (u8 *q = out; q < o; q++) acc = acc * 31 + *q;
    }
    return acc;
}

/* LCS dynamic programme over two 4-letter byte strings, 16-bit rows */
K(lcs) {
    n = clampn(n, 8000);
    const u8 *A = buf, *B = buf + 8192;
    u16 *prev = (u16 *)(buf + (2u << 20)), *cur = prev + 8192;
    for (u64 j = 0; j <= n; j++) prev[j] = 0;
    for (u64 i = 1; i <= n; i++) {
        cur[0] = 0;
        u8 ca = A[i - 1] & 3;
        for (u64 j = 1; j <= n; j++) {
            if (ca == (B[j - 1] & 3)) cur[j] = (u16)(prev[j - 1] + 1);
            else cur[j] = cur[j - 1] > prev[j] ? cur[j - 1] : prev[j];
        }
        u16 *t = prev; prev = cur; cur = t;
    }
    return prev[n];
}

/* pointer chasing over a linked list laid out in buf (indices, not pointers) */
typedef struct { u32 next, val; } node;
K(listchase) {
    node *nd = (node *)buf;
    const u32 m = 1u << 18, mask = m - 1;
    u32 c = (u32)(seed | 1);
    for (u32 i = 0; i < m; i++) { nd[i].next = (5 * i + c) & mask; nd[i].val = i ^ (u32)seed; }
    u32 p = (u32)(seed >> 8) & mask;
    u64 sum = 0;
    for (u64 k = 0; k < n; k++) { sum += nd[p].val; p = nd[p].next; }
    return sum ^ ((u64)p << 40);
}

static u64 queens(u32 all, u32 cols, u32 d1, u32 d2) {
    if (cols == all) return 1;
    u64 cnt = 0;
    u32 avail = all & ~(cols | d1 | d2);
    while (avail) {
        u32 bit = avail & (0u - avail);
        avail ^= bit;
        cnt += queens(all, cols | bit, ((d1 | bit) << 1) & all, (d2 | bit) >> 1);
    }
    return cnt;
}
K(nqueens) {
    n = clampn(n, 14);
    if (n == 0) return seed & 1;
    return queens((1u << n) - 1, 0, 0, 0);
}

/* ---- indirect control flow: switch-dispatched stack VM ---------------- */
enum { V_HALT, V_PUSHI, V_ADD, V_SUB, V_MUL, V_DUP, V_SWAP, V_POP, V_XOR, V_SHR,
       V_JNZ, V_LOAD, V_STORE, V_AND, V_OR, V_NEG, V_SHL, V_NOP };
K(bytecode_vm) {
    u8 *code = buf;
    u64 *mem = (u64 *)(buf + 1024), st[32];
    static const u8 prog[] = {
        V_LOAD,0, V_PUSHI,13, V_MUL, V_LOAD,1, V_ADD, V_DUP, V_PUSHI,7, V_SHR, V_XOR,
        V_PUSHI,0x5b, V_XOR, V_DUP, V_PUSHI,3, V_SHL, V_OR, V_NEG, V_STORE,0,
        V_LOAD,1, V_PUSHI,1, V_SUB, V_DUP, V_STORE,1, V_JNZ,0, V_HALT };
    for (u32 i = 0; i < sizeof prog; i++) code[i] = prog[i];
    mem[0] = seed; mem[1] = n;
    u64 sp = 0, steps = 0;
    u32 pc = 0;
    if (n == 0) return seed;
    for (;;) {
        steps++;
        switch (code[pc++]) {
        case V_PUSHI: st[sp++ & 31] = code[pc++]; break;
        case V_ADD:  { u64 b = st[--sp & 31]; st[(sp - 1) & 31] += b; break; }
        case V_SUB:  { u64 b = st[--sp & 31]; st[(sp - 1) & 31] -= b; break; }
        case V_MUL:  { u64 b = st[--sp & 31]; st[(sp - 1) & 31] *= b; break; }
        case V_DUP:  st[sp & 31] = st[(sp - 1) & 31]; sp++; break;
        case V_SWAP: { u64 t = st[(sp - 1) & 31]; st[(sp - 1) & 31] = st[(sp - 2) & 31]; st[(sp - 2) & 31] = t; break; }
        case V_POP:  sp--; break;
        case V_XOR:  { u64 b = st[--sp & 31]; st[(sp - 1) & 31] ^= b; break; }
        case V_SHR:  { u64 b = st[--sp & 31]; st[(sp - 1) & 31] >>= (b & 63); break; }
        case V_SHL:  { u64 b = st[--sp & 31]; st[(sp - 1) & 31] <<= (b & 63); break; }
        case V_AND:  { u64 b = st[--sp & 31]; st[(sp - 1) & 31] &= b; break; }
        case V_OR:   { u64 b = st[--sp & 31]; st[(sp - 1) & 31] |= b; break; }
        case V_NEG:  st[(sp - 1) & 31] = 0 - st[(sp - 1) & 31]; break;
        case V_JNZ:  { u64 v = st[--sp & 31]; u32 t = code[pc++]; if (v) pc = t; break; }
        case V_LOAD: st[sp++ & 31] = mem[code[pc++] & 63]; break;
        case V_STORE:mem[code[pc++] & 63] = st[--sp & 31]; break;
        case V_NOP:  break;
        default:     return mem[0] ^ (steps << 40);
        }
    }
}

K(hash16) {
    const u16 *p = (const u16 *)buf;
    u16 h = (u16)seed;
    for (u64 i = 0; i < n; i++) {
        u16 v = p[i & 0x1FFFFF];
        h = (u16)((h ^ v) * 0x9E37u);
        h = (u16)((h << 5) | (h >> 11));
        h = (u16)(h + (u16)i);
    }
    return h;
}

/* ---- scalar double precision ------------------------------------------ */
K(mandelbrot) {
    n = clampn(n, 2048);
    u64 sum = 0;
    double sc = 3.0 / (double)(n ? n : 1);
    for (u64 y = 0; y < n; y++) {
        double ci = -1.5 + (double)y * sc;
        for (u64 x = 0; x < n; x++) {
            double cr = -2.0 + (double)x * sc, zr = 0.0, zi = 0.0;
            u32 it = 0;
            while (it < 100 && zr * zr + zi * zi <= 4.0) {
                double t = zr * zr - zi * zi + cr;
                zi = 2.0 * zr * zi + ci;
                zr = t;
                it++;
            }
            buf[y * n + x] = (u8)it;
            sum += it;
        }
    }
    return sum;
}

K(nbody) {
    double *b = (double *)buf;   /* 5 bodies: x y z vx vy vz m */
    for (int i = 0; i < 5; i++) {
        b[i*7+0] = (double)(i * 3 + 1) + (double)(seed & 7) * 0.25;
        b[i*7+1] = (double)(i * 5 - 4);
        b[i*7+2] = (double)(i * 2 - 3) * 0.5;
        b[i*7+3] = (double)(i - 2) * 0.01; b[i*7+4] = (double)(2 - i) * 0.02; b[i*7+5] = 0.005 * (double)i;
        b[i*7+6] = 1.0 + (double)i;
    }
    const double dt = 0.01;
    for (u64 s = 0; s < n; s++) {
        for (int i = 0; i < 5; i++)
            for (int j = i + 1; j < 5; j++) {
                double dx = b[i*7] - b[j*7], dy = b[i*7+1] - b[j*7+1], dz = b[i*7+2] - b[j*7+2];
                double d2 = dx*dx + dy*dy + dz*dz + 0.01;
                double mag = dt / (d2 * __builtin_sqrt(d2));
                b[i*7+3] -= dx * b[j*7+6] * mag; b[i*7+4] -= dy * b[j*7+6] * mag; b[i*7+5] -= dz * b[j*7+6] * mag;
                b[j*7+3] += dx * b[i*7+6] * mag; b[j*7+4] += dy * b[i*7+6] * mag; b[j*7+5] += dz * b[i*7+6] * mag;
            }
        for (int i = 0; i < 5; i++) { b[i*7] += dt * b[i*7+3]; b[i*7+1] += dt * b[i*7+4]; b[i*7+2] += dt * b[i*7+5]; }
    }
    u64 h = 0;
    for (int i = 0; i < 35; i++) { dbl v; v.d = b[i]; h = fold(h, v.u); }
    return h;
}

/* x[i] at buf[0..1MiB), y[i] at buf+1MiB, int source at buf+2MiB; finite by construction */
static void init_xy(u8 *buf, u64 n, u64 seed) {
    double *x = (double *)buf, *y = (double *)(buf + (1u << 20));
    const u32 *src = (const u32 *)(buf + (2u << 20));
    for (u64 i = 0; i < n; i++) {
        x[i] = (double)(i32)src[i] * (1.0 / 1048576.0);
        y[i] = (double)(i32)(src[i] >> 3) * (1.0 / 4096.0) + (double)(seed & 15);
    }
}
K(saxpy) {
    n = clampn(n, 1u << 17);
    init_xy(buf, n, seed);
    double *x = (double *)buf, *y = (double *)(buf + (1u << 20));
    double a = 0.5 + (double)(seed & 3) * 0.125;
    for (int rep = 0; rep < 512; rep++)
        for (u64 i = 0; i < n; i++) y[i] = a * x[i] + y[i];
    u64 h = 0;
    for (u64 i = 0; i < n; i++) { dbl v; v.d = y[i]; h = fold(h, v.u); }
    return h;
}
K(dot) {
    n = clampn(n, 1u << 17);
    init_xy(buf, n, seed);
    double *x = (double *)buf, *y = (double *)(buf + (1u << 20));
    double s = 0.0;
    for (int rep = 0; rep < 128; rep++)
        for (u64 i = 0; i < n; i++) s += x[i] * y[i];
    dbl v; v.d = s;
    return v.u;
}

K(matmul_f64) {
    n = clampn(n, 400);
    double *A = (double *)buf, *B = A + n * n, *C = B + n * n;
    for (u64 i = 0; i < n * n; i++) {
        A[i] = (double)(i32)((u32)(i * 2654435761u) >> 8) * (1.0 / 65536.0);
        B[i] = (double)(i32)((u32)(i * 40503u + seed) >> 9) * (1.0 / 65536.0);
    }
    for (u64 i = 0; i < n; i++)
        for (u64 j = 0; j < n; j++) {
            double acc = 0.0;
            for (u64 k = 0; k < n; k++) acc += A[i * n + k] * B[k * n + j];
            C[i * n + j] = acc;
        }
    u64 h = 0;
    for (u64 i = 0; i < n * n; i++) { dbl v; v.d = C[i]; h = fold(h, v.u); }
    return h;
}
