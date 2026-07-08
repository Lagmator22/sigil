/* Phase 0 test subject: exercises each code-discovery phenomenon on purpose.
 *
 *  - plain direct calls           -> found by recursive descent from entry
 *  - dense switch                 -> compiler emits an indirect jmp + table
 *  - function pointer array       -> indirect calls; callees only reachable
 *                                    via DIR64 relocations (pass 4)
 *  - dead function                -> reachable by NO static root; shows up as
 *                                    "unknown" gap, bounding what descent can do
 */
#include <stdio.h>
#include <stdlib.h>

#define NOINLINE __attribute__((noinline))

NOINLINE static int add(int a, int b) { return a + b; }
NOINLINE static int mul(int a, int b) { return a * b; }
NOINLINE static int sub(int a, int b) { return a - b; }
NOINLINE static int mix(int a, int b) { return (a ^ b) + (a & b); }

/* static initializer of code pointers: forces DIR64 relocs into .text */
static int (*const ops[4])(int, int) = { add, mul, sub, mix };

NOINLINE static int dense_switch(int x, int a, int b) {
    switch (x & 15) {  /* dense enough that GCC emits a jump table */
    case 0:  return a + b;
    case 1:  return a - b;
    case 2:  return a * 3 + b;
    case 3:  return a ^ b;
    case 4:  return a | b;
    case 5:  return a & b;
    case 6:  return a << (b & 7);
    case 7:  return a >> (b & 7);
    case 8:  return a % (b | 1);
    case 9:  return a / (b | 1);
    case 10: return ~a + b;
    case 11: return -a * b;
    case 12: return a + b * 5;
    case 13: return a * a - b;
    case 14: return b - a * 2;
    default: return a + b + 42;
    }
}

/* never referenced anywhere: invisible to every static root */
NOINLINE int dead_function(int x) {
    int acc = 1;
    for (int i = 0; i < x; i++) acc = acc * 31 + i;
    return acc;
}

int main(int argc, char **argv) {
    int seed = argc > 1 ? atoi(argv[1]) : 7;
    long total = 0;
    for (int i = 0; i < 1000; i++) {
        total += ops[i & 3](seed + i, i);          /* indirect calls */
        total += dense_switch(i, seed, i);         /* indirect jmp   */
    }
    printf("total=%ld\n", total);
    return 0;
}
