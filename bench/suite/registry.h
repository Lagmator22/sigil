/* Single registry of suite kernels. Every runner includes this X-macro list.
 *   X(name, default_n, small_a, small_b, small_c, medium_n)
 * default_n : sized for roughly 20-200 ms natively (arm64 -O2)
 * small_*   : cheap correctness inputs; medium_n: a mid-size correctness input */
#ifndef SUITE_REGISTRY_H
#define SUITE_REGISTRY_H
#define SUITE_KERNELS(X) \
  X(collatz,    250000,   10,   100,   1000,   10000) \
  X(gcd,        200000,   3,    17,    100,    10000) \
  X(isprime64,  600000,   10,   100,   1000,   30000) \
  X(isprime32,  400000,   10,   100,   1000,   30000) \
  X(sdiv,       20000000,  5,    64,    1000,   100000) \
  X(mix64,      20000000, 5,    64,    1000,   100000) \
  X(sieve,      4000000,  10,   100,   1000,   100000) \
  X(isort,      16000,     5,    20,    100,    1000) \
  X(qsort,      400000,   5,    20,    100,    10000) \
  X(bsearch,    1000000,  5,    64,    1000,   20000) \
  X(matmul_i32, 400,      3,    8,     17,     40) \
  X(crc32,      32000000, 5,    64,    1000,   100000) \
  X(fnv1a,      32000000, 5,    64,    1000,   100000) \
  X(memops,     1000000,  5,    64,    1000,   30000) \
  X(sha256,     200000,   1,    2,     5,      100) \
  X(rc4,        30000000,  5,    64,    1000,   30000) \
  X(base64,     1000000,  5,    64,    1000,   30000) \
  X(lcs,        4500,     5,    20,    100,    300) \
  X(listchase,  10000000, 5,    64,    1000,   100000) \
  X(nqueens,    13,       4,    5,     6,      8) \
  X(bytecode_vm,1000000,  1,    5,     100,    10000) \
  X(hash16,     20000000, 5,    64,    1000,   100000) \
  X(mandelbrot, 800,      3,    8,     20,     60) \
  X(nbody,      800000,   1,    5,     100,    5000) \
  X(saxpy,      131072,   5,    64,    1000,   10000) \
  X(dot,        131072,   5,    64,    1000,   10000) \
  X(matmul_f64, 320,      3,    8,     17,     40)
#endif
