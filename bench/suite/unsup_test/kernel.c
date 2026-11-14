/* Deliberately contains an instruction the lifter does not model (popcnt, bsf).
 * Used by test_unsup.sh to prove the "never silently mis-translate" invariant. */
#include <stdint.h>
uint64_t k_unsup(uint8_t *buf, uint64_t n, uint64_t seed) {
    if (n == 0) return seed;                 /* path that avoids the unmodelled instruction */
    uint64_t r;
    __asm__ volatile("popcntq %1, %0" : "=r"(r) : "r"(seed));
    return r + buf[0];
}
