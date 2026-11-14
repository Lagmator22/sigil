# Do decision models beat the compiler's own defaults? Results

Machine: Apple M2 Pro (arm64), Apple clang 21.0.0, macOS. 66 loop kernels, two decision spaces, Gemini Decision 1 (4 conditions), local gemma4:e2b (1 condition). Claude Haiku was **skipped** (owner quota).

## Verdict (read this first)

1. **Headroom exists but is small and concentrated.** Whole-function flags (space A): the per-function best of 10 configs beats -O2 by a geometric mean of 1.093x in-sample (1.086x when the winner is picked on one sweep and scored on another). **That is almost entirely one function**: `bitrev_u32`, where -O3 is 45.6x faster than -O2 (44x in s1, 45x in s2; cause not investigated, presumably the 32-iteration inner loop is only unrolled/vectorised at -O3). Without it the space-A oracle is 1.032x in-sample / 1.025x cross-sweep, and always-O3 is 0.993x [0.968, 1.009] (i.e. no better than -O2). Only 5-7 of 66 functions have a space-A best that beats -O2 by more than the noise threshold. -O3 and -O2 produce byte-identical machine code for 26/66 functions.
2. **Pragma headroom (space B) is larger (1.121x) but about half of it is not legitimate.** Forcing `vectorize_width(W>=2)` on FP reductions (dot_f64 8.2x, matvec_f64 4.5x, matmul_f64_ijk 1.5x) makes clang reassociate the reduction. Outputs matched `-O2` only because my inputs are exactly representable in binary64 (sums are exact, so order is irrelevant); dot_f32/trisolv_f64 were caught by the bit-exactness check, the f64 ones were not. In general these variants are NOT semantics-preserving. Under the strict rule (width>=2 pragma on the 5 FP-reduction functions disallowed) space-B headroom is 1.057x in-sample / 1.054x cross-sweep, and 11/66 functions have a best beating default by more than noise.
3. **No model beats the compiler default in a way I would call a win.** A "win" = bootstrap 95% CI of the geomean speedup over -O2 excludes 1. The only row that does is Gemini C1 in space A at 1.004x [1.000, 1.010], which is -O2 on 51/66 functions and -O3 on 15; its whole gain comes from -O3 on a handful of loop-vectorisation cases given the compiler's own remarks as input (jacobi2d_f32 1.16x, matmul_f64_ikj 1.09x, lu_f64 1.02x); the lower CI bound is 1.000 to three decimals and only two functions (jacobi2d_f32, matmul_f64_ikj) gain by more than the 7.56% tie threshold. Treat as fragile/negligible, not as a result. In space B no row has a CI excluding 1 on the upside; Gemini C0 (0.975 [0.913, 1.044]), and under the strict-FP rule C0 (0.938 [0.894, 0.977]) and gemma (0.871 [0.789, 0.944]) are significantly *worse* than the default.
4. **Space A, Gemini C0 (zero-shot, 1.052x) is exactly "always -O3"**: 59/66 picks are an O3-family variant, and the 7 others (5 x O2, 2 x O2_novec) have machine code identical to -O3 on those functions, so every column (geomean, wins, losses, worst case 0.506x) equals "always -O3" to the digit. gemma4:e2b answered `O3_maxbw` for all 66 functions (and `vec4_il4` for 64/66 in space B, constant yes/no ~0.5-0.7) and so also equals always-O3 in A and is the worst row in B. The model adds nothing over the constant policy "-O3". The 1.052x is the bitrev_u32 outlier (45.6x); without that function the same policy is 0.993x. The same policy also takes the single worst case (small_matmul4_i32, 0.506x slower than -O2).
5. **Calibration is poor and the confidence carries ~no usable signal.** See tables. Gemini's top-option probability is 0.2-0.34 on average (choice probabilities are spread over near-equivalent options), while the top option is in the tied-best set 65-92% of the time, so the model is badly *under*-confident (ECE 0.43-0.64) and its confidence ranks correct above incorrect no better than chance (AUC 0.28-0.67). Leave-one-out confidence thresholding does not help (0.987-1.010, all CIs include 1; it falls back to the default for 41-91% of functions).
6. **Yes/no questions: no better than the majority class.** The labels are heavily imbalanced (the "yes" side is the majority on every question), so majority-class accuracy is 0.67-0.93; Gemini's accuracy is below the majority-class accuracy for every question and every condition, and its Brier score is worse than predicting the base rate in every case. AUCs are 0.36-0.95 on tiny n (6 to 45 labelled functions). The best number is AUC 0.95 for n_vec under C2 (45 labelled functions), which is partly read off the input (see above). C1/C2 inputs contain the vectoriser's own remarks (and C2 other functions' measured outcomes), so "is this loop vectorised/does vectorising help" accuracy there is partly read off the input.
7. **Cost:** a decision is cheap and fast (0.8 s per request, 1.5k tokens zero-shot, 3.0k with assembly/remarks, 3.8k few-shot; 6 questions per request), but cheap is irrelevant if the choice is not better than a constant.

**What the evidence supports:** on this machine, for this kind of code, LLVM -O2 is already within noise of the best of ~10 whole-function configurations for almost every function; the available gain is a handful of functions; a decision model given source (and even given compiler remarks/measurements of other functions) does not reliably find them, and its probabilities are not calibrated against measured speed. **What it does not support:** any claim about other hardware, other compilers, larger real programs, different prompt designs/fine-tuning, or models trained on timing data. A decision model *trained* on measured outcomes (not zero/few-shot) is untested here. Verdict for the paper direction: the "off-the-shelf decision model as a compiler heuristic" version of the idea looks negative; headroom is too small relative to noise in space A, and in space B the large wins are mostly illegitimate FP reassociation.

## Methods (short)
- **Kernels:** 66 loop kernels written for this experiment (not PolyBench; PolyBench was not fetched, shortcut taken to save effort), `kernels/kernels_all.c`, 25 families (axpy, dot, reductions, conditionals, stencils, matmul/matvec/LU/trisolv/Floyd, scatter/gather, early-exit searches, bit tricks, small-trip loops...). Each returns a checksum; one `HOT` marker per function on its hot innermost loop. Each is its own translation unit (`build/src/*.c`), compiled with `-ffp-contract=off` (otherwise the -O0 reference differs from -O2 through fmuladd) and no fast-math.
- **Space A (10):** O2 (baseline), O1, O3, Os, O2 -fno-vectorize -fno-slp-vectorize, O3 -funroll-loops, O2 -fno-unroll-loops, O3 -fno-inline, O3 -mllvm -vectorizer-maximize-bandwidth, O2 -mllvm -unroll-threshold=600. **Space B (17 options):** `default` (no pragma, -O2) + vectorize_width {1,2,4,8} x interleave_count {1,2,4} + `vectorize(disable) unroll_count` {1,2,4,8}, all at -O2.
- **Verification:** every variant compared to -O2 on 6 repetition counts (return value + hash of the 4 MB buffer); -O2 also compared to an -O0 build. Excluded because output changed: dot_f32 and trisolv_f64, all vec width>=2 variants (18 variant-instances of 1716). Whether a pragma was honoured: vectoriser remark at the hot-loop line shows the requested W/I *and* the machine code differs from -O2: 497 of 792 vec-pragma variants. Variants with byte-identical machine code are merged (time = mean of the cluster) so "no-op" variants cannot create phantom headroom (e.g. -Os == -O1 for many kernels, O3_unroll == O3).
- **Timing:** all variants of a function are linked into one per-function runner and timed in-process, kernel call only, each call sized to ~30 ms at -O2 (`results/calib.json`), buffer restored from a pristine copy before every call; per round all 28 variants run in a shuffled order; statistic = minimum over rounds. Three sweeps: s1 (11 rounds), s2 (3 rounds), s3 (11 rounds). **Primary ground truth = geomean of s1 and s2** (the sweeps whose noise I could assess before the model queries; see threats). Two identical copies of the -O2 and -O3 objects (`O2dup`, `O3dup`) are timed in every round to measure the noise floor. Tie/significance threshold = 2 x max(std of same-binary log-ratio, std of run-to-run log-ratio between s1 and s2) = 0.0729 log units = **7.56%**. Everything within it is a tie.
- **Oracle:** per-function best valid variant. "In-sample" is optimistic (winner's curse); "honest cross-sweep" picks the best on one sweep and scores it on the others.
- **Models:** Gemini Decision 1 via `tools/decide.py`: each request = one shared input (target description + C source [+ remarks + O2 asm excerpt for C1] [+ 8 measured other-family functions for C2]) and six questions: choice A (10 options), choice B (17 options) and four yes/no (n_o3: is -O3 faster than -O2; n_vec: is vectorised -O2 faster than -fno-vectorize; n_il4: interleave 4 vs 1 at width 4; n_u4: unroll 4 vs 1 scalar). Conditions: C0 source only; C1 + LLVM remarks for -O2/-O3 + first 110 lines of -O2 AArch64 assembly; C2 = C0 + 8 randomly drawn (seeded by function name) functions from *other families* with their measured outcomes (leave-one-out by construction: the function and its family never appear in its own context; example outcomes come from the s1+s2 ground truth); C0rev = C0 with both option lists in reverse order. gemma4:e2b via Ollama (constrained JSON with enum, temperature 0, no thinking): C0 only; it returns a point choice (no probabilities available, no log-probs used), so it has no calibration row. Haiku: skipped.
- **Statistics:** geomean over functions with 95% bootstrap CI (4000 resamples over functions); a model pick that is an excluded variant falls back to the default (counted as "invalid picks").


## Order sensitivity and API behaviour
C0 and C0rev are separate API calls (different request bodies and cache keys; 268 requests in the ledger = 4 earlier + 4 x 66). The returned probability for every option is identical to full float precision under reversed option order (max abs difference 0.0 on the checked function; mean TVD 0.000 over all functions, table above). So the API appears to score each option independently of position; this is a property of the API, not a caching artifact. It also means "reversal" tests nothing about position bias: a prompt-wording sensitivity check was not run.

## Sensitivity analyses (full tables in results/RESULTS_tables_*.md)
- **Drop bitrev_u32** (`RESULTS_tables_dropbitrev_u32.md`): space-A oracle 1.032 [1.010, 1.061] in-sample, 1.025 cross-sweep; always-O3 0.993 [0.969, 1.009]; Gemini C0 0.993 [0.969, 1.009]; C1 1.004 [1.000, 1.010]; C2 0.991 [0.967, 1.007]. Space B unchanged (oracle 1.123; C0 0.974 [0.915, 1.043]; C1 1.029 [0.984, 1.115]; C2 1.017 [0.940, 1.123]).
- **Strict FP** (`RESULTS_tables_strictfp.md`): space-B oracle 1.057 [1.031, 1.090]; always default 1.000; C0 0.938 [0.894, 0.977]; C1 0.997 [0.980, 1.014]; C2 0.963 [0.925, 0.998]; gemma 0.871 [0.789, 0.944]. No model beats default.
- **Including s3** (`RESULTS_tables_s1s2s3.md`): headline numbers move by <=0.003 (A oracle 1.093, B oracle 1.123; Gemini C1/A 1.004 [1.000, 1.009]) and the tie threshold becomes 11.7%. Conclusions unchanged.

## Threats to validity and shortcuts (be explicit)
- **Machine load / noise.** The machine was shared with other jobs during all sweeps (load average 4-16; the other agent compiled, and a local Gemma run plus another experiment (`experiments/bt_hybrid`) ran during s3). Sweeps ran at background priority (nice). Noise (identical binary vs itself, std of log ratio): s1 0.014, s2 0.049 (3 rounds only), s3 0.080 (worst, maximum single deviation 55%). Hence the primary ground truth excludes s3 and the tie threshold is a conservative 7.6%; many real differences of a few percent are therefore labelled ties, which also makes "beating the default" harder to demonstrate for any chooser. s2 has 3 rounds, not 11 (relaunched by someone else with fewer rounds while I was paused; I did not choose this).
- **Sample size / one machine / one compiler.** 66 synthetic kernels in 25 families (not independent: bootstrap over functions treats them as independent; confidence intervals are probably too narrow), M2 Pro only, clang 21 only, cache-resident data, per-function TUs (cross-function inlining and real programs not covered), hot-loop-only pragmas.
- **FP-reduction pragma variants** are not semantics-preserving in general (see verdict 2); the primary B numbers include them, the strict-FP table removes them. My bit-exactness check is on one input family and can miss reassociation.
- **LLVM default (W, I) choice** is read from remarks at the hot-loop line; for some FP-reduction loops (dot_f64) the remark says vectorised although the timing equals scalar code, so the "default choice" histogram may be mis-attributed. At -O2 the vectoriser chose (None/not vectorised) 22, (4,4) 17, (2,4) 10, (16,4) 4, (16,1) 3, others 10. The default (-O2 / no pragma) is within the tied-best set for 59/66 (A) and 53/66 (B) functions in the primary ground truth.
- **Prompt sensitivity:** one prompt wording per condition; no wording variants, no repeated sampling. Option-order reversal is a no-op for this API (see above). **Few-shot (C2)** examples were drawn at random from other families (not nearest neighbours), 8 examples, outcomes taken from s1+s2; a family-level leave-out is the only leakage control (no near-duplicate check beyond families: e.g. matmul/matvec families are separate and similar).
- **Training-data leakage:** the kernels are my own simple loops, but patterns (saxpy, dot, matmul, stencils, CRC, FNV) are ubiquitous and may be memorised; not measurable here.
- **C1/C2 give away information:** C1 includes the vectoriser's own remarks and C2 includes measured outcomes of other functions; yes/no accuracy there is not a pure prediction. The O2 assembly in C1 is truncated to 110 lines.
- **Merging code-identical variants** reduces noise but means time differences between identical binaries are discarded (by design). `-Os` and `-O1` generated identical code for many kernels.
- **Winner's curse** inflates "in-sample" oracle/best-fixed numbers; the cross-sweep oracle (only 2-3 sweeps) is the honest estimate, and the "best fixed in hindsight" row is in-sample (leave-one-out row shown).
- **Gemma:** works technically (constrained JSON) but degenerates to a constant answer and exposes no probabilities; it is a weak baseline, not evidence about small models in general. **Haiku: not run** (owner quota). No Haiku numbers exist.
- **Files not written by me:** `scripts/ask_local.py`, `scripts/gt_summary.py`, `scripts/analyze.py`, `REPORT.md`, `results/summary.json` and the cache of C1/C2 (partly) and gemma were produced by another process in this directory while I was paused; `analyze.py` uses different (looser) statistics and I do not use or vouch for its output. `scripts/gt.py` gained `compute_gt()` from that process, which I use (its noise threshold is the 2-sigma rule above) and reviewed. `tools/decide.py` was changed by someone other than me (a thread lock around the ledger read/modify/write; the diff is only that, plus `import threading`); I made no change to it. I checked that the budget guard still refuses (budget 1000 vs 657,601 used: refused before any request) and that the ledger counts requests.
- **Token usage:** before 1,300 tokens / 4 requests at start; one test request of mine and the owner's runs later: **after 657,601 tokens / 268 requests** (budget 10,000,000).

## Reproduce
- Analysis from stored data only: `sh experiments/decision_src/reproduce.sh` (writes `results/RESULTS_tables*.md`, `eval*.json`).
- Re-measure: `sh experiments/decision_src/remeasure.sh <sweep-id> [rounds]` (rebuilds everything, ~10-25 min per sweep on a quiet machine).
- Model queries (cached, re-runs are free): `zsh -ic 'cd /Users/lagmator22/sigil && .venv/bin/python experiments/decision_src/scripts/ask_gemini.py C0|C1|C2|C0rev'`; `scripts/ask_local.py` (Gemma); `scripts/ask_haiku.py` exists but was never run.
- Raw timings: `results/sweep_s1.json, sweep_s2.json, sweep_s3.json` (all rounds, all variants); model responses: `cache/`.

# Full tables (primary analysis: ground truth = s1+s2, 66 functions)

## Noise floor
- sweeps used: ['s1', 's2'] (rounds: 11, 3)
- identical binary vs itself (O2 vs O2dup, O3 vs O3dup, per sweep, n=264): std of log-ratio 0.0365, median |.| 0.0042, max |.| 0.3161
- run-to-run (same variant, sweep 1 vs 2, n=1716): std 0.0345, median |.| 0.0152, max |.| 0.4764
- tie threshold used everywhere: 2 x max(std_same, std_r2r) = 0.0729 in log units = 7.56%

## Oracle headroom (per-function best of valid variants)
| space | oracle | gm vs -O2 [95% CI] | gm vs -O3 [95% CI] | #functions with best > O2 by more than the tie threshold |
|---|---|---|---|---|
| A | oracle, in-sample (optimistic) | 1.093 [1.014, 1.239] | 1.039 [1.011, 1.076] | 7/66 |
| A | oracle, cross-sweep (honest) | 1.086 [1.008, 1.237] | n/a | 6/66 |
| B | oracle, in-sample (optimistic) | 1.121 [1.050, 1.224] | 1.065 [0.909, 1.211] | 13/66 |
| B | oracle, cross-sweep (honest) | 1.118 [1.046, 1.223] | n/a | 13/66 |

Space A in-sample oracle speedup over -O2 distribution: min 1.000, p25 1.000, median 1.003, p75 1.006, p90 1.082, max 45.612

Space B in-sample oracle speedup over -O2 distribution: min 1.000, p25 1.000, median 1.003, p75 1.051, p90 1.360, max 8.213

-O3 vs -O2 over functions: gm speedup of O3 1.052 [0.974, 1.197]; faster by >tau on 4, slower by >tau on 2, same machine code on 26

LLVM default hot-loop choice at -O2 (width, interleave) -> #functions (None = not vectorised/no remark): (None, None):22, (4, 4):17, (2, 4):10, (16, 4):4, (16, 1):3, (4, 1):2, (8, 1):2, (16, 2):2, (8, 4):1, (1, 4):1, (1, 2):1, (2, 1):1

LLVM default hot-loop choice at -O3 (width, interleave) -> #functions (None = not vectorised/no remark): (None, None):23, (4, 4):16, (2, 4):10, (16, 4):4, (16, 1):3, (4, 1):2, (8, 1):2, (16, 2):2, (8, 4):1, (1, 4):1, (1, 2):1, (2, 1):1
Vector pragmas honoured (remark matches requested W/I and code differs from -O2): 497/792. Variants excluded for changing output: {'dot_f32': ['vec2_il1', 'vec2_il2', 'vec2_il4', 'vec4_il1', 'vec4_il2', 'vec4_il4', 'vec8_il1', 'vec8_il2', 'vec8_il4'], 'trisolv_f64': ['vec2_il1', 'vec2_il2', 'vec2_il4', 'vec4_il1', 'vec4_il2', 'vec4_il4', 'vec8_il1', 'vec8_il2', 'vec8_il4']}
LLVM default (-O2/default) is within the tied-best set for A on 59/66 functions, for B on 53/66.

## Space A: policies (geomean speedup, 95% bootstrap CI over 66 functions; >1 = faster)
| policy | vs -O2 | vs -O3 | top-1 in tied-best | mean regret vs best | #slower than O2 (>tau) | #faster (>tau) | worst vs O2 | invalid picks |
|---|---|---|---|---|---|---|---|---|
| always O2 (default) | 1.000 [1.000, 1.000] | 0.950 [0.836, 1.026] | 0.89 | 9.3% | 0 | 0 | 1.000 | 0 |
| always O3 | 1.052 [0.974, 1.196] | 1.000 [1.000, 1.000] | 0.92 | 3.9% | 2 | 4 | 0.506 | 0 |
| best fixed in hindsight (O3_noinline; in-sample) | 1.057 [0.980, 1.201] | 1.005 [1.000, 1.010] | 0.92 | 3.4% | 2 | 5 | 0.521 | 0 |
| best fixed, leave-one-out | 0.998 [0.975, 1.015] | 0.948 [0.842, 1.009] | 0.91 | 9.5% | 2 | 4 | 0.521 | 0 |
| uniform random (expected) | 0.746 [0.688, 0.816] | 0.709 [0.642, 0.771] | | | | | | |
| oracle, in-sample (optimistic) | 1.093 [1.014, 1.239] | 1.039 [1.011, 1.076] | | | | | | |
| oracle, cross-sweep (honest) | 1.086 [1.008, 1.237] |  | | | | | | |
| gemini_C0 | 1.052 [0.976, 1.196] | 1.000 [1.000, 1.000] | 0.92 | 3.9% | 2 | 4 | 0.506 | 0 |
| gemini_C1 | 1.004 [1.000, 1.010] | 0.954 [0.840, 1.030] | 0.92 | 8.9% | 0 | 2 | 0.993 | 0 |
| gemini_C2 | 1.051 [0.973, 1.193] | 0.999 [0.996, 1.001] | 0.91 | 4.0% | 2 | 3 | 0.506 | 0 |
| gemini_C0rev | 1.052 [0.978, 1.195] | 1.000 [1.000, 1.000] | 0.92 | 3.9% | 2 | 4 | 0.506 | 0 |
| gemma4_e2b_C0 | 1.052 [0.975, 1.194] | 1.000 [1.000, 1.000] | 0.92 | 3.9% | 2 | 4 | 0.506 | 0 |

Fraction of (honest) oracle headroom captured, log scale (headroom = 1.086x):
- gemini_C0: 61.6% (CI of speedup 0.974-1.194; beats default beyond CI: no)
- gemini_C1: 4.8% (CI of speedup 1.000-1.010; beats default beyond CI: YES)
- gemini_C2: 59.8% (CI of speedup 0.976-1.194; beats default beyond CI: no)
- gemini_C0rev: 61.6% (CI of speedup 0.974-1.195; beats default beyond CI: no)
- gemma4_e2b_C0: 61.6% (CI of speedup 0.974-1.194; beats default beyond CI: no)

## Space B: policies (geomean speedup, 95% bootstrap CI over 66 functions; >1 = faster)
| policy | vs -O2 | vs -O3 | top-1 in tied-best | mean regret vs best | #slower than O2 (>tau) | #faster (>tau) | worst vs O2 | invalid picks |
|---|---|---|---|---|---|---|---|---|
| always O2 (default) | 1.000 [1.000, 1.000] | 0.950 [0.836, 1.026] | 0.80 | 12.1% | 0 | 0 | 1.000 | 0 |
| best fixed in hindsight (vec8_il4; in-sample) | 1.006 [0.931, 1.112] | 0.956 [0.818, 1.085] | 0.65 | 11.4% | 18 | 9 | 0.483 | 2 |
| best fixed, leave-one-out | 0.935 [0.878, 0.986] | 0.889 [0.768, 0.988] | 0.62 | 19.9% | 19 | 7 | 0.246 | 2 |
| uniform random (expected) | 0.700 [0.606, 0.800] | 0.666 [0.543, 0.790] | | | | | | |
| oracle, in-sample (optimistic) | 1.121 [1.050, 1.224] | 1.065 [0.909, 1.211] | | | | | | |
| oracle, cross-sweep (honest) | 1.118 [1.046, 1.223] |  | | | | | | |
| gemini_C0 | 0.975 [0.913, 1.044] | 0.926 [0.805, 1.038] | 0.65 | 15.0% | 10 | 3 | 0.483 | 2 |
| gemini_C1 | 1.029 [0.984, 1.109] | 0.978 [0.840, 1.096] | 0.76 | 9.0% | 2 | 2 | 0.721 | 1 |
| gemini_C2 | 1.017 [0.945, 1.115] | 0.966 [0.831, 1.099] | 0.73 | 10.2% | 9 | 5 | 0.483 | 1 |
| gemini_C0rev | 0.975 [0.914, 1.043] | 0.926 [0.795, 1.038] | 0.65 | 15.0% | 10 | 3 | 0.483 | 2 |
| gemma4_e2b_C0 | 0.921 [0.817, 1.042] | 0.876 [0.734, 1.021] | 0.58 | 21.6% | 19 | 5 | 0.114 | 2 |

Fraction of (honest) oracle headroom captured, log scale (headroom = 1.118x):
- gemini_C0: -23.0% (CI of speedup 0.912-1.045; beats default beyond CI: no)
- gemini_C1: 25.3% (CI of speedup 0.984-1.110; beats default beyond CI: no)
- gemini_C2: 14.9% (CI of speedup 0.945-1.118; beats default beyond CI: no)
- gemini_C0rev: -23.0% (CI of speedup 0.914-1.045; beats default beyond CI: no)
- gemma4_e2b_C0: -73.4% (CI of speedup 0.818-1.039; beats default beyond CI: no)

## Calibration of the choice (P(choice in tied-best set))
| model | space | mean conf | actual top-1 acc | ECE | Brier | AUC(conf->correct) | mean prob mass on tied-best set |
|---|---|---|---|---|---|---|---|
| gemini_C0 | A | 0.298 | 0.924 | 0.627 | 0.461 | 0.6721311475409836 | 0.8416181642833082 |
| gemini_C0 | B | 0.217 | 0.652 | 0.434 | 0.431 | 0.391304347826087 | 0.5574811995816668 |
| gemini_C1 | A | 0.287 | 0.924 | 0.637 | 0.479 | 0.2819672131147541 | 0.8281936998229456 |
| gemini_C1 | B | 0.316 | 0.758 | 0.442 | 0.396 | 0.4825 | 0.6504331700507278 |
| gemini_C2 | A | 0.337 | 0.909 | 0.572 | 0.415 | 0.4583333333333333 | 0.8309297953529843 |
| gemini_C2 | B | 0.260 | 0.727 | 0.468 | 0.422 | 0.4791666666666667 | 0.6182725578018526 |
| gemini_C0rev | A | 0.298 | 0.924 | 0.627 | 0.461 | 0.6721311475409836 | 0.8416181642833082 |
| gemini_C0rev | B | 0.217 | 0.652 | 0.434 | 0.431 | 0.391304347826087 | 0.5574811995816668 |

Reliability tables (bin, n, mean confidence, empirical frequency in tied-best set):
- gemini_C0 / A: [0.0,0.2) n=0 p=- freq=-; [0.2,0.4) n=66 p=0.30 freq=0.92; [0.4,0.6) n=0 p=- freq=-; [0.6,0.8) n=0 p=- freq=-; [0.8,1.0) n=0 p=- freq=-
- gemini_C0 / B: [0.0,0.2) n=28 p=0.17 freq=0.71; [0.2,0.4) n=38 p=0.26 freq=0.61; [0.4,0.6) n=0 p=- freq=-; [0.6,0.8) n=0 p=- freq=-; [0.8,1.0) n=0 p=- freq=-
- gemini_C1 / A: [0.0,0.2) n=0 p=- freq=-; [0.2,0.4) n=65 p=0.29 freq=0.92; [0.4,0.6) n=1 p=0.41 freq=1.00; [0.6,0.8) n=0 p=- freq=-; [0.8,1.0) n=0 p=- freq=-
- gemini_C1 / B: [0.0,0.2) n=9 p=0.16 freq=0.78; [0.2,0.4) n=42 p=0.28 freq=0.76; [0.4,0.6) n=15 p=0.50 freq=0.73; [0.6,0.8) n=0 p=- freq=-; [0.8,1.0) n=0 p=- freq=-
- gemini_C2 / A: [0.0,0.2) n=0 p=- freq=-; [0.2,0.4) n=56 p=0.32 freq=0.91; [0.4,0.6) n=10 p=0.43 freq=0.90; [0.6,0.8) n=0 p=- freq=-; [0.8,1.0) n=0 p=- freq=-
- gemini_C2 / B: [0.0,0.2) n=13 p=0.18 freq=0.69; [0.2,0.4) n=51 p=0.27 freq=0.73; [0.4,0.6) n=2 p=0.46 freq=1.00; [0.6,0.8) n=0 p=- freq=-; [0.8,1.0) n=0 p=- freq=-

## Confidence thresholding (fall back to default below threshold; threshold chosen leave-one-out)
| model | space | gm vs -O2 [95% CI] | fraction falling back |
|---|---|---|---|
| gemini_C0 | A | 0.993 [0.968, 1.009] | 0.41 |
| gemini_C0 | B | 0.987 [0.950, 1.025] | 0.86 |
| gemini_C1 | A | 1.004 [1.000, 1.009] | 0.88 |
| gemini_C1 | B | 0.996 [0.979, 1.013] | 0.74 |
| gemini_C2 | A | 0.990 [0.969, 1.003] | 0.91 |
| gemini_C2 | B | 1.010 [0.951, 1.089] | 0.70 |
| gemini_C0rev | A | 0.993 [0.968, 1.009] | 0.41 |
| gemini_C0rev | B | 0.987 [0.948, 1.026] | 0.86 |

## Yes/no questions (labels only where the measured difference exceeds the tie threshold)
| model | question | n | positive rate | accuracy | majority-class acc | AUC | Brier | Brier of base rate |
|---|---|---|---|---|---|---|---|---|
| gemini_C0 | n_o3 | 6 | 0.67 | 0.50 | 0.67 | 0.5 | 0.249 | 0.222 |
| gemini_C0 | n_vec | 45 | 0.93 | 0.87 | 0.93 | 0.913 | 0.112 | 0.062 |
| gemini_C0 | n_il4 | 33 | 0.73 | 0.45 | 0.73 | 0.644 | 0.278 | 0.198 |
| gemini_C0 | n_u4 | 20 | 0.90 | 0.35 | 0.90 | 0.667 | 0.255 | 0.090 |
| gemini_C1 | n_o3 | 6 | 0.67 | 0.50 | 0.67 | 0.625 | 0.268 | 0.222 |
| gemini_C1 | n_vec | 45 | 0.93 | 0.84 | 0.93 | 0.77 | 0.101 | 0.062 |
| gemini_C1 | n_il4 | 33 | 0.73 | 0.52 | 0.73 | 0.648 | 0.225 | 0.198 |
| gemini_C1 | n_u4 | 20 | 0.90 | 0.75 | 0.90 | 0.917 | 0.224 | 0.090 |
| gemini_C2 | n_o3 | 6 | 0.67 | 0.50 | 0.67 | 0.625 | 0.297 | 0.222 |
| gemini_C2 | n_vec | 45 | 0.93 | 0.91 | 0.93 | 0.952 | 0.080 | 0.062 |
| gemini_C2 | n_il4 | 33 | 0.73 | 0.67 | 0.73 | 0.792 | 0.225 | 0.198 |
| gemini_C2 | n_u4 | 20 | 0.90 | 0.35 | 0.90 | 0.361 | 0.311 | 0.090 |
| gemini_C0rev | n_o3 | 6 | 0.67 | 0.50 | 0.67 | 0.5 | 0.249 | 0.222 |
| gemini_C0rev | n_vec | 45 | 0.93 | 0.87 | 0.93 | 0.913 | 0.112 | 0.062 |
| gemini_C0rev | n_il4 | 33 | 0.73 | 0.45 | 0.73 | 0.644 | 0.278 | 0.198 |
| gemini_C0rev | n_u4 | 20 | 0.90 | 0.35 | 0.90 | 0.667 | 0.255 | 0.090 |
| gemma4_e2b_C0 | n_o3 | 6 | 0.67 | 0.67 | 0.67 | 0.5 | 0.250 | 0.222 |
| gemma4_e2b_C0 | n_vec | 45 | 0.93 | 0.93 | 0.93 | 0.5 | 0.250 | 0.062 |
| gemma4_e2b_C0 | n_il4 | 33 | 0.73 | 0.73 | 0.73 | 0.502 | 0.213 | 0.198 |
| gemma4_e2b_C0 | n_u4 | 20 | 0.90 | 0.90 | 0.90 | 0.5 | 0.250 | 0.090 |

## Cost
| model | requests | tokens | mean latency/request (s) | notes |
|---|---|---|---|---|
| gemini_C0 | 66 | 101700 | 0.84 | 6  |
| gemini_C1 | 66 | 200253 | 0.86 | 6  |
| gemini_C2 | 66 | 252648 | 0.80 | 6  |
| gemini_C0rev | 66 | 101700 | 0.77 | 6  |
| gemma4_e2b_C0 | 66 | None | 3.12 |   |

Option-order sensitivity, space A: same top-1 in 1.00 of functions between C0 and reversed option order; mean total-variation distance of probability vectors 0.000

Option-order sensitivity, space B: same top-1 in 1.00 of functions between C0 and reversed option order; mean total-variation distance of probability vectors 0.000

Choice histogram gemini_C0/A: O3:59, O2:5, O2_novec:2

Choice histogram gemini_C0/B: default:27, vec4_il2:9, vec2_il1:7, vec2_il2:6, vec4_il1:5, vec4_il4:4, vec1_il1:4, sc_u8:1, sc_u1:1, vec8_il1:1, vec8_il4:1

Choice histogram gemini_C1/A: O2:51, O3:15

Choice histogram gemini_C1/B: default:34, vec4_il4:17, vec2_il4:9, vec4_il2:1, vec8_il4:1, vec4_il1:1, vec8_il1:1, vec2_il2:1, vec1_il1:1

Choice histogram gemini_C2/A: O2:41, O3:23, O3_noinline:2

Choice histogram gemini_C2/B: default:34, vec8_il4:15, vec4_il4:6, vec2_il1:3, vec8_il1:2, vec4_il1:2, sc_u8:1, vec8_il2:1, vec2_il4:1, sc_u1:1

Choice histogram gemini_C0rev/A: O3:59, O2:5, O2_novec:2

Choice histogram gemini_C0rev/B: default:27, vec4_il2:9, vec2_il1:7, vec2_il2:6, vec4_il1:5, vec4_il4:4, vec1_il1:4, sc_u8:1, sc_u1:1, vec8_il1:1, vec8_il4:1

Choice histogram gemma4_e2b_C0/A: O3_maxbw:66

Choice histogram gemma4_e2b_C0/B: vec4_il4:64, vec8_il4:2
