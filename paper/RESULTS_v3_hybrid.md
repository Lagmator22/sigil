# SIGIL v3 results — hybrid LLM / decision-model + compiler experiments

Date: 2026-11-14 · Machine: Apple M2 Pro, 16 GB, macOS · Plan: `PLAN_v3_hybrid.md`

## 1. Bottom line

| Question | Answer from these experiments |
|---|---|
| Can ahead-of-time translation with **no JIT** match a JIT-class translator? | **Yes on this suite.** A deterministic static recompiler runs 27 x86-64 kernels at 1.12x native arm64 time; Rosetta 2 takes 1.18x. No model is involved. |
| Does a **decision model** (Gemini Decision 1) choosing compiler options beat the compiler's defaults? | **No.** No model beats `-O2` beyond noise; from source alone it is equivalent to "always `-O3`". |
| Does an **LLM** add speed on top of the recompiler? | **Not shown.** A small on-device model (gemma4:e2b) produced 0 verified translations out of 27. A capable model was not tested. |
| How slow is the legal-everywhere interpreter? | 9.8x native, 8.3x slower than Rosetta 2. |

What this is not: the suite is 27 small single-threaded kernels with no packed SIMD, no
Windows API, no graphics. It bounds what the CPU-translation layer can do on compute
code; it is not evidence about running a game.

## 2. What was built

- **Suite** (`bench/suite/`): 27 kernels `k(buf, n, seed) -> checksum` — integer, memory,
  recursion, a jump-table bytecode VM, scalar double. One x86-64 Mach-O binary is both
  run under Rosetta 2 (oracle and speed bar) and lifted by SIGIL.
- **Lifter** (`analyzer/lift_x64.py`): linked Mach-O → SIGIL3 pure-data program; widths
  8–64, memory operands, calls, all condition codes, scalar SSE2, jump-table recovery.
  Unmodelled instructions become explicit `UNSUP` records that trap when executed.
- **Interpreter** (`interp/suite_sigil.cpp`): computed-goto threaded, no executable
  memory. Every micro-op's meaning is one `static inline` function in
  `interp/sigil_semantics.h`.
- **Static recompiler** (`recompiler/aot_emit.py`, `interp/suite_aot.cpp`): emits C++
  that calls those same semantics functions with constant operands on a local copy of
  the guest state, compiled offline by clang `-O2`. It is the interpreter partially
  evaluated over the program, so there is one definition of x86 behaviour.
- **Decision client** (`tools/decide.py`) for the Gemini Decisions API.

Correctness, re-run at the end on the final build:

| Test | Result |
|---|---|
| Suite differential test, 4 engines vs Rosetta, return value + 4 MiB buffer hash | 450 runs over 27 kernels, all pass |
| Instruction-level conformance kernels (incl. NaN/inf/denormal operands) | 130 runs over 10 kernels, all pass |
| Unmodelled instruction traps as `UNSUP` | pass |
| Legacy mingw kernels | 64/64 |

The oracle is Rosetta 2, not Intel hardware.

## 3. Result 1 — translation engines

`bench/suite/bench.py --reps 7`, median ns per kernel call, final build. The machine
was not idle (load average about 7), and this is one run, so treat differences under
about 10% as ties.

Geometric mean over 27 kernels, ratio to native arm64:

| Engine | JIT? | vs native | vs Rosetta 2 |
|---|---|---:|---:|
| Rosetta 2 | yes (AOT + JIT) | 1.18x | 1.00x |
| Static recompiler (`aot`) | no | 1.12x | 0.95x |
| Static recompiler, original flag formulas (`aot_naive`) | no | 1.18x | 1.00x |
| Interpreter | no | 9.83x | 8.32x |

Per kernel (ms):

