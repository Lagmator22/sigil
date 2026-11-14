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
| B | oracle, in-sample (optimistic) | 1.057 [1.031, 1.090] | 1.004 [0.875, 1.096] | 11/66 |
| B | oracle, cross-sweep (honest) | 1.054 [1.026, 1.088] | n/a | 11/66 |

Space A in-sample oracle speedup over -O2 distribution: min 1.000, p25 1.000, median 1.003, p75 1.006, p90 1.082, max 45.612

Space B in-sample oracle speedup over -O2 distribution: min 1.000, p25 1.000, median 1.001, p75 1.042, p90 1.197, max 2.018

-O3 vs -O2 over functions: gm speedup of O3 1.052 [0.974, 1.197]; faster by >tau on 4, slower by >tau on 2, same machine code on 26

LLVM default hot-loop choice at -O2 (width, interleave) -> #functions (None = not vectorised/no remark): (None, None):22, (4, 4):17, (2, 4):10, (16, 4):4, (16, 1):3, (4, 1):2, (8, 1):2, (16, 2):2, (8, 4):1, (1, 4):1, (1, 2):1, (2, 1):1

LLVM default hot-loop choice at -O3 (width, interleave) -> #functions (None = not vectorised/no remark): (None, None):23, (4, 4):16, (2, 4):10, (16, 4):4, (16, 1):3, (4, 1):2, (8, 1):2, (16, 2):2, (8, 4):1, (1, 4):1, (1, 2):1, (2, 1):1
Vector pragmas honoured (remark matches requested W/I and code differs from -O2): 497/792. Variants excluded for changing output: {'dot_f32': ['vec2_il1', 'vec2_il2', 'vec2_il4', 'vec4_il1', 'vec4_il2', 'vec4_il4', 'vec8_il1', 'vec8_il2', 'vec8_il4'], 'trisolv_f64': ['vec2_il1', 'vec2_il2', 'vec2_il4', 'vec4_il1', 'vec4_il2', 'vec4_il4', 'vec8_il1', 'vec8_il2', 'vec8_il4']}
LLVM default (-O2/default) is within the tied-best set for A on 59/66 functions, for B on 55/66.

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
| always O2 (default) | 1.000 [1.000, 1.000] | 0.950 [0.836, 1.026] | 0.83 | 5.7% | 0 | 0 | 1.000 | 0 |
| best fixed in hindsight (default; in-sample) | 1.000 [1.000, 1.000] | 0.950 [0.836, 1.028] | 0.83 | 5.7% | 0 | 0 | 1.000 | 0 |
| best fixed, leave-one-out | 1.000 [1.000, 1.000] | 0.950 [0.837, 1.026] | 0.83 | 5.7% | 0 | 0 | 1.000 | 0 |
| uniform random (expected) | 0.681 [0.592, 0.770] | 0.647 [0.531, 0.766] | | | | | | |
| oracle, in-sample (optimistic) | 1.057 [1.031, 1.090] | 1.004 [0.875, 1.096] | | | | | | |
| oracle, cross-sweep (honest) | 1.054 [1.026, 1.088] |  | | | | | | |
| gemini_C0 | 0.938 [0.894, 0.977] | 0.892 [0.780, 0.981] | 0.64 | 12.6% | 10 | 0 | 0.483 | 5 |
| gemini_C1 | 0.997 [0.980, 1.014] | 0.948 [0.829, 1.028] | 0.76 | 6.0% | 2 | 1 | 0.721 | 2 |
| gemini_C2 | 0.963 [0.925, 0.998] | 0.916 [0.795, 1.004] | 0.70 | 9.7% | 9 | 3 | 0.483 | 3 |
| gemini_C0rev | 0.938 [0.895, 0.977] | 0.892 [0.773, 0.980] | 0.64 | 12.6% | 10 | 0 | 0.483 | 5 |
| gemma4_e2b_C0 | 0.871 [0.789, 0.944] | 0.827 [0.705, 0.937] | 0.55 | 21.4% | 19 | 2 | 0.114 | 5 |

