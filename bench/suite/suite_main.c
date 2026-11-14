/* Native runner (x86_64 under Rosetta, or arm64): links kernels.o separately so
 * kernels are never inlined into the harness.
 * CLI: --list | <kernel> <n> <seed> | --bench <kernel> <n> <seed> <reps> */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "harness.h"
#if defined(SUITE_REGISTRY_FILE)
#include SUITE_REGISTRY_FILE
#elif defined(ISA_SUITE)
#include "isa_registry.h"
#else
#include "registry.h"
#endif

#define DECL(name, ...) uint64_t k_##name(uint8_t *, uint64_t, uint64_t);
SUITE_KERNELS(DECL)
typedef uint64_t (*kfn)(uint8_t *, uint64_t, uint64_t);
struct kent { const char *name; kfn fn; uint64_t dn; };
#define ENT(name, dn, ...) { #name, k_##name, dn },
static const struct kent KS[] = { SUITE_KERNELS(ENT) };
#define NK (sizeof KS / sizeof KS[0])

static uint64_t now_ns(void) { return clock_gettime_nsec_np(CLOCK_UPTIME_RAW); }

int main(int argc, char **argv) {
    if (argc >= 2 && !strcmp(argv[1], "--list")) {
        for (size_t i = 0; i < NK; i++) printf("%s %llu\n", KS[i].name, (unsigned long long)KS[i].dn);
        return 0;
    }
    int bench = argc >= 2 && !strcmp(argv[1], "--bench");
    int a = bench ? 2 : 1;
    if (argc < a + 3 || (bench && argc < a + 4)) {
        fprintf(stderr, "usage: %s --list | <kernel> <n> <seed> | --bench <kernel> <n> <seed> <reps>\n", argv[0]);
        return 1;
    }
    const struct kent *k = 0;
    for (size_t i = 0; i < NK; i++) if (!strcmp(KS[i].name, argv[a])) k = &KS[i];
    if (!k) { fprintf(stderr, "unknown kernel %s\n", argv[a]); return 1; }
    uint64_t n = strtoull(argv[a + 1], 0, 0), seed = strtoull(argv[a + 2], 0, 0);
    int reps = bench ? atoi(argv[a + 3]) : 1;
    uint8_t *buf;
    if (posix_memalign((void **)&buf, 4096, SUITE_BUF_BYTES)) return 1;
    uint64_t *t = malloc(sizeof(uint64_t) * (reps > 0 ? reps : 1)), ret = 0, hash = 0;
    for (int r = 0; r < (reps > 0 ? reps : 1); r++) {
        suite_fill(buf, seed);
        uint64_t t0 = now_ns();
        ret = k->fn(buf, n, seed);
        t[r] = now_ns() - t0;
        hash = suite_hash(buf);
    }
    if (!bench) { printf("ret=%016llx bufhash=%016llx\n", (unsigned long long)ret, (unsigned long long)hash); return 0; }
    printf("{\"kernel\":\"%s\",\"n\":%llu,\"seed\":%llu,\"ns\":[", k->name, (unsigned long long)n, (unsigned long long)seed);
    for (int r = 0; r < reps; r++) printf("%s%llu", r ? "," : "", (unsigned long long)t[r]);
    printf("],\"ret\":\"%016llx\",\"bufhash\":\"%016llx\"}\n", (unsigned long long)ret, (unsigned long long)hash);
    return 0;
}
