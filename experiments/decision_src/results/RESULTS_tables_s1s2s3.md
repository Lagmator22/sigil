## Noise floor
- sweeps used: ['s1', 's2', 's3'] (rounds: 11, 3, 11)
- identical binary vs itself (O2 vs O2dup, O3 vs O3dup, per sweep, n=396): std of log-ratio 0.0551, median |.| 0.0050, max |.| 0.5510
- run-to-run (same variant, sweep 1 vs 2, n=1716): std 0.0345, median |.| 0.0152, max |.| 0.4764
- tie threshold used everywhere: 2 x max(std_same, std_r2r) = 0.1103 in log units = 11.66%

## Oracle headroom (per-function best of valid variants)
| space | oracle | gm vs -O2 [95% CI] | gm vs -O3 [95% CI] | #functions with best > O2 by more than the tie threshold |
|---|---|---|---|---|
| A | oracle, in-sample (optimistic) | 1.093 [1.014, 1.239] | 1.038 [1.010, 1.075] | 5/66 |
| A | oracle, cross-sweep (honest) | 1.086 [1.007, 1.236] | n/a | 5/66 |
| B | oracle, in-sample (optimistic) | 1.123 [1.052, 1.225] | 1.066 [0.910, 1.212] | 11/66 |
| B | oracle, cross-sweep (honest) | 1.119 [1.048, 1.225] | n/a | 11/66 |

Space A in-sample oracle speedup over -O2 distribution: min 1.000, p25 1.000, median 1.002, p75 1.016, p90 1.070, max 45.574

Space B in-sample oracle speedup over -O2 distribution: min 1.000, p25 1.000, median 1.003, p75 1.070, p90 1.348, max 8.227

-O3 vs -O2 over functions: gm speedup of O3 1.053 [0.977, 1.198]; faster by >tau on 2, slower by >tau on 1, same machine code on 26

LLVM default hot-loop choice at -O2 (width, interleave) -> #functions (None = not vectorised/no remark): (None, None):22, (4, 4):17, (2, 4):10, (16, 4):4, (16, 1):3, (4, 1):2, (8, 1):2, (16, 2):2, (8, 4):1, (1, 4):1, (1, 2):1, (2, 1):1

LLVM default hot-loop choice at -O3 (width, interleave) -> #functions (None = not vectorised/no remark): (None, None):23, (4, 4):16, (2, 4):10, (16, 4):4, (16, 1):3, (4, 1):2, (8, 1):2, (16, 2):2, (8, 4):1, (1, 4):1, (1, 2):1, (2, 1):1
Vector pragmas honoured (remark matches requested W/I and code differs from -O2): 497/792. Variants excluded for changing output: {'dot_f32': ['vec2_il1', 'vec2_il2', 'vec2_il4', 'vec4_il1', 'vec4_il2', 'vec4_il4', 'vec8_il1', 'vec8_il2', 'vec8_il4'], 'trisolv_f64': ['vec2_il1', 'vec2_il2', 'vec2_il4', 'vec4_il1', 'vec4_il2', 'vec4_il4', 'vec8_il1', 'vec8_il2', 'vec8_il4']}
LLVM default (-O2/default) is within the tied-best set for A on 61/66 functions, for B on 55/66.