Fraction of (honest) oracle headroom captured, log scale (headroom = 1.054x):
- gemini_C0: -121.5% (CI of speedup 0.895-0.977; beats default beyond CI: no)
- gemini_C1: -5.9% (CI of speedup 0.979-1.015; beats default beyond CI: no)
- gemini_C2: -71.6% (CI of speedup 0.925-0.997; beats default beyond CI: no)
- gemini_C0rev: -121.5% (CI of speedup 0.895-0.977; beats default beyond CI: no)
- gemma4_e2b_C0: -264.8% (CI of speedup 0.789-0.940; beats default beyond CI: no)

## Calibration of the choice (P(choice in tied-best set))
| model | space | mean conf | actual top-1 acc | ECE | Brier | AUC(conf->correct) | mean prob mass on tied-best set |
|---|---|---|---|---|---|---|---|
| gemini_C0 | A | 0.298 | 0.924 | 0.627 | 0.461 | 0.6721311475409836 | 0.8416181642833082 |
| gemini_C0 | B | 0.217 | 0.636 | 0.419 | 0.425 | 0.36607142857142855 | 0.5487866634785554 |
| gemini_C1 | A | 0.287 | 0.924 | 0.637 | 0.479 | 0.2819672131147541 | 0.8281936998229456 |
| gemini_C1 | B | 0.316 | 0.758 | 0.442 | 0.396 | 0.4725 | 0.6436617937875214 |
| gemini_C2 | A | 0.337 | 0.909 | 0.572 | 0.415 | 0.4583333333333333 | 0.8309297953529843 |
| gemini_C2 | B | 0.260 | 0.697 | 0.437 | 0.407 | 0.47608695652173916 | 0.6032065018173833 |
| gemini_C0rev | A | 0.298 | 0.924 | 0.627 | 0.461 | 0.6721311475409836 | 0.8416181642833082 |
| gemini_C0rev | B | 0.217 | 0.636 | 0.419 | 0.425 | 0.36607142857142855 | 0.5487866634785554 |

Reliability tables (bin, n, mean confidence, empirical frequency in tied-best set):
- gemini_C0 / A: [0.0,0.2) n=0 p=- freq=-; [0.2,0.4) n=66 p=0.30 freq=0.92; [0.4,0.6) n=0 p=- freq=-; [0.6,0.8) n=0 p=- freq=-; [0.8,1.0) n=0 p=- freq=-
- gemini_C0 / B: [0.0,0.2) n=28 p=0.17 freq=0.71; [0.2,0.4) n=38 p=0.26 freq=0.58; [0.4,0.6) n=0 p=- freq=-; [0.6,0.8) n=0 p=- freq=-; [0.8,1.0) n=0 p=- freq=-
- gemini_C1 / A: [0.0,0.2) n=0 p=- freq=-; [0.2,0.4) n=65 p=0.29 freq=0.92; [0.4,0.6) n=1 p=0.41 freq=1.00; [0.6,0.8) n=0 p=- freq=-; [0.8,1.0) n=0 p=- freq=-
- gemini_C1 / B: [0.0,0.2) n=9 p=0.16 freq=0.78; [0.2,0.4) n=42 p=0.28 freq=0.76; [0.4,0.6) n=15 p=0.50 freq=0.73; [0.6,0.8) n=0 p=- freq=-; [0.8,1.0) n=0 p=- freq=-
- gemini_C2 / A: [0.0,0.2) n=0 p=- freq=-; [0.2,0.4) n=56 p=0.32 freq=0.91; [0.4,0.6) n=10 p=0.43 freq=0.90; [0.6,0.8) n=0 p=- freq=-; [0.8,1.0) n=0 p=- freq=-
- gemini_C2 / B: [0.0,0.2) n=13 p=0.18 freq=0.69; [0.2,0.4) n=51 p=0.27 freq=0.69; [0.4,0.6) n=2 p=0.46 freq=1.00; [0.6,0.8) n=0 p=- freq=-; [0.8,1.0) n=0 p=- freq=-

