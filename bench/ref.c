/* Native reference for the SIGIL differential test.
 *
 * Compiles the SAME kernels.c on the host and prints fn(arg). Because the
 * kernels use int (32-bit on both Win64 and the arm64 host) the native result
 * is a faithful oracle for the Win64-lifted-and-interpreted code.
 *
 *   ref <fn> <arg>   ->   prints the int result
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "kernels.c"

int main(int argc, char **argv)
{
    if (argc < 3) { fprintf(stderr, "usage: %s <fn> <arg>\n", argv[0]); return 1; }
    int x = atoi(argv[2]);
    const char *f = argv[1];
    int r;
    if      (!strcmp(f, "sum_squares"))   r = sum_squares(x);
    else if (!strcmp(f, "fib"))           r = fib(x);
    else if (!strcmp(f, "is_prime"))      r = is_prime(x);
    else if (!strcmp(f, "collatz_steps")) r = collatz_steps(x);
    else if (!strcmp(f, "gcd"))           r = gcd(x);
    else if (!strcmp(f, "popcount_loop")) r = popcount_loop(x);
    else if (!strcmp(f, "flags_torture")) r = flags_torture(x);
    else { fprintf(stderr, "unknown fn %s\n", f); return 2; }
    printf("%d\n", r);
    return 0;
}