| kernel | native | Rosetta | interp | aot | aot/native | aot/Rosetta |
|---|---:|---:|---:|---:|---:|---:|
| collatz | 29.6 | 36.0 | 289.8 | 28.3 | 0.96 | 0.79 |
| gcd | 25.9 | 29.0 | 129.4 | 27.4 | 1.06 | 0.94 |
| isprime64 | 28.1 | 31.8 | 371.0 | 23.9 | 0.85 | 0.75 |
| isprime32 | 15.8 | 15.4 | 173.0 | 15.8 | 1.00 | 1.03 |
| sdiv | 25.4 | 50.2 | 748.3 | 39.7 | 1.56 | 0.79 |
| mix64 | 40.1 | 45.2 | 672.2 | 40.2 | 1.00 | 0.89 |
| sieve | 24.4 | 23.3 | 278.0 | 19.6 | 0.80 | 0.84 |
| isort | 26.8 | 27.9 | 298.9 | 19.8 | 0.74 | 0.71 |
| qsort | 22.5 | 23.3 | 102.3 | 23.4 | 1.04 | 1.00 |
| bsearch | 28.4 | 76.5 | 269.7 | 77.3 | 2.72 | 1.01 |
| matmul_i32 | 23.0 | 19.0 | 383.3 | 23.2 | 1.01 | 1.23 |
| crc32 | 74.2 | 84.0 | 301.7 | 76.3 | 1.03 | 0.91 |
| fnv1a | 38.0 | 38.3 | 149.7 | 37.9 | 1.00 | 0.99 |
| memops | 15.2 | 13.5 | 167.1 | 11.6 | 0.76 | 0.85 |
| sha256 | 51.7 | 71.7 | 821.0 | 67.2 | 1.30 | 0.94 |
| rc4 | 27.4 | 42.7 | 711.8 | 29.3 | 1.07 | 0.69 |
| base64 | 25.0 | 26.0 | 318.3 | 24.2 | 0.97 | 0.93 |
| lcs | 16.5 | 14.7 | 250.1 | 11.6 | 0.70 | 0.79 |
| listchase | 64.7 | 71.7 | 86.8 | 60.7 | 0.94 | 0.85 |
| nqueens | 25.7 | 33.4 | 228.4 | 27.1 | 1.06 | 0.81 |
| bytecode_vm | 34.5 | 52.3 | 647.8 | 54.5 | 1.58 | 1.04 |
| hash16 | 41.4 | 51.8 | 254.5 | 43.3 | 1.05 | 0.84 |
| mandelbrot | 34.0 | 37.9 | 330.7 | 42.2 | 1.24 | 1.11 |
| nbody | 35.8 | 37.3 | 628.9 | 87.5 | 2.44 | 2.35 |
| saxpy | 17.8 | 31.5 | 344.3 | 41.6 | 2.34 | 1.32 |
| dot | 14.8 | 15.1 | 65.1 | 15.0 | 1.01 | 0.99 |
| matmul_f64 | 24.5 | 24.5 | 172.9 | 28.1 | 1.15 | 1.14 |

Reading it:

- The recompiler is more than 10% faster than Rosetta on 12 kernels, more than 10%
  slower on 5 (`matmul_i32`, `mandelbrot`, `nbody`, `saxpy`, `matmul_f64`), and within
  10% on 10.
- Four of the five slower kernels are floating point. `nbody` (2.35x Rosetta) and
  `saxpy` (1.32x) are unexplained; nobody has read their disassembly.
- A few recompiled kernels beat *native* (`isort` 0.74, `lcs` 0.70, `memops` 0.76,
  `sieve` 0.80). Native was built with auto-vectorisation off to match the x86 build,
  while the recompiled C++ is built with plain `-O2`, so this is a flag difference, not
  the recompiler being cleverer than the compiler.
- `bytecode_vm` measured 54.5 ms here and 45.9–46.6 ms in two earlier runs; that spread
  is the size of the noise.
- Two representation choices mattered, both found from disassembly:
  comparison-form flag formulas (`isort` 48.9 → 19.8 ms), and holding scalar-double XMM
  lanes as `double` instead of integers (`dot` 65.4 → 15.1 ms in the earlier run).

Why this matters for the literature: the published "LLM translation is 1.73x faster
than Rosetta 2" result (Guaranteed Guess / CRT) used `-O0` x86 binaries and no
compiler-based baseline. Here a deterministic lift plus clang reaches Rosetta-class
speed on `-O2` binaries with no model. That is consistent with those papers measuring
ahead-of-time compilation rather than the LLM — on 27 kernels, not on their benchmarks.

## 4. Result 2 — decision model as compiler chooser (negative)

Full write-up: `experiments/decision_src/RESULTS.md`. 66 hand-written loop kernels;
space A = 10 whole-function flag sets, space B = per-loop
vectorise-width/interleave/unroll pragmas; every variant checked bit-identical to
`-O2`. Ground truth from interleaved timing sweeps; noise threshold 7.6%.

Geometric-mean speedup over `-O2`, 95% bootstrap interval over functions:

| policy | space A | space B |
|---|---|---|
| always `-O3` | 1.052 [0.974, 1.196] | n/a |
| Gemini Decision 1, source only | 1.052 [0.976, 1.196] | 0.975 [0.913, 1.044] |
| Gemini Decision 1, + remarks and asm | 1.004 [1.000, 1.010] | 1.029 [0.984, 1.109] |
| Gemini Decision 1, few-shot | 1.051 [0.973, 1.193] | 1.017 [0.945, 1.115] |
| gemma4:e2b, source only | 1.052 [0.975, 1.194] | 0.921 [0.817, 1.042] |
| oracle (cross-sweep) | 1.086 [1.008, 1.237] | 1.118 [1.046, 1.223] |