## Space A: policies (geomean speedup, 95% bootstrap CI over 66 functions; >1 = faster)
| policy | vs -O2 | vs -O3 | top-1 in tied-best | mean regret vs best | #slower than O2 (>tau) | #faster (>tau) | worst vs O2 | invalid picks |
|---|---|---|---|---|---|---|---|---|
| always O2 (default) | 1.000 [1.000, 1.000] | 0.949 [0.835, 1.024] | 0.92 | 9.3% | 0 | 0 | 1.000 | 0 |
| always O3 | 1.053 [0.975, 1.197] | 1.000 [1.000, 1.000] | 0.94 | 3.8% | 1 | 2 | 0.508 | 0 |
| best fixed in hindsight (O3_noinline; in-sample) | 1.055 [0.978, 1.199] | 1.002 [0.997, 1.008] | 0.94 | 3.6% | 1 | 3 | 0.519 | 0 |
| best fixed, leave-one-out | 0.994 [0.972, 1.010] | 0.944 [0.839, 1.003] | 0.92 | 10.0% | 1 | 1 | 0.519 | 0 |
| uniform random (expected) | 0.747 [0.689, 0.816] | 0.709 [0.641, 0.770] | | | | | | |
| oracle, in-sample (optimistic) | 1.093 [1.014, 1.239] | 1.038 [1.010, 1.075] | | | | | | |
| oracle, cross-sweep (honest) | 1.086 [1.007, 1.236] |  | | | | | | |
| gemini_C0 | 1.053 [0.977, 1.197] | 1.000 [1.000, 1.000] | 0.94 | 3.8% | 1 | 2 | 0.508 | 0 |
| gemini_C1 | 1.004 [1.000, 1.009] | 0.953 [0.839, 1.028] | 0.94 | 8.9% | 0 | 1 | 0.994 | 0 |
| gemini_C2 | 1.051 [0.974, 1.193] | 0.998 [0.995, 1.000] | 0.94 | 4.0% | 1 | 2 | 0.508 | 0 |
| gemini_C0rev | 1.053 [0.979, 1.196] | 1.000 [1.000, 1.000] | 0.94 | 3.8% | 1 | 2 | 0.508 | 0 |
| gemma4_e2b_C0 | 1.053 [0.977, 1.195] | 1.000 [1.000, 1.000] | 0.94 | 3.8% | 1 | 2 | 0.508 | 0 |

Fraction of (honest) oracle headroom captured, log scale (headroom = 1.086x):
- gemini_C0: 62.8% (CI of speedup 0.975-1.195; beats default beyond CI: no)
- gemini_C1: 4.5% (CI of speedup 1.000-1.009; beats default beyond CI: no)
- gemini_C2: 60.0% (CI of speedup 0.977-1.194; beats default beyond CI: no)
- gemini_C0rev: 62.8% (CI of speedup 0.975-1.196; beats default beyond CI: no)
- gemma4_e2b_C0: 62.8% (CI of speedup 0.975-1.195; beats default beyond CI: no)

## Space B: policies (geomean speedup, 95% bootstrap CI over 66 functions; >1 = faster)
| policy | vs -O2 | vs -O3 | top-1 in tied-best | mean regret vs best | #slower than O2 (>tau) | #faster (>tau) | worst vs O2 | invalid picks |
|---|---|---|---|---|---|---|---|---|
| always O2 (default) | 1.000 [1.000, 1.000] | 0.949 [0.835, 1.025] | 0.83 | 12.3% | 0 | 0 | 1.000 | 0 |
| best fixed in hindsight (vec8_il4; in-sample) | 1.007 [0.932, 1.114] | 0.956 [0.819, 1.085] | 0.70 | 11.5% | 15 | 8 | 0.482 | 2 |
| best fixed, leave-one-out | 0.937 [0.879, 0.988] | 0.889 [0.768, 0.988] | 0.65 | 19.9% | 16 | 6 | 0.247 | 2 |
| uniform random (expected) | 0.701 [0.606, 0.801] | 0.665 [0.543, 0.790] | | | | | | |
| oracle, in-sample (optimistic) | 1.123 [1.052, 1.225] | 1.066 [0.910, 1.212] | | | | | | |
| oracle, cross-sweep (honest) | 1.119 [1.048, 1.225] |  | | | | | | |
| gemini_C0 | 0.975 [0.914, 1.045] | 0.926 [0.805, 1.037] | 0.70 | 15.1% | 9 | 3 | 0.482 | 2 |
| gemini_C1 | 1.028 [0.983, 1.108] | 0.976 [0.838, 1.093] | 0.79 | 9.2% | 2 | 2 | 0.719 | 1 |
| gemini_C2 | 1.018 [0.946, 1.116] | 0.966 [0.831, 1.098] | 0.76 | 10.3% | 9 | 5 | 0.482 | 1 |
| gemini_C0rev | 0.975 [0.915, 1.043] | 0.926 [0.795, 1.038] | 0.70 | 15.1% | 9 | 3 | 0.482 | 2 |
| gemma4_e2b_C0 | 0.922 [0.818, 1.042] | 0.875 [0.733, 1.021] | 0.59 | 21.8% | 17 | 5 | 0.115 | 2 |

