/* Common prelude for every decision-experiment kernel. Not a library: each
 * kernel is compiled in its own translation unit so per-function flags apply
 * to exactly one function.
 *
 *   VSUF   : symbol suffix of the variant (k_<name><VSUF>)
 *   LP     : (optional) string literal, the loop pragma applied at HOT
 */
#include <stdint.h>
#include <stddef.h>
typedef uint8_t u8; typedef uint16_t u16; typedef uint32_t u32; typedef uint64_t u64;
typedef int8_t i8; typedef int16_t i16; typedef int32_t i32; typedef int64_t i64;
typedef float f32; typedef double f64;

#define CAT_(a, b) a##b
#define CAT(a, b) CAT_(a, b)
#ifndef VSUF
#define VSUF
#endif
#define K(name) uint64_t CAT(k_##name, VSUF)(uint8_t *buf, uint64_t n, uint64_t seed)

#ifdef LP
#define HOT _Pragma(LP)
#else
#define HOT
#endif

/* DYN: compile-time-unknown copy of a constant (seed is always < 2^60). */
#define DYN(c) ((u64)(c) | (seed >> 60))

static inline u64 mixr(u64 x) {
    x += 0x9E3779B97F4A7C15ull;
    x = (x ^ (x >> 30)) * 0xBF58476D1CE4E5B9ull;
    x = (x ^ (x >> 27)) * 0x94D049BB133111EBull;
    return x ^ (x >> 31);
}
/* uniform in [-1,1) */
static inline void iniF(f32 *p, u64 n, u64 s) {
    for (u64 i = 0; i < n; i++) p[i] = (f32)((i32)(mixr(i * 0x10001ull + s) >> 48) - 32768) * (1.0f / 32768.0f);
}
static inline void iniD(f64 *p, u64 n, u64 s) {
    for (u64 i = 0; i < n; i++) p[i] = (f64)((i32)(mixr(i * 0x10001ull + s) >> 48) - 32768) * (1.0 / 32768.0);
}
static inline void iniU(u32 *p, u64 n, u64 s, u32 mask) {
    for (u64 i = 0; i < n; i++) p[i] = (u32)mixr(i * 0x10001ull + s) & mask;
}
static inline void iniB(u8 *p, u64 n, u64 s) {
    for (u64 i = 0; i < n; i++) p[i] = (u8)(mixr(i * 0x10001ull + s) >> 24);
}
static inline u64 hashw(const void *p, u64 bytes) {
    const u64 *w = (const u64 *)p; u64 h = 0xcbf29ce484222325ull;
    for (u64 i = 0; i < bytes / 8; i++) { h = (h ^ w[i]) * 0x100000001b3ull; h ^= h >> 29; }
    return h;
}
