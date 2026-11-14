/* Shared harness pieces for every suite runner (x86 Mach-O, arm64, sigil).
 * Header-only, C99/C++ compatible. NOT lifted: only kernels.c is. */
#ifndef SUITE_HARNESS_H
#define SUITE_HARNESS_H
#include <stdint.h>
#include <stddef.h>

#define SUITE_BUF_BYTES (4u << 20)

/* deterministic fill: splitmix64 stream over 8-byte words */
static inline void suite_fill(uint8_t *buf, uint64_t seed) {
    uint64_t s = seed;
    for (size_t i = 0; i < SUITE_BUF_BYTES; i += 8) {
        s += 0x9E3779B97F4A7C15ull;
        uint64_t z = s;
        z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull;
        z = (z ^ (z >> 27)) * 0x94D049BB133111EBull;
        z ^= z >> 31;
        for (int b = 0; b < 8; b++) buf[i + b] = (uint8_t)(z >> (8 * b));
    }
}

/* 64-bit FNV-1a over the whole buffer */
static inline uint64_t suite_hash(const uint8_t *buf) {
    uint64_t h = 0xcbf29ce484222325ull;
    for (size_t i = 0; i < SUITE_BUF_BYTES; i++) { h ^= buf[i]; h *= 0x100000001b3ull; }
    return h;
}
#endif