Fraction of (honest) oracle headroom captured, log scale (headroom = 1.119x):
- gemini_C0: -22.1% (CI of speedup 0.914-1.045; beats default beyond CI: no)
- gemini_C1: 24.5% (CI of speedup 0.983-1.110; beats default beyond CI: no)
- gemini_C2: 15.4% (CI of speedup 0.947-1.119; beats default beyond CI: no)
- gemini_C0rev: -22.1% (CI of speedup 0.915-1.046; beats default beyond CI: no)
- gemma4_e2b_C0: -71.9% (CI of speedup 0.818-1.039; beats default beyond CI: no)

## Calibration of the choice (P(choice in tied-best set))
| model | space | mean conf | actual top-1 acc | ECE | Brier | AUC(conf->correct) | mean prob mass on tied-best set |
|---|---|---|---|---|---|---|---|
| gemini_C0 | A | 0.298 | 0.939 | 0.642 | 0.466 | 0.7903225806451613 | 0.858685313008062 |
| gemini_C0 | B | 0.217 | 0.697 | 0.480 | 0.454 | 0.4315217391304348 | 0.5850283918057717 |
| gemini_C1 | A | 0.287 | 0.939 | 0.652 | 0.485 | 0.3024193548387097 | 0.8461492789344247 |
| gemini_C1 | B | 0.316 | 0.788 | 0.472 | 0.407 | 0.4739010989010989 | 0.6786201596145957 |
| gemini_C2 | A | 0.337 | 0.939 | 0.603 | 0.425 | 0.42338709677419356 | 0.8496261069919001 |
| gemini_C2 | B | 0.260 | 0.758 | 0.498 | 0.434 | 0.5225 | 0.6464478279088822 |
| gemini_C0rev | A | 0.298 | 0.939 | 0.642 | 0.466 | 0.7903225806451613 | 0.858685313008062 |
| gemini_C0rev | B | 0.217 | 0.697 | 0.480 | 0.454 | 0.4315217391304348 | 0.5850283918057717 |

Reliability tables (bin, n, mean confidence, empirical frequency in tied-best set):
- gemini_C0 / A: [0.0,0.2) n=0 p=- freq=-; [0.2,0.4) n=66 p=0.30 freq=0.94; [0.4,0.6) n=0 p=- freq=-; [0.6,0.8) n=0 p=- freq=-; [0.8,1.0) n=0 p=- freq=-
- gemini_C0 / B: [0.0,0.2) n=28 p=0.17 freq=0.71; [0.2,0.4) n=38 p=0.26 freq=0.68; [0.4,0.6) n=0 p=- freq=-; [0.6,0.8) n=0 p=- freq=-; [0.8,1.0) n=0 p=- freq=-
- gemini_C1 / A: [0.0,0.2) n=0 p=- freq=-; [0.2,0.4) n=65 p=0.29 freq=0.94; [0.4,0.6) n=1 p=0.41 freq=1.00; [0.6,0.8) n=0 p=- freq=-; [0.8,1.0) n=0 p=- freq=-
- gemini_C1 / B: [0.0,0.2) n=9 p=0.16 freq=0.89; [0.2,0.4) n=42 p=0.28 freq=0.76; [0.4,0.6) n=15 p=0.50 freq=0.80; [0.6,0.8) n=0 p=- freq=-; [0.8,1.0) n=0 p=- freq=-
- gemini_C2 / A: [0.0,0.2) n=0 p=- freq=-; [0.2,0.4) n=56 p=0.32 freq=0.95; [0.4,0.6) n=10 p=0.43 freq=0.90; [0.6,0.8) n=0 p=- freq=-; [0.8,1.0) n=0 p=- freq=-
- gemini_C2 / B: [0.0,0.2) n=13 p=0.18 freq=0.69; [0.2,0.4) n=51 p=0.27 freq=0.76; [0.4,0.6) n=2 p=0.46 freq=1.00; [0.6,0.8) n=0 p=- freq=-; [0.8,1.0) n=0 p=- freq=-

