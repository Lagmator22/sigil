/* SIGIL Phase-1 differential-test kernels.
 *
 * Each kernel is a self-contained, single-argument integer function:
 *   - takes one `int` (Win64 passes it in ECX; the interpreter sets RCX),
 *   - returns one `int` (EAX),
 *   - no CRT calls, no globals, no floating point, no memory spills
 *     (small enough that -O1 keeps everything in registers).
 *
 * IMPORTANT: types are int/int32_t, never `long`. On Win64 `long` is 32-bit
 * but on the arm64 host it is 64-bit; using int keeps the native host build a
 * faithful reference for the Win64-lifted code.
 */

int sum_squares(int n);
int fib(int n);
int is_prime(int n);
int collatz_steps(int n);
int gcd(int n);
int popcount_loop(int n);
int flags_torture(int n);

/* sum of i*i for i in 1..n (0 for n < 1).  imul/add/inc/cmp/jcc. */
int sum_squares(int n)
{
    int s = 0;
    for (int i = 1; i <= n; i++)
        s += i * i;
    return s;
}

/* iterative Fibonacci: fib(0)=0, fib(1)=1, ...  The update is written as
 * in-place accumulation (b += a; a = b - a) so the compiler emits add/sub on
 * existing registers instead of a 3-address `lea` the lifter does not model.
 * The transform (a,b) -> (b, a+b) leaves fib(n) in `a`. */
int fib(int n)
{
    int a = 0, b = 1;
    while (n > 0) {
        b += a;        /* b = a + b   (add, in place) */
        a = b - a;     /* a = old b    (sub, recovers previous b) */
        n--;
    }
    return a;
}

/* trial division primality.  Uses idiv (n % i) with a loop-variable divisor,
 * so the compiler must emit a real idiv rather than a constant-division trick. */
int is_prime(int n)
{
    if (n < 2)
        return 0;
    for (int i = 2; i * i <= n; i++)
        if (n % i == 0)
            return 0;
    return 1;
}

/* Collatz step count to reach 1.  The `2` and `3` are held in registers made
 * opaque to the optimizer via an empty asm barrier (it emits no instructions),
 * which forces a genuine idiv-by-register for n%2 / n/2 and imul-by-register
 * for 3*n instead of shift/lea strength-reduction the lifter does not model. */
int collatz_steps(int n)
{
    int count = 0;
    int two = 2, three = 3;
    __asm__("" : "+r"(two), "+r"(three));  /* opaque; produces no code */
    while (n != 1) {
        if (n % two == 0)
            n = n / two;
        else
            n = n * three + 1;
        count++;
    }
    return count;
}

/* Euclid's algorithm, gcd(n, 48).  Single-arg per the interpreter contract;
 * the second operand is fixed at 48.  The divisor `b` is loop-carried, so the
 * compiler emits a real idiv for a % b. */
int gcd(int n)
{
    int a = n, b = 48;
    while (b != 0) {
        int t = a % b;
        a = b;
        b = t;
    }
    return a;
}

/* Signed-compare flag semantics near the int32 overflow boundary.  Each
 * comparison against INT_MIN/INT_MAX makes the internal cmp subtraction
 * overflow, so the branch outcome depends on OF being computed exactly
 * (JL/JGE/JLE/JG read SF!=OF).  Pure comparisons -- no UB for any input.
 * The empty asm inside each taken branch cannot be speculated, so the
 * compiler must emit real cmp+jcc rather than setcc/cmov the lifter does
 * not model. */
int flags_torture(int n)
{
    int max = 0x7fffffff, min = -0x7fffffff - 1;
    __asm__("" : "+r"(max), "+r"(min));  /* opaque; produces no code */
    int r = 0;
    if (n > min)  { r += 1;  __asm__("" : "+r"(r)); }
    if (n < max)  { r += 2;  __asm__("" : "+r"(r)); }
    if (min < n)  { r += 4;  __asm__("" : "+r"(r)); }
    if (max > n)  { r += 8;  __asm__("" : "+r"(r)); }
    if (n >= 0)   { r += 16; __asm__("" : "+r"(r)); }
    if (n <= 0)   { r += 32; __asm__("" : "+r"(r)); }
    return r;
}

/* population count via Kernighan's bit-clear: n &= n-1 each step.  Terminates
 * for every 32-bit value (unlike a signed >> loop).  `one` is opaque so `n-one`
 * lowers to sub/and-reg rather than a lea the lifter does not model. */
int popcount_loop(int n)
{
    int count = 0;
    int one = 1;
    __asm__("" : "+r"(one));  /* opaque; produces no code */
    while (n != 0) {
        n = n & (n - one);
        count++;
    }
    return count;
}