## Confidence thresholding (fall back to default below threshold; threshold chosen leave-one-out)
| model | space | gm vs -O2 [95% CI] | fraction falling back |
|---|---|---|---|
| gemini_C0 | A | 0.993 [0.968, 1.009] | 0.41 |
| gemini_C0 | B | 1.000 [1.000, 1.000] | 1.00 |
| gemini_C1 | A | 1.004 [1.000, 1.009] | 0.88 |
| gemini_C1 | B | 0.991 [0.977, 1.000] | 0.91 |
| gemini_C2 | A | 0.990 [0.969, 1.003] | 0.91 |
| gemini_C2 | B | 1.000 [1.000, 1.000] | 1.00 |
| gemini_C0rev | A | 0.993 [0.968, 1.009] | 0.41 |
| gemini_C0rev | B | 1.000 [1.000, 1.000] | 1.00 |

## Yes/no questions (labels only where the measured difference exceeds the tie threshold)
| model | question | n | positive rate | accuracy | majority-class acc | AUC | Brier | Brier of base rate |
|---|---|---|---|---|---|---|---|---|
| gemini_C0 | n_o3 | 6 | 0.67 | 0.50 | 0.67 | 0.5 | 0.249 | 0.222 |
| gemini_C0 | n_vec | 45 | 0.93 | 0.87 | 0.93 | 0.913 | 0.112 | 0.062 |
| gemini_C0 | n_il4 | 30 | 0.73 | 0.47 | 0.73 | 0.71 | 0.272 | 0.196 |
| gemini_C0 | n_u4 | 20 | 0.90 | 0.35 | 0.90 | 0.667 | 0.255 | 0.090 |
| gemini_C1 | n_o3 | 6 | 0.67 | 0.50 | 0.67 | 0.625 | 0.268 | 0.222 |
| gemini_C1 | n_vec | 45 | 0.93 | 0.84 | 0.93 | 0.77 | 0.101 | 0.062 |
| gemini_C1 | n_il4 | 30 | 0.73 | 0.53 | 0.73 | 0.648 | 0.221 | 0.196 |
| gemini_C1 | n_u4 | 20 | 0.90 | 0.75 | 0.90 | 0.917 | 0.224 | 0.090 |
| gemini_C2 | n_o3 | 6 | 0.67 | 0.50 | 0.67 | 0.625 | 0.297 | 0.222 |
| gemini_C2 | n_vec | 45 | 0.93 | 0.91 | 0.93 | 0.952 | 0.080 | 0.062 |
| gemini_C2 | n_il4 | 30 | 0.73 | 0.67 | 0.73 | 0.773 | 0.225 | 0.196 |
| gemini_C2 | n_u4 | 20 | 0.90 | 0.35 | 0.90 | 0.361 | 0.311 | 0.090 |
| gemini_C0rev | n_o3 | 6 | 0.67 | 0.50 | 0.67 | 0.5 | 0.249 | 0.222 |
| gemini_C0rev | n_vec | 45 | 0.93 | 0.87 | 0.93 | 0.913 | 0.112 | 0.062 |
| gemini_C0rev | n_il4 | 30 | 0.73 | 0.47 | 0.73 | 0.71 | 0.272 | 0.196 |
| gemini_C0rev | n_u4 | 20 | 0.90 | 0.35 | 0.90 | 0.667 | 0.255 | 0.090 |
| gemma4_e2b_C0 | n_o3 | 6 | 0.67 | 0.67 | 0.67 | 0.5 | 0.250 | 0.222 |
| gemma4_e2b_C0 | n_vec | 45 | 0.93 | 0.93 | 0.93 | 0.5 | 0.250 | 0.062 |
| gemma4_e2b_C0 | n_il4 | 30 | 0.73 | 0.73 | 0.73 | 0.506 | 0.212 | 0.196 |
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