## Confidence thresholding (fall back to default below threshold; threshold chosen leave-one-out)
| model | space | gm vs -O2 [95% CI] | fraction falling back |
|---|---|---|---|
| gemini_C0 | A | 0.994 [0.970, 1.009] | 0.41 |
| gemini_C0 | B | 0.987 [0.950, 1.025] | 0.86 |
| gemini_C1 | A | 1.003 [1.000, 1.009] | 0.88 |
| gemini_C1 | B | 0.995 [0.978, 1.013] | 0.74 |
| gemini_C2 | A | 0.991 [0.970, 1.003] | 0.91 |
| gemini_C2 | B | 1.010 [0.952, 1.090] | 0.70 |
| gemini_C0rev | A | 0.994 [0.971, 1.009] | 0.41 |
| gemini_C0rev | B | 0.987 [0.948, 1.027] | 0.86 |

## Yes/no questions (labels only where the measured difference exceeds the tie threshold)
| model | question | n | positive rate | accuracy | majority-class acc | AUC | Brier | Brier of base rate |
|---|---|---|---|---|---|---|---|---|
| gemini_C0 | n_o3 | 3 | 0.67 | 0.33 | 0.67 | 0.5 | 0.254 | 0.222 |
| gemini_C0 | n_vec | 45 | 0.93 | 0.87 | 0.93 | 0.913 | 0.112 | 0.062 |
| gemini_C0 | n_il4 | 28 | 0.82 | 0.39 | 0.82 | 0.583 | 0.293 | 0.147 |
| gemini_C0 | n_u4 | 17 | 0.88 | 0.29 | 0.88 | 0.633 | 0.258 | 0.104 |
| gemini_C1 | n_o3 | 3 | 0.67 | 0.67 | 0.67 | 0.5 | 0.250 | 0.222 |
| gemini_C1 | n_vec | 45 | 0.93 | 0.84 | 0.93 | 0.77 | 0.101 | 0.062 |
| gemini_C1 | n_il4 | 28 | 0.82 | 0.54 | 0.82 | 0.678 | 0.219 | 0.147 |
| gemini_C1 | n_u4 | 17 | 0.88 | 0.76 | 0.88 | 0.9 | 0.228 | 0.104 |
| gemini_C2 | n_o3 | 3 | 0.67 | 0.33 | 0.67 | 0.5 | 0.262 | 0.222 |
| gemini_C2 | n_vec | 45 | 0.93 | 0.91 | 0.93 | 0.952 | 0.080 | 0.062 |
| gemini_C2 | n_il4 | 28 | 0.82 | 0.64 | 0.82 | 0.765 | 0.230 | 0.147 |
| gemini_C2 | n_u4 | 17 | 0.88 | 0.35 | 0.88 | 0.367 | 0.309 | 0.104 |
| gemini_C0rev | n_o3 | 3 | 0.67 | 0.33 | 0.67 | 0.5 | 0.254 | 0.222 |
| gemini_C0rev | n_vec | 45 | 0.93 | 0.87 | 0.93 | 0.913 | 0.112 | 0.062 |
| gemini_C0rev | n_il4 | 28 | 0.82 | 0.39 | 0.82 | 0.583 | 0.293 | 0.147 |
| gemini_C0rev | n_u4 | 17 | 0.88 | 0.29 | 0.88 | 0.633 | 0.258 | 0.104 |
| gemma4_e2b_C0 | n_o3 | 3 | 0.67 | 0.67 | 0.67 | 0.5 | 0.250 | 0.222 |
| gemma4_e2b_C0 | n_vec | 45 | 0.93 | 0.93 | 0.93 | 0.5 | 0.250 | 0.062 |
| gemma4_e2b_C0 | n_il4 | 28 | 0.82 | 0.82 | 0.82 | 0.391 | 0.195 | 0.147 |
| gemma4_e2b_C0 | n_u4 | 17 | 0.88 | 0.88 | 0.88 | 0.5 | 0.250 | 0.104 |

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
