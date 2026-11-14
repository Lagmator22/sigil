/* Per-kernel timing/verification runner. TABLE (generated) defines:
 *   struct ent {const char *name; kfn fn;}; static struct ent VARS[]; NV; REFIDX (-1 if none)
 * Modes:
 *   runner verify              -> JSON: per-size ret/bufhash for every variant (incl. reference)
 *   runner calib <target_ms>   -> JSON: n such that variant 0 (-O2) takes ~target_ms
 *   runner bench <n> <rounds>  -> JSON: ns[variant][round], rounds interleaved + shuffled */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <stdint.h>
typedef uint64_t (*kfn)(uint8_t *, uint64_t, uint64_t);
struct ent { const char *name; kfn fn; };
#include TABLE
#define BUFSZ (4u << 20)
static uint64_t now_ns(void) { return clock_gettime_nsec_np(CLOCK_UPTIME_RAW); }
static void fill(uint8_t *buf, uint64_t seed) {
    uint64_t s = seed;
    for (size_t i = 0; i < BUFSZ; i += 8) {
        s += 0x9E3779B97F4A7C15ull; uint64_t z = s;
        z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull; z = (z ^ (z >> 27)) * 0x94D049BB133111EBull; z ^= z >> 31;
        memcpy(buf + i, &z, 8);
    }
}
static uint64_t hashbuf(const uint8_t *b) {
    uint64_t h = 0xcbf29ce484222325ull; const uint64_t *w = (const uint64_t *)b;
    for (size_t i = 0; i < BUFSZ / 8; i++) { h = (h ^ w[i]) * 0x100000001b3ull; h ^= h >> 29; }
    return h;
}
static uint8_t *buf, *pristine;
#define SEED 12345ull
static uint64_t timed(int v, uint64_t n, uint64_t *ret) {
    memcpy(buf, pristine, BUFSZ);
    uint64_t t0 = now_ns(); *ret = VARS[v].fn(buf, n, SEED); return now_ns() - t0;
}
int main(int argc, char **argv) {
    if (argc < 2) return 1;
    if (posix_memalign((void **)&buf, 4096, BUFSZ) || posix_memalign((void **)&pristine, 4096, BUFSZ)) return 1;
    fill(pristine, SEED);
    if (!strcmp(argv[1], "verify")) {
        uint64_t sizes[] = {1, 2, 3, 7, 37, 129};
        printf("{\"names\":[");
        for (int v = 0; v < NV; v++) printf("%s\"%s\"", v ? "," : "", VARS[v].name);
        printf("],\"sizes\":[1,2,3,7,37,129],\"out\":[");
        for (int v = 0; v < NV; v++) {
            printf("%s[", v ? "," : "");
            for (int s = 0; s < 6; s++) {
                uint64_t ret; memcpy(buf, pristine, BUFSZ); ret = VARS[v].fn(buf, sizes[s], SEED);
                printf("%s\"%016llx:%016llx\"", s ? "," : "", (unsigned long long)ret, (unsigned long long)hashbuf(buf));
            }
            printf("]");
        }
        printf("]}\n"); return 0;
    }
    if (!strcmp(argv[1], "calib")) {
        double target = atof(argv[2]) * 1e6; uint64_t n = 1, ret, t;
        for (;;) { t = timed(0, n, &ret); if (t > 3e6 || n > (1ull << 40)) break; n *= 2; }
        for (int it = 0; it < 3; it++) {
            n = (uint64_t)((double)n * target / (double)t); if (n < 1) n = 1;
            uint64_t best = ~0ull; for (int k = 0; k < 3; k++) { t = timed(0, n, &ret); if (t < best) best = t; } t = best;
        }
        printf("{\"n\":%llu,\"ns\":%llu}\n", (unsigned long long)n, (unsigned long long)t); return 0;
    }
    if (!strcmp(argv[1], "bench")) {
        uint64_t n = strtoull(argv[2], 0, 0); int rounds = atoi(argv[3]); uint64_t ret;
        unsigned rs = argc > 4 ? (unsigned)atoi(argv[4]) : 1; srand(rs);
        uint64_t (*ns)[64] = calloc(NV, sizeof *ns); int order[64];
        int nt = NV; /* time everything except the reference variant */
        if (REFIDX >= 0) nt = NV - 1; /* reference is last */
        for (int v = 0; v < nt; v++) timed(v, n, &ret); /* warm-up pass */
        for (int r = 0; r < rounds; r++) {
            for (int v = 0; v < nt; v++) order[v] = v;
            for (int v = nt - 1; v > 0; v--) { int j = rand() % (v + 1); int t = order[v]; order[v] = order[j]; order[j] = t; }
            for (int k = 0; k < nt; k++) { int v = order[k]; ns[v][r] = timed(v, n, &ret); }
        }
        printf("{\"n\":%llu,\"rounds\":%d,\"names\":[", (unsigned long long)n, rounds);
        for (int v = 0; v < nt; v++) printf("%s\"%s\"", v ? "," : "", VARS[v].name);
        printf("],\"ns\":[");
        for (int v = 0; v < nt; v++) { printf("%s[", v ? "," : ""); for (int r = 0; r < rounds; r++) printf("%s%llu", r ? "," : "", (unsigned long long)ns[v][r]); printf("]"); }
        printf("]}\n"); return 0;
    }
    return 1;
}