- **Little headroom.** Space A's 8.6% is almost entirely one function (`bitrev_u32`,
  `-O3` about 45x faster than `-O2`); without it the oracle is about 2.5–3%.
- **Half of space B's headroom is not legitimate**: it comes from forcing vectorisation
  of floating-point sums, which passed the bit-exactness check only because the test
  inputs sum exactly. Excluding those, the oracle is 1.057x and the models are at or
  below the default (source-only 0.938 [0.894, 0.977]).
- **Source-only Gemini is "always `-O3`"**: 59 of 66 picks were `-O3` variants and the
  rest compiled to identical code.
- **The only interval excluding 1** (1.004x) comes from picking `-O2` for 51 of 66
  functions.
- **Probabilities are not useful**: confidence ranks correct picks no better than
  chance (AUC 0.28–0.67), and confidence-thresholded fallback does not help.
- **Option order**: reversed order returns identical probabilities to full precision,
  so the API scores options independently of position.
- Cost: about 0.8 s and 1.5k–3.8k tokens per request of six questions; 657,601 tokens
  in 268 requests in total.

Limits: one machine under load, hand-written kernels (not a standard benchmark),
kernels not independent, one prompt wording, zero-shot or few-shot only (no model was
trained on timing data). Claude Haiku was not run.

## 5. Result 3 — LLM lifting on top of the recompiler

Script: `experiments/bt_hybrid/run_bt_hybrid.py`. The model sees one kernel's x86-64
disassembly and constants and writes C. Ladder: compile → one-input smoke test →
full differential test against Rosetta (return value and buffer hash, 16 inputs).

| model | compiled | passed one-input smoke test | passed full differential test |
|---|---:|---:|---:|
| gemma4:e2b (local, single shot) | 16/27 | 5/27 | 0/27 |

So the on-device-size model produced no usable translation, and five of its outputs
would have been accepted by a one-input test. That is five cases from one weak model
against a deliberately weak test; it does not say how often capable models with real
test suites are wrong.

A capable model was **not tested**. A `gemini-3.8-flash` backend with up to two repair
rounds was added to the script (`LIFT_BACKEND=gemini`), but the endpoint did not answer
within 40 s on the available free-tier key and the run was stopped with no results.
Claude models were not used, to conserve the owner's usage limit. So hypothesis H2
(a verified LLM lift adds speed over the recompiler) is untested, and H4/H5 (mixed
coverage curve, decision-model routing) were not run.

## 6. Is there something novel here?

- **Decision models inside a compiler**: nobody had published this, and the answer on
  this evidence is that it does not work zero-shot. That is a negative result, suitable
  for a workshop at best.
- **Deterministic lift + clang as the missing baseline for LLM binary translation**:
  the surveys found no paper that compares LLM translation with it against Rosetta 2.
  Our numbers show the baseline is strong. This is the most defensible contribution,
  but static recompilation itself is prior art (Elevator, LLMSbt, N64Recomp,
  DiOShonored), so the claim is about the comparison, not the technique.
- **Recompiler as partial evaluation of the interpreter's own semantics**, with the
  interpreter as fallback: a clean engineering design; not checked against prior work
  for novelty.

What a paper would still need: real programs (SPEC subsets, a Doom-class game), packed
SIMD, comparison against Box64/FEX/QEMU as well as Rosetta, idle-machine timing with
intervals, and the mixed interpreter + recompiler coverage curve, which was not run.

## 7. Threats to validity

- Timing on a non-idle machine, single runs, no confidence intervals for the engine
  benchmark.
- Small kernels; code discovery is trivial here and is the hard part on real binaries.
- Native baseline built without auto-vectorisation; recompiled code built with it
  allowed.
- Rosetta 2 as oracle; x86 flags that are undefined on hardware are masked in the
  conformance tests.
- No threads, so x86 memory ordering (which Rosetta pays for) is not exercised.
- Literature claims in `PLAN_v3_hybrid.md` are from abstract-level surveys plus one
  fact-check pass through a summarising fetch tool.

## 8. Reproduce

```
make suite                      # build all runners and the lifted program
make suite-difftest             # 450-run differential test + UNSUP test
.venv/bin/python bench/suite/difftest.py --isa
.venv/bin/python bench/suite/bench.py --reps 7
sh experiments/decision_src/reproduce.sh          # decision analysis from stored data
zsh -ic '.venv/bin/python experiments/bt_hybrid/run_bt_hybrid.py --lift'   # needs Ollama
```
