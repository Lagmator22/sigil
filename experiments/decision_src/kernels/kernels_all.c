/* All decision-experiment kernels. split_kernels.py cuts this file at the
 * marker lines  `/*@@ name family @@*​/`  and writes one translation unit per
 * kernel (prelude.h + that kernel). Every kernel contains exactly one HOT
 * marker, placed on the hot innermost loop. n = number of repetitions of the
 * work (time scales ~linearly with n); each kernel returns a checksum of what it
 * computes. All FP values are kept bounded so no NaN/Inf/denormal appears. */

/*@@ saxpy_f32 axpy @@*/
K(saxpy_f32) {
    u64 N = DYN(8192); f32 *x = (f32 *)buf, *y = x + N; iniF(x, N, seed); iniF(y, N, seed + 1);
    for (u64 r = 0; r < n; r++) { f32 a = 0.25f + (f32)(r & 3) * 0.125f;
        HOT for (u64 i = 0; i < N; i++) y[i] = y[i] * 0.5f + a * x[i]; }
    return hashw(y, N * 4);
}
/*@@ daxpy_f64 axpy @@*/
K(daxpy_f64) {
    u64 N = DYN(4096); f64 *x = (f64 *)buf, *y = x + N; iniD(x, N, seed); iniD(y, N, seed + 1);
    for (u64 r = 0; r < n; r++) { f64 a = 0.25 + (f64)(r & 3) * 0.125;
        HOT for (u64 i = 0; i < N; i++) y[i] = y[i] * 0.5 + a * x[i]; }
    return hashw(y, N * 8);
}
/*@@ dot_f64 dot @@*/
K(dot_f64) {
    u64 N = DYN(4096); f64 *x = (f64 *)buf, *y = x + N; iniD(x, N, seed); iniD(y, N, seed + 1);
    f64 acc = 0;
    for (u64 r = 0; r < n; r++) { f64 s = 0;
        HOT for (u64 i = 0; i < N; i++) s += x[i] * y[i];
        acc = acc * 0.5 + s; }
    union { f64 d; u64 u; } c; c.d = acc; return c.u;
}
/*@@ dot_f32 dot @@*/
K(dot_f32) {
    u64 N = DYN(8192); f32 *x = (f32 *)buf, *y = x + N; iniF(x, N, seed); iniF(y, N, seed + 1);
    f32 acc = 0;
    for (u64 r = 0; r < n; r++) { f32 s = 0;
        HOT for (u64 i = 0; i < N; i++) s += x[i] * y[i];
        acc = acc * 0.5f + s; }
    union { f32 d; u32 u; } c; c.d = acc; return c.u;
}
/*@@ dot_i32 dot @@*/
K(dot_i32) {
    u64 N = DYN(8192); u32 *x = (u32 *)buf, *y = x + N; u32 acc = 0;
    for (u64 r = 0; r < n; r++) { u32 s = 0;
        HOT for (u64 i = 0; i < N; i++) s += x[i] * y[i];
        acc = acc * 31 + s; }
    return acc;
}
/*@@ dot_i8 dot @@*/
K(dot_i8) {
    u64 N = DYN(16384); i8 *x = (i8 *)buf, *y = x + N; u32 acc = 0;
    for (u64 r = 0; r < n; r++) { i32 s = 0;
        HOT for (u64 i = 0; i < N; i++) s += (i32)x[i] * (i32)y[i];
        acc = acc * 31 + (u32)s; }
    return acc;
}
/*@@ sum_u8 sum @@*/
K(sum_u8) {
    u64 N = DYN(32768); u8 *x = buf; u32 acc = 0;
    for (u64 r = 0; r < n; r++) { u32 s = 0;
        HOT for (u64 i = 0; i < N; i++) s += x[i];
        acc = acc * 31 + s; }
    return acc;
}
/*@@ sum_u64 sum @@*/
K(sum_u64) {
    u64 N = DYN(8192); u64 *x = (u64 *)buf; u64 acc = 0;
    for (u64 r = 0; r < n; r++) { u64 s = 0;
        HOT for (u64 i = 0; i < N; i++) s += x[i] ^ r;
        acc = acc * 31 + s; }
    return acc;
}
/*@@ max_i32 sum @@*/
K(max_i32) {
    u64 N = DYN(8192); i32 *x = (i32 *)buf; u64 acc = 0;
    for (u64 r = 0; r < n; r++) { i32 m = -2147483647 - 1;
        HOT for (u64 i = 0; i < N; i++) m = x[i] > m ? x[i] : m;
        acc = acc * 31 + (u32)m + r; x[r % N] += 7; }
    return acc;
}
/*@@ sad_u8 sum @@*/
K(sad_u8) {
    u64 N = DYN(16384); u8 *a = buf, *b = buf + N; u32 acc = 0;
    for (u64 r = 0; r < n; r++) { u32 s = 0;
        HOT for (u64 i = 0; i < N; i++) { i32 d = (i32)a[i] - (i32)b[i]; s += d < 0 ? -d : d; }
        acc = acc * 31 + s; }
    return acc;
}
/*@@ popcount_u64 bits @@*/
K(popcount_u64) {
    u64 N = DYN(4096); u64 *x = (u64 *)buf; u64 acc = 0;
    for (u64 r = 0; r < n; r++) { u64 s = 0;
        HOT for (u64 i = 0; i < N; i++) s += (u64)__builtin_popcountll(x[i] + r);
        acc = acc * 31 + s; }
    return acc;
}
/*@@ count_eq_u8 sum @@*/
K(count_eq_u8) {
    u64 N = DYN(32768); u8 *x = buf; u64 acc = 0;
    for (u64 r = 0; r < n; r++) { u32 c = 0; u8 key = (u8)(r * 7);
        HOT for (u64 i = 0; i < N; i++) c += (x[i] == key);
        acc = acc * 31 + c; }
    return acc;
}
/*@@ cond_sum_i32 cond @@*/
K(cond_sum_i32) {
    u64 N = DYN(8192); i32 *x = (i32 *)buf; u64 acc = 0;
    for (u64 r = 0; r < n; r++) { i64 s = 0; i32 t = (i32)(r * 1000003u);
        HOT for (u64 i = 0; i < N; i++) if (x[i] > t) s += x[i];
        acc = acc * 31 + (u64)s; }
    return acc;
}
/*@@ cond_store_i32 cond @@*/
K(cond_store_i32) {
    u64 N = DYN(8192); u32 *x = (u32 *)buf, *y = x + N;
    for (u64 r = 0; r < n; r++) { u32 m = (u32)r | 1;
        HOT for (u64 i = 0; i < N; i++) if (x[i] & m) y[i] = y[i] + x[i] * 3;
    }
    return hashw(y, N * 4);
}
/*@@ relu_f32 cond @@*/
K(relu_f32) {
    u64 N = DYN(8192); f32 *x = (f32 *)buf, *y = x + N; iniF(x, N, seed);
    for (u64 r = 0; r < n; r++) { f32 b = (f32)(r & 7) * 0.01f;
        HOT for (u64 i = 0; i < N; i++) y[i] = x[i] > b ? x[i] : 0.01f * x[i]; }
    return hashw(y, N * 4);
}
/*@@ sat_add_u8 cond @@*/
K(sat_add_u8) {
    u64 N = DYN(32768); u8 *a = buf, *b = buf + N, *c = buf + 2 * N;
    for (u64 r = 0; r < n; r++) { u8 k = (u8)r;
        HOT for (u64 i = 0; i < N; i++) { u32 s = (u32)a[i] + b[i] + k; c[i] = s > 255 ? 255 : (u8)s; } }
    return hashw(c, N);
}
/*@@ blend_u8 cond @@*/
K(blend_u8) {
    u64 N = DYN(32768); u8 *a = buf, *b = buf + N, *c = buf + 2 * N;
    for (u64 r = 0; r < n; r++) { u32 al = (r * 37) & 255;
        HOT for (u64 i = 0; i < N; i++) c[i] = (u8)((a[i] * al + b[i] * (255 - al)) >> 8); }
    return hashw(c, N);
}
/*@@ clamp_i32 cond @@*/
K(clamp_i32) {
    u64 N = DYN(8192); i32 *x = (i32 *)buf, *y = x + N;
    for (u64 r = 0; r < n; r++) { i32 lo = -(i32)(r * 1000003u >> 8), hi = (i32)(r * 2000003u >> 8);
        HOT for (u64 i = 0; i < N; i++) { i32 v = x[i]; v = v < lo ? lo : v; y[i] = v > hi ? hi : v; } }
    return hashw(y, N * 4);
}
/*@@ div_u32 arith @@*/
K(div_u32) {
    u64 N = DYN(4096); u32 *x = (u32 *)buf, *d = x + N, *y = d + N;
    for (u64 r = 0; r < n; r++) { u32 k = (u32)r;
        HOT for (u64 i = 0; i < N; i++) y[i] = (x[i] + k) / (d[i] | 1); }
    return hashw(y, N * 4);
}
/*@@ mulhi_u64 arith @@*/
K(mulhi_u64) {
    u64 N = DYN(4096); u64 *x = (u64 *)buf; u64 acc = 0;
    for (u64 r = 0; r < n; r++) { u64 s = 0;
        HOT for (u64 i = 0; i < N; i++) s += (u64)(((unsigned __int128)x[i] * (x[i] + r)) >> 64);
        acc = acc * 31 + s; }
    return acc;
}
/*@@ horner_f32 poly @@*/
K(horner_f32) {
    u64 N = DYN(4096); f32 *x = (f32 *)buf, *y = x + N; iniF(x, N, seed);
    for (u64 r = 0; r < n; r++) { f32 c0 = 0.5f + (f32)(r & 3) * 0.01f;
        HOT for (u64 i = 0; i < N; i++) { f32 t = x[i];
            y[i] = ((((((c0 * t + 0.25f) * t + 0.125f) * t - 0.0625f) * t + 0.03125f) * t - 0.015625f) * t + 0.0078125f) * t; } }
    return hashw(y, N * 4);
}
/*@@ cvt_u8_f32 convert @@*/
K(cvt_u8_f32) {
    u64 N = DYN(16384); u8 *a = buf; f32 *y = (f32 *)(buf + N);
    for (u64 r = 0; r < n; r++) { f32 k = (1.0f / 255.0f) * (1.0f + (f32)(r & 3));
        HOT for (u64 i = 0; i < N; i++) y[i] = (f32)a[i] * k; }
    return hashw(y, N * 4);
}
/*@@ cvt_f32_i16 convert @@*/
K(cvt_f32_i16) {
    u64 N = DYN(8192); f32 *x = (f32 *)buf; i16 *y = (i16 *)(buf + 4 * N); iniF(x, N, seed);
    for (u64 r = 0; r < n; r++) { f32 k = 1000.0f + (f32)(r & 7);
        HOT for (u64 i = 0; i < N; i++) y[i] = (i16)(x[i] * k); }
    return hashw(y, N * 2);
}
/*@@ rgb2gray_u8 interleave @@*/
K(rgb2gray_u8) {
    u64 N = DYN(8192); u8 *p = buf, *g = buf + 3 * N;
    for (u64 r = 0; r < n; r++) { u32 b = r & 7;
        HOT for (u64 i = 0; i < N; i++) g[i] = (u8)((77 * p[3 * i] + 150 * p[3 * i + 1] + 29 * p[3 * i + 2] + b) >> 8); }
    return hashw(g, N);
}
/*@@ cplx_mul_f32 interleave @@*/
K(cplx_mul_f32) {
    u64 N = DYN(4096); f32 *z = (f32 *)buf, *w = z + 2 * N, *o = w + 2 * N; iniF(z, 2 * N, seed); iniF(w, 2 * N, seed + 1);
    for (u64 r = 0; r < n; r++) { f32 s = 1.0f + (f32)(r & 3) * 0.25f;
        HOT for (u64 i = 0; i < N; i++) { f32 a = z[2 * i], b = z[2 * i + 1], c = w[2 * i], d = w[2 * i + 1];
            o[2 * i] = (a * c - b * d) * s; o[2 * i + 1] = (a * d + b * c) * s; } }
    return hashw(o, 8 * N);
}
/*@@ deinterleave_u16 interleave @@*/
K(deinterleave_u16) {
    u64 N = DYN(8192); u16 *p = (u16 *)buf, *a = p + 2 * N, *b = a + N;
    for (u64 r = 0; r < n; r++) { u16 k = (u16)r;
        HOT for (u64 i = 0; i < N; i++) { a[i] = (u16)(p[2 * i] + k); b[i] = (u16)(p[2 * i + 1] ^ k); } }
    return hashw(a, N * 4);
}
/*@@ transpose_u32 stride @@*/
K(transpose_u32) {
    u64 M = DYN(64); u32 *a = (u32 *)buf, *b = a + M * M;
    for (u64 r = 0; r < n; r++) { u32 k = (u32)r;
        for (u64 i = 0; i < M; i++)
            HOT for (u64 j = 0; j < M; j++) b[j * M + i] = a[i * M + j] + k; }
    return hashw(b, M * M * 4);
}
/*@@ strided_sum_u32 stride @@*/
K(strided_sum_u32) {
    u64 N = DYN(4096); u32 *x = (u32 *)buf; u32 acc = 0;
    for (u64 r = 0; r < n; r++) { u32 s = 0;
        HOT for (u64 i = 0; i < N; i++) s += x[4 * i] ^ (u32)r;
        acc = acc * 31 + s; }
    return acc;
}
/*@@ copy_add_u32 axpy @@*/
K(copy_add_u32) {
    u64 N = DYN(16384); u32 *x = (u32 *)buf, *y = x + N;
    for (u64 r = 0; r < n; r++) { u32 k = (u32)r;
        HOT for (u64 i = 0; i < N; i++) y[i] = x[i] + k; }
    return hashw(y, N * 4);
}
/*@@ prefix_u32 carried @@*/
K(prefix_u32) {
    u64 N = DYN(8192); u32 *p = (u32 *)buf;
    for (u64 r = 0; r < n; r++) { HOT for (u64 i = 1; i < N; i++) p[i] += p[i - 1]; p[0] += (u32)r; }
    return hashw(p, N * 4);
}
/*@@ recurrence_f64 carried @@*/
K(recurrence_f64) {
    u64 N = DYN(4096); f64 *x = (f64 *)buf, *y = x + N; iniD(x, N, seed); y[0] = 0;
    for (u64 r = 0; r < n; r++) { f64 a = 0.5 + (f64)(r & 3) * 0.1;
        HOT for (u64 i = 1; i < N; i++) y[i] = y[i - 1] * a + x[i]; y[0] = y[N - 1] * 0.25; }
    return hashw(y, N * 8);
}
/*@@ runmax_i32 carried @@*/
K(runmax_i32) {
    u64 N = DYN(8192); i32 *x = (i32 *)buf, *y = x + N;
    for (u64 r = 0; r < n; r++) { i32 m = (i32)(r * 777);
        HOT for (u64 i = 0; i < N; i++) { m = x[i] > m ? x[i] : m; y[i] = m; } }
    return hashw(y, N * 4);
}
/*@@ transitions_u8 sum @@*/
K(transitions_u8) {
    u64 N = DYN(32768); u8 *x = buf; u64 acc = 0;
    for (u64 r = 0; r < n; r++) { u32 c = 0;
        HOT for (u64 i = 0; i + 1 < N; i++) c += (x[i] != x[i + 1]);
        acc = acc * 31 + c; x[r % N] ^= 0x55; }
    return acc;
}
/*@@ histogram_u8 scatter @@*/
K(histogram_u8) {
    u64 N = DYN(16384); u8 *x = buf; u32 *h = (u32 *)(buf + N);
    for (u64 i = 0; i < 256; i++) h[i] = 0;
    for (u64 r = 0; r < n; r++) { HOT for (u64 i = 0; i < N; i++) h[(u8)(x[i] + r)]++; }
    return hashw(h, 1024);
}
/*@@ scatter_u32 scatter @@*/
K(scatter_u32) {
    u64 N = DYN(8192); u32 *idx = (u32 *)buf, *v = idx + N, *o = v + N;
    for (u64 r = 0; r < n; r++) { u32 k = (u32)r;
        HOT for (u64 i = 0; i < N; i++) o[idx[i] & 8191] = v[i] + k; }
    return hashw(o, 8192 * 4);
}
/*@@ gather_f32 scatter @@*/
K(gather_f32) {
    u64 N = DYN(8192); u32 *idx = (u32 *)buf; f32 *x = (f32 *)(buf + 4 * N), *y = x + N; iniF(x, N, seed);
    for (u64 r = 0; r < n; r++) { f32 s = 0.5f + (f32)(r & 3) * 0.125f;
        HOT for (u64 i = 0; i < N; i++) y[i] = x[idx[i] & 8191] * s; }
    return hashw(y, N * 4);
}
/*@@ lookup_u8 scatter @@*/
K(lookup_u8) {
    u64 N = DYN(32768); u8 *a = buf, *t = buf + N, *c = buf + N + 256;
    for (u64 r = 0; r < n; r++) { u8 k = (u8)r;
        HOT for (u64 i = 0; i < N; i++) c[i] = t[(u8)(a[i] + k)]; }
    return hashw(c, N);
}
/*@@ strlen_scan search @@*/
K(strlen_scan) {
    u64 N = DYN(32768); u8 *p = buf; u64 acc = 0;
    for (u64 i = 0; i < N; i++) if ((p[i] & 0x3f) == 0) p[i] = 1; /* sparse zeros every ~... */
    for (u64 i = 0; i < N; i += 997) p[i] = 0;
    for (u64 r = 0; r < n; r++) { u64 s = 0;
        for (u64 st = 0; st < N; st += 61) { u64 i = st; HOT for (; i < N && p[i] != 0; i++); s += i - st; }
        acc = acc * 31 + s; }
    return acc;
}
/*@@ memchr_u32 search @@*/
K(memchr_u32) {
    u64 N = DYN(8192); u32 *x = (u32 *)buf; u64 acc = 0;
    for (u64 i = 0; i < N; i++) x[i] &= 0xffff;
    for (u64 r = 0; r < n; r++) { u64 i = 0; u32 key = 0x10000 + (u32)(r & 1);
        HOT for (; i < N; i++) if (x[i] == key) break;
        acc = acc * 31 + i; }
    return acc;
}
/*@@ bsearch_u32 search @@*/
K(bsearch_u32) {
    u64 N = DYN(4096); u32 *a = (u32 *)buf; u64 acc = 0;
    for (u64 i = 0; i < N; i++) a[i] = (u32)(i * 5 + 3);
    for (u64 r = 0; r < n; r++) { u32 q = (u32)(mixr(r + seed) % (N * 5)); u64 lo = 0, hi = N;
        HOT while (lo < hi) { u64 mid = (lo + hi) / 2; if (a[mid] < q) lo = mid + 1; else hi = mid; }
        acc = acc * 31 + lo; }
    return acc;
}
/*@@ crc_bitwise bits @@*/
K(crc_bitwise) {
    u64 N = DYN(2048); u8 *p = buf; u32 acc = 0;
    for (u64 r = 0; r < n; r++) { u32 c = (u32)r;
        for (u64 i = 0; i < N; i++) { c ^= p[i];
            HOT for (int k = 0; k < 8; k++) c = (c >> 1) ^ (0xEDB88320u & (0u - (c & 1))); }
        acc = acc * 31 + c; }
    return acc;
}
/*@@ xorshift_chain carried @@*/
K(xorshift_chain) {
    u64 N = DYN(4096); u64 *x = (u64 *)buf; u64 h = seed;
    for (u64 r = 0; r < n; r++) {
        HOT for (u64 i = 0; i < N; i++) { h ^= x[i]; h ^= h << 13; h ^= h >> 7; h ^= h << 17; } }
    return h;
}
/*@@ fnv_bytes carried @@*/
K(fnv_bytes) {
    u64 N = DYN(16384); u8 *p = buf; u64 h = 0xcbf29ce484222325ull;
    for (u64 r = 0; r < n; r++) { HOT for (u64 i = 0; i < N; i++) { h ^= p[i]; h *= 0x100000001b3ull; } h += r; }
    return h;
}
/*@@ bitrev_u32 bits @@*/
K(bitrev_u32) {
    u64 N = DYN(1024); u32 *x = (u32 *)buf, *y = x + N;
    for (u64 r = 0; r < n; r++) { u32 k = (u32)r;
        for (u64 i = 0; i < N; i++) { u32 v = x[i] + k, o = 0;
            HOT for (int b = 0; b < 32; b++) o |= ((v >> b) & 1u) << (31 - b);
            y[i] = o; } }
    return hashw(y, N * 4);
}
/*@@ matmul_f32_ikj matmul @@*/
K(matmul_f32_ikj) {
    u64 M = DYN(32); f32 *A = (f32 *)buf, *B = A + M * M, *C = B + M * M; iniF(A, M * M, seed); iniF(B, M * M, seed + 1);
    for (u64 i = 0; i < M * M; i++) C[i] = 0;
    for (u64 r = 0; r < n; r++)
        for (u64 i = 0; i < M; i++) for (u64 k = 0; k < M; k++) { f32 a = A[i * M + k];
            HOT for (u64 j = 0; j < M; j++) C[i * M + j] += a * B[k * M + j]; }
    return hashw(C, M * M * 4);
}
/*@@ matmul_f64_ikj matmul @@*/
K(matmul_f64_ikj) {
    u64 M = DYN(48); f64 *A = (f64 *)buf, *B = A + M * M, *C = B + M * M; iniD(A, M * M, seed); iniD(B, M * M, seed + 1);
    for (u64 i = 0; i < M * M; i++) C[i] = 0;
    for (u64 r = 0; r < n; r++)
        for (u64 i = 0; i < M; i++) for (u64 k = 0; k < M; k++) { f64 a = A[i * M + k];
            HOT for (u64 j = 0; j < M; j++) C[i * M + j] += a * B[k * M + j]; }
    return hashw(C, M * M * 8);
}
/*@@ matmul_f64_ijk matmul @@*/
K(matmul_f64_ijk) {
    u64 M = DYN(32); f64 *A = (f64 *)buf, *B = A + M * M, *C = B + M * M; iniD(A, M * M, seed); iniD(B, M * M, seed + 1);
    for (u64 i = 0; i < M * M; i++) C[i] = 0;
    for (u64 r = 0; r < n; r++)
        for (u64 i = 0; i < M; i++) for (u64 j = 0; j < M; j++) { f64 s = 0;
            HOT for (u64 k = 0; k < M; k++) s += A[i * M + k] * B[k * M + j];
            C[i * M + j] += s; }
    return hashw(C, M * M * 8);
}
/*@@ matmul_i32_ikj matmul @@*/
K(matmul_i32_ikj) {
    u64 M = DYN(40); u32 *A = (u32 *)buf, *B = A + M * M, *C = B + M * M;
    for (u64 i = 0; i < M * M; i++) C[i] = 0;
    for (u64 r = 0; r < n; r++)
        for (u64 i = 0; i < M; i++) for (u64 k = 0; k < M; k++) { u32 a = A[i * M + k];
            HOT for (u64 j = 0; j < M; j++) C[i * M + j] += a * B[k * M + j]; }
    return hashw(C, M * M * 4);
}
/*@@ small_matmul4_i32 matmul @@*/
K(small_matmul4_i32) {
    u64 NB = DYN(512); u32 *A = (u32 *)buf, *B = A + 16 * NB, *C = B + 16 * NB;
    for (u64 i = 0; i < 16 * NB; i++) C[i] = 0;
    for (u64 r = 0; r < n; r++)
        for (u64 b = 0; b < NB; b++) { u32 *a = A + 16 * b, *bb = B + 16 * b, *c = C + 16 * b;
            for (int i = 0; i < 4; i++) for (int k = 0; k < 4; k++) { u32 av = a[4 * i + k];
                HOT for (int j = 0; j < 4; j++) c[4 * i + j] += av * bb[4 * k + j]; } }
    return hashw(C, 64 * NB);
}
/*@@ matvec_f64 matvec @@*/
K(matvec_f64) {
    u64 M = DYN(128); f64 *A = (f64 *)buf, *x = A + M * M, *y = x + M; iniD(A, M * M, seed); iniD(x, M, seed + 1);
    for (u64 r = 0; r < n; r++) for (u64 i = 0; i < M; i++) { f64 s = 0;
        HOT for (u64 j = 0; j < M; j++) s += A[i * M + j] * x[j];
        y[i] = s * 0.25 + (f64)(r & 1); }
    return hashw(y, M * 8);
}
/*@@ matvec_t_f64 matvec @@*/
K(matvec_t_f64) {
    u64 M = DYN(128); f64 *A = (f64 *)buf, *x = A + M * M, *y = x + M; iniD(A, M * M, seed); iniD(x, M, seed + 1);
    for (u64 j = 0; j < M; j++) y[j] = 0;
    for (u64 r = 0; r < n; r++) for (u64 i = 0; i < M; i++) { f64 xi = x[i];
        HOT for (u64 j = 0; j < M; j++) y[j] = y[j] * 0.999 + A[i * M + j] * xi; }
    return hashw(y, M * 8);
}
/*@@ gemver_f64 matvec @@*/
K(gemver_f64) {
    u64 M = DYN(128); f64 *A = (f64 *)buf, *u1 = A + M * M, *v1 = u1 + M, *u2 = v1 + M, *v2 = u2 + M;
    iniD(A, M * M, seed); iniD(u1, M, 1); iniD(v1, M, 2); iniD(u2, M, 3); iniD(v2, M, 4);
    for (u64 r = 0; r < n; r++) for (u64 i = 0; i < M; i++) {
        HOT for (u64 j = 0; j < M; j++) A[i * M + j] = A[i * M + j] * 0.99 + u1[i] * v1[j] + u2[i] * v2[j]; }
    return hashw(A, M * M * 8);
}
/*@@ lu_f64 factor @@*/
K(lu_f64) {
    u64 M = DYN(40); f64 *A = (f64 *)buf, *P = A + M * M; iniD(P, M * M, seed);
    for (u64 i = 0; i < M; i++) P[i * M + i] += (f64)M;
    for (u64 r = 0; r < n; r++) {
        for (u64 i = 0; i < M * M; i++) A[i] = P[i];
        for (u64 k = 0; k < M; k++) for (u64 i = k + 1; i < M; i++) { f64 l = A[i * M + k] / A[k * M + k]; A[i * M + k] = l;
            HOT for (u64 j = k + 1; j < M; j++) A[i * M + j] -= l * A[k * M + j]; } }
    return hashw(A, M * M * 8);
}
/*@@ trisolv_f64 factor @@*/
K(trisolv_f64) {
    u64 M = DYN(96); f64 *L = (f64 *)buf, *b = L + M * M, *x = b + M; iniD(L, M * M, seed); iniD(b, M, 7);
    for (u64 i = 0; i < M; i++) L[i * M + i] = 2.0 + (f64)(i & 3);
    for (u64 r = 0; r < n; r++) for (u64 i = 0; i < M; i++) { f64 s = b[i];
        HOT for (u64 j = 0; j < i; j++) s -= L[i * M + j] * x[j];
        x[i] = s / L[i * M + i]; }
    return hashw(x, M * 8);
}
/*@@ floyd_i32 factor @@*/
K(floyd_i32) {
    u64 M = DYN(64); u32 *p = (u32 *)buf;
    for (u64 i = 0; i < M * M; i++) p[i] = (u32)(mixr(i + seed) & 0xffff) + 1;
    for (u64 r = 0; r < n; r++) {
        if ((r & 15) == 0) for (u64 i = 0; i < M * M; i++) p[i] = (u32)(mixr(i + r + seed) & 0xffff) + 1;
        for (u64 k = 0; k < M; k++) for (u64 i = 0; i < M; i++) { u32 pik = p[i * M + k];
            HOT for (u64 j = 0; j < M; j++) { u32 t = pik + p[k * M + j]; p[i * M + j] = t < p[i * M + j] ? t : p[i * M + j]; } } }
    return hashw(p, M * M * 4);
}
/*@@ jacobi1d_f32 stencil @@*/
K(jacobi1d_f32) {
    u64 N = DYN(8192); f32 *a = (f32 *)buf, *b = a + N; iniF(a, N, seed); b[0] = a[0]; b[N - 1] = a[N - 1];
    for (u64 r = 0; r < n; r++) {
        HOT for (u64 i = 1; i + 1 < N; i++) b[i] = 0.33333f * (a[i - 1] + a[i] + a[i + 1]);
        f32 *t = a; a = b; b = t; a[0] = b[0]; a[N - 1] = b[N - 1]; }
    return hashw(a, N * 4);
}
/*@@ stencil5_f64 stencil @@*/
K(stencil5_f64) {
    u64 N = DYN(4096); f64 *a = (f64 *)buf, *b = a + N; iniD(a, N, seed); for (u64 i = 0; i < N; i++) b[i] = a[i];
    for (u64 r = 0; r < n; r++) {
        HOT for (u64 i = 2; i + 2 < N; i++) b[i] = 0.1 * a[i - 2] + 0.2 * a[i - 1] + 0.4 * a[i] + 0.2 * a[i + 1] + 0.1 * a[i + 2];
        f64 *t = a; a = b; b = t; }
    return hashw(a, N * 8);
}
/*@@ jacobi2d_f32 stencil @@*/
K(jacobi2d_f32) {
    u64 M = DYN(96); f32 *a = (f32 *)buf, *b = a + M * M; iniF(a, M * M, seed); for (u64 i = 0; i < M * M; i++) b[i] = a[i];
    for (u64 r = 0; r < n; r++) {
        for (u64 i = 1; i + 1 < M; i++)
            HOT for (u64 j = 1; j + 1 < M; j++)
                b[i * M + j] = 0.2f * (a[i * M + j] + a[i * M + j - 1] + a[i * M + j + 1] + a[(i + 1) * M + j] + a[(i - 1) * M + j]);
        f32 *t = a; a = b; b = t; }
    return hashw(a, M * M * 4);
}
/*@@ seidel2d_f64 stencil @@*/
K(seidel2d_f64) {
    u64 M = DYN(64); f64 *a = (f64 *)buf; iniD(a, M * M, seed);
    for (u64 r = 0; r < n; r++)
        for (u64 i = 1; i + 1 < M; i++)
            HOT for (u64 j = 1; j + 1 < M; j++)
                a[i * M + j] = (a[(i - 1) * M + j - 1] + a[(i - 1) * M + j] + a[(i - 1) * M + j + 1] + a[i * M + j - 1] + a[i * M + j]
                              + a[i * M + j + 1] + a[(i + 1) * M + j - 1] + a[(i + 1) * M + j] + a[(i + 1) * M + j + 1]) * (1.0 / 9.0);
    return hashw(a, M * M * 8);
}
/*@@ sobel_u8 stencil @@*/
K(sobel_u8) {
    u64 M = DYN(96); u8 *a = buf; u8 *o = buf + M * M;
    for (u64 r = 0; r < n; r++) { u32 t = (u32)r & 3;
        for (u64 i = 1; i + 1 < M; i++)
            HOT for (u64 j = 1; j + 1 < M; j++) {
                i32 gx = -(i32)a[(i - 1) * M + j - 1] + a[(i - 1) * M + j + 1] - 2 * (i32)a[i * M + j - 1] + 2 * (i32)a[i * M + j + 1] - a[(i + 1) * M + j - 1] + a[(i + 1) * M + j + 1];
                i32 gy = -(i32)a[(i - 1) * M + j - 1] - 2 * (i32)a[(i - 1) * M + j] - a[(i - 1) * M + j + 1] + a[(i + 1) * M + j - 1] + 2 * (i32)a[(i + 1) * M + j] + a[(i + 1) * M + j + 1];
                i32 m = (gx < 0 ? -gx : gx) + (gy < 0 ? -gy : gy); o[i * M + j] = (u8)((m > 255 ? 255 : m) + t); } }
    return hashw(o, M * M);
}
/*@@ fir_i32_16 fir @@*/
K(fir_i32_16) {
    u64 N = DYN(4096); i32 *x = (i32 *)buf, *y = x + N + 16; i32 c[16];
    for (int k = 0; k < 16; k++) c[k] = k * 3 - 20;
    for (u64 r = 0; r < n; r++)
        for (u64 i = 0; i < N; i++) { i32 s = 0;
            HOT for (int k = 0; k < 16; k++) s += c[k] * x[i + k];
            y[i] = s + (i32)r; }
    return hashw(y, N * 4);
}
/*@@ fir_f32_axpy fir @@*/
K(fir_f32_axpy) {
    u64 N = DYN(4096); f32 *x = (f32 *)buf, *y = x + N + 16; f32 c[8]; iniF(x, N + 8, seed);
    for (int k = 0; k < 8; k++) c[k] = 0.125f * (f32)(k + 1) * (k & 1 ? -1.0f : 1.0f);
    for (u64 r = 0; r < n; r++) {
        for (u64 i = 0; i < N; i++) y[i] = 0;
        for (int k = 0; k < 8; k++) { f32 ck = c[k];
            HOT for (u64 i = 0; i < N; i++) y[i] += ck * x[i + k]; } }
    return hashw(y, N * 4);
}
/*@@ small_var_trip sum @@*/
K(small_var_trip) {
    u64 R = DYN(2048); u32 *x = (u32 *)buf; u8 *len = buf + 8 * R * 4; u32 acc = 0;
    for (u64 i = 0; i < R; i++) len[i] = (u8)(1 + (mixr(i + seed) % 7));
    for (u64 r = 0; r < n; r++) { u32 s = 0;
        for (u64 i = 0; i < R; i++) { u32 l = len[i];
            HOT for (u32 j = 0; j < l; j++) s += x[8 * i + j] ^ (u32)r; }
        acc = acc * 31 + s; }
    return acc;
}
/*@@ rowsum6_i32 sum @@*/
K(rowsum6_i32) {
    u64 R = DYN(2048); u32 *x = (u32 *)buf, *o = x + 6 * R;
    for (u64 r = 0; r < n; r++)
        for (u64 i = 0; i < R; i++) { u32 s = (u32)r;
            HOT for (int j = 0; j < 6; j++) s += x[6 * i + j] * (u32)(j + 1);
            o[i] = s; }
    return hashw(o, R * 4);
}
/*@@ ewise_chain_f64 axpy @@*/
K(ewise_chain_f64) {
    u64 N = DYN(4096); f64 *x = (f64 *)buf, *y = x + N, *z = y + N; iniD(x, N, seed); iniD(y, N, seed + 1);
    for (u64 r = 0; r < n; r++) { f64 a = 0.5 + (f64)(r & 3) * 0.1;
        HOT for (u64 i = 0; i < N; i++) { f64 t = x[i] * y[i] + a; z[i] = t * t - x[i]; } }
    return hashw(z, N * 8);
}
/*@@ strcmp_like search @@*/
K(strcmp_like) {
    u64 N = DYN(16384); u8 *a = buf, *b = buf + N; u64 acc = 0;
    for (u64 i = 0; i < N; i++) b[i] = a[i];
    for (u64 r = 0; r < n; r++) { u64 i = 0; u64 pos = (r * 2654435761u) % N; b[pos] ^= 1;
        HOT for (; i < N; i++) if (a[i] != b[i]) break;
        acc = acc * 31 + i; b[pos] ^= 1; }
    return acc;
}
