## Noise floor
- sweeps used: ['s1', 's2'] (rounds: 11, 3)
- identical binary vs itself (O2 vs O2dup, O3 vs O3dup, per sweep, n=264): std of log-ratio 0.0365, median |.| 0.0042, max |.| 0.3161
- run-to-run (same variant, sweep 1 vs 2, n=1716): std 0.0345, median |.| 0.0152, max |.| 0.4764
- tie threshold used everywhere: 2 x max(std_same, std_r2r) = 0.0729 in log units = 7.56%

## Oracle headroom (per-function best of valid variants)
| space | oracle | gm vs -O2 [95% CI] | gm vs -O3 [95% CI] | #functions with best > O2 by more than the tie threshold |
|---|---|---|---|---|
| A | oracle, in-sample (optimistic) | 1.032 [1.010, 1.061] | 1.039 [1.012, 1.076] | 6/65 |
| A | oracle, cross-sweep (honest) | 1.025 [1.003, 1.054] | n/a | 5/65 |
| B | oracle, in-sample (optimistic) | 1.123 [1.049, 1.230] | 1.131 [1.053, 1.235] | 13/65 |
| B | oracle, cross-sweep (honest) | 1.120 [1.046, 1.227] | n/a | 13/65 |

Space A in-sample oracle speedup over -O2 distribution: min 1.000, p25 1.000, median 1.002, p75 1.006, p90 1.062, max 1.786

Space B in-sample oracle speedup over -O2 distribution: min 1.000, p25 1.000, median 1.003, p75 1.052, p90 1.364, max 8.213

-O3 vs -O2 over functions: gm speedup of O3 0.993 [0.968, 1.009]; faster by >tau on 3, slower by >tau on 2, same machine code on 26

LLVM default hot-loop choice at -O2 (width, interleave) -> #functions (None = not vectorised/no remark): (None, None):22, (4, 4):16, (2, 4):10, (16, 4):4, (16, 1):3, (4, 1):2, (8, 1):2, (16, 2):2, (8, 4):1, (1, 4):1, (1, 2):1, (2, 1):1

LLVM default hot-loop choice at -O3 (width, interleave) -> #functions (None = not vectorised/no remark): (None, None):22, (4, 4):16, (2, 4):10, (16, 4):4, (16, 1):3, (4, 1):2, (8, 1):2, (16, 2):2, (8, 4):1, (1, 4):1, (1, 2):1, (2, 1):1
Vector pragmas honoured (remark matches requested W/I and code differs from -O2): 487/780. Variants excluded for changing output: {'dot_f32': ['vec2_il1', 'vec2_il2', 'vec2_il4', 'vec4_il1', 'vec4_il2', 'vec4_il4', 'vec8_il1', 'vec8_il2', 'vec8_il4'], 'trisolv_f64': ['vec2_il1', 'vec2_il2', 'vec2_il4', 'vec4_il1', 'vec4_il2', 'vec4_il4', 'vec8_il1', 'vec8_il2', 'vec8_il4']}
LLVM default (-O2/default) is within the tied-best set for A on 59/65 functions, for B on 52/65.

## Space A: policies (geomean speedup, 95% bootstrap CI over 65 functions; >1 = faster)
| policy | vs -O2 | vs -O3 | top-1 in tied-best | mean regret vs best | #slower than O2 (>tau) | #faster (>tau) | worst vs O2 | invalid picks |
|---|---|---|---|---|---|---|---|---|
| always O2 (default) | 1.000 [1.000, 1.000] | 1.007 [0.991, 1.033] | 0.91 | 3.2% | 0 | 0 | 1.000 | 0 |
| always O3 | 0.993 [0.969, 1.009] | 1.000 [1.000, 1.000] | 0.92 | 3.9% | 2 | 3 | 0.506 | 0 |
| best fixed in hindsight (O2; in-sample) | 1.000 [1.000, 1.000] | 1.007 [0.991, 1.032] | 0.91 | 3.2% | 0 | 0 | 1.000 | 0 |
| best fixed, leave-one-out | 0.990 [0.970, 1.000] | 0.997 [0.990, 1.004] | 0.89 | 4.2% | 1 | 0 | 0.521 | 0 |
| uniform random (expected) | 0.726 [0.677, 0.778] | 0.732 [0.681, 0.782] | | | | | | |
| oracle, in-sample (optimistic) | 1.032 [1.010, 1.061] | 1.039 [1.012, 1.076] | | | | | | |
| oracle, cross-sweep (honest) | 1.025 [1.003, 1.054] |  | | | | | | |
| gemini_C0 | 0.993 [0.969, 1.009] | 1.000 [1.000, 1.000] | 0.92 | 3.9% | 2 | 3 | 0.506 | 0 |
| gemini_C1 | 1.004 [1.000, 1.010] | 1.011 [0.997, 1.036] | 0.94 | 2.8% | 0 | 2 | 0.993 | 0 |
| gemini_C2 | 0.991 [0.967, 1.007] | 0.998 [0.995, 1.001] | 0.91 | 4.1% | 2 | 2 | 0.506 | 0 |
| gemini_C0rev | 0.993 [0.968, 1.009] | 1.000 [1.000, 1.000] | 0.92 | 3.9% | 2 | 3 | 0.506 | 0 |
| gemma4_e2b_C0 | 0.993 [0.968, 1.009] | 1.000 [1.000, 1.000] | 0.92 | 3.9% | 2 | 3 | 0.506 | 0 |

Fraction of (honest) oracle headroom captured, log scale (headroom = 1.025x):
- gemini_C0: -28.9% (CI of speedup 0.969-1.009; beats default beyond CI: no)
- gemini_C1: 16.1% (CI of speedup 1.000-1.010; beats default beyond CI: YES)
- gemini_C2: -34.9% (CI of speedup 0.968-1.007; beats default beyond CI: no)
- gemini_C0rev: -28.9% (CI of speedup 0.969-1.009; beats default beyond CI: no)
- gemma4_e2b_C0: -28.9% (CI of speedup 0.968-1.009; beats default beyond CI: no)

## Space B: policies (geomean speedup, 95% bootstrap CI over 65 functions; >1 = faster)
| policy | vs -O2 | vs -O3 | top-1 in tied-best | mean regret vs best | #slower than O2 (>tau) | #faster (>tau) | worst vs O2 | invalid picks |
|---|---|---|---|---|---|---|---|---|
| always O2 (default) | 1.000 [1.000, 1.000] | 1.007 [0.991, 1.032] | 0.80 | 12.3% | 0 | 0 | 1.000 | 0 |
| best fixed in hindsight (vec8_il4; in-sample) | 1.006 [0.930, 1.104] | 1.013 [0.933, 1.118] | 0.65 | 11.6% | 18 | 9 | 0.483 | 2 |
| best fixed, leave-one-out | 0.934 [0.878, 0.987] | 0.941 [0.879, 1.001] | 0.62 | 20.2% | 19 | 7 | 0.246 | 2 |
| uniform random (expected) | 0.705 [0.611, 0.806] | 0.710 [0.613, 0.810] | | | | | | |
| oracle, in-sample (optimistic) | 1.123 [1.049, 1.230] | 1.131 [1.053, 1.235] | | | | | | |
| oracle, cross-sweep (honest) | 1.120 [1.046, 1.227] |  | | | | | | |
| gemini_C0 | 0.974 [0.915, 1.043] | 0.981 [0.918, 1.054] | 0.65 | 15.3% | 10 | 3 | 0.483 | 2 |
| gemini_C1 | 1.029 [0.984, 1.115] | 1.037 [0.983, 1.118] | 0.75 | 9.1% | 2 | 2 | 0.721 | 1 |
| gemini_C2 | 1.017 [0.940, 1.123] | 1.024 [0.947, 1.134] | 0.72 | 10.4% | 9 | 5 | 0.483 | 1 |
| gemini_C0rev | 0.974 [0.915, 1.046] | 0.981 [0.914, 1.058] | 0.65 | 15.3% | 10 | 3 | 0.483 | 2 |
| gemma4_e2b_C0 | 0.920 [0.814, 1.039] | 0.927 [0.819, 1.052] | 0.57 | 22.0% | 19 | 5 | 0.114 | 2 |

Fraction of (honest) oracle headroom captured, log scale (headroom = 1.120x):
- gemini_C0: -23.0% (CI of speedup 0.911-1.047; beats default beyond CI: no)
- gemini_C1: 25.3% (CI of speedup 0.984-1.110; beats default beyond CI: no)
- gemini_C2: 14.9% (CI of speedup 0.944-1.121; beats default beyond CI: no)
- gemini_C0rev: -23.0% (CI of speedup 0.913-1.048; beats default beyond CI: no)
- gemma4_e2b_C0: -73.4% (CI of speedup 0.818-1.043; beats default beyond CI: no)

## Calibration of the choice (P(choice in tied-best set))
| model | space | mean conf | actual top-1 acc | ECE | Brier | AUC(conf->correct) | mean prob mass on tied-best set |
|---|---|---|---|---|---|---|---|
| gemini_C0 | A | 0.299 | 0.923 | 0.625 | 0.459 | 0.68 | 0.8448356327030304 |
| gemini_C0 | B | 0.218 | 0.646 | 0.428 | 0.427 | 0.39855072463768115 | 0.5604923508955033 |
| gemini_C1 | A | 0.287 | 0.938 | 0.652 | 0.485 | 0.3237704918032787 | 0.8328546595664973 |
| gemini_C1 | B | 0.317 | 0.754 | 0.437 | 0.392 | 0.48596938775510207 | 0.650681558732731 |
| gemini_C2 | A | 0.337 | 0.908 | 0.571 | 0.415 | 0.4576271186440678 | 0.8340075032886956 |
| gemini_C2 | B | 0.260 | 0.723 | 0.463 | 0.419 | 0.48108747044917255 | 0.6217718610066151 |
| gemini_C0rev | A | 0.299 | 0.923 | 0.625 | 0.459 | 0.68 | 0.8448356327030304 |
| gemini_C0rev | B | 0.218 | 0.646 | 0.428 | 0.427 | 0.39855072463768115 | 0.5604923508955033 |

Reliability tables (bin, n, mean confidence, empirical frequency in tied-best set):
- gemini_C0 / A: [0.0,0.2) n=0 p=- freq=-; [0.2,0.4) n=65 p=0.30 freq=0.92; [0.4,0.6) n=0 p=- freq=-; [0.6,0.8) n=0 p=- freq=-; [0.8,1.0) n=0 p=- freq=-
- gemini_C0 / B: [0.0,0.2) n=27 p=0.17 freq=0.70; [0.2,0.4) n=38 p=0.26 freq=0.61; [0.4,0.6) n=0 p=- freq=-; [0.6,0.8) n=0 p=- freq=-; [0.8,1.0) n=0 p=- freq=-
- gemini_C1 / A: [0.0,0.2) n=0 p=- freq=-; [0.2,0.4) n=64 p=0.28 freq=0.94; [0.4,0.6) n=1 p=0.41 freq=1.00; [0.6,0.8) n=0 p=- freq=-; [0.8,1.0) n=0 p=- freq=-
- gemini_C1 / B: [0.0,0.2) n=9 p=0.16 freq=0.78; [0.2,0.4) n=41 p=0.28 freq=0.76; [0.4,0.6) n=15 p=0.50 freq=0.73; [0.6,0.8) n=0 p=- freq=-; [0.8,1.0) n=0 p=- freq=-
- gemini_C2 / A: [0.0,0.2) n=0 p=- freq=-; [0.2,0.4) n=55 p=0.32 freq=0.91; [0.4,0.6) n=10 p=0.43 freq=0.90; [0.6,0.8) n=0 p=- freq=-; [0.8,1.0) n=0 p=- freq=-
- gemini_C2 / B: [0.0,0.2) n=13 p=0.18 freq=0.69; [0.2,0.4) n=50 p=0.27 freq=0.72; [0.4,0.6) n=2 p=0.46 freq=1.00; [0.6,0.8) n=0 p=- freq=-; [0.8,1.0) n=0 p=- freq=-

## Confidence thresholding (fall back to default below threshold; threshold chosen leave-one-out)
| model | space | gm vs -O2 [95% CI] | fraction falling back |
|---|---|---|---|
| gemini_C0 | A | 1.001 [0.995, 1.008] | 0.72 |
| gemini_C0 | B | 0.986 [0.946, 1.026] | 0.86 |
| gemini_C1 | A | 1.004 [1.000, 1.010] | 0.88 |
| gemini_C1 | B | 0.996 [0.978, 1.013] | 0.74 |
| gemini_C2 | A | 0.990 [0.969, 1.003] | 0.95 |
| gemini_C2 | B | 1.010 [0.949, 1.090] | 0.69 |
| gemini_C0rev | A | 1.001 [0.995, 1.008] | 0.72 |
| gemini_C0rev | B | 0.986 [0.948, 1.023] | 0.86 |

## Yes/no questions (labels only where the measured difference exceeds the tie threshold)
| model | question | n | positive rate | accuracy | majority-class acc | AUC | Brier | Brier of base rate |
|---|---|---|---|---|---|---|---|---|
| gemini_C0 | n_o3 | 5 | 0.60 | 0.60 | 0.60 | 0.667 | 0.237 | 0.240 |
| gemini_C0 | n_vec | 44 | 0.93 | 0.89 | 0.93 | 0.919 | 0.109 | 0.064 |
| gemini_C0 | n_il4 | 33 | 0.73 | 0.45 | 0.73 | 0.644 | 0.278 | 0.198 |
| gemini_C0 | n_u4 | 19 | 0.89 | 0.37 | 0.89 | 0.676 | 0.253 | 0.094 |
| gemini_C1 | n_o3 | 5 | 0.60 | 0.60 | 0.60 | 0.833 | 0.231 | 0.240 |
| gemini_C1 | n_vec | 44 | 0.93 | 0.84 | 0.93 | 0.772 | 0.102 | 0.064 |
| gemini_C1 | n_il4 | 33 | 0.73 | 0.52 | 0.73 | 0.648 | 0.225 | 0.198 |
| gemini_C1 | n_u4 | 19 | 0.89 | 0.79 | 0.89 | 0.912 | 0.223 | 0.094 |
| gemini_C2 | n_o3 | 5 | 0.60 | 0.60 | 0.60 | 0.5 | 0.307 | 0.240 |
| gemini_C2 | n_vec | 44 | 0.93 | 0.93 | 0.93 | 0.967 | 0.075 | 0.064 |
| gemini_C2 | n_il4 | 33 | 0.73 | 0.67 | 0.73 | 0.792 | 0.225 | 0.198 |
| gemini_C2 | n_u4 | 19 | 0.89 | 0.32 | 0.89 | 0.324 | 0.315 | 0.094 |
| gemini_C0rev | n_o3 | 5 | 0.60 | 0.60 | 0.60 | 0.667 | 0.237 | 0.240 |
| gemini_C0rev | n_vec | 44 | 0.93 | 0.89 | 0.93 | 0.919 | 0.109 | 0.064 |
| gemini_C0rev | n_il4 | 33 | 0.73 | 0.45 | 0.73 | 0.644 | 0.278 | 0.198 |
| gemini_C0rev | n_u4 | 19 | 0.89 | 0.37 | 0.89 | 0.676 | 0.253 | 0.094 |
| gemma4_e2b_C0 | n_o3 | 5 | 0.60 | 0.60 | 0.60 | 0.5 | 0.250 | 0.240 |
| gemma4_e2b_C0 | n_vec | 44 | 0.93 | 0.93 | 0.93 | 0.5 | 0.250 | 0.064 |
| gemma4_e2b_C0 | n_il4 | 33 | 0.73 | 0.73 | 0.73 | 0.502 | 0.213 | 0.198 |
| gemma4_e2b_C0 | n_u4 | 19 | 0.89 | 0.89 | 0.89 | 0.5 | 0.250 | 0.094 |

## Cost
| model | requests | tokens | mean latency/request (s) | notes |
|---|---|---|---|---|
| gemini_C0 | 65 | 100166 | 0.83 | 6  |
| gemini_C1 | 65 | 197330 | 0.85 | 6  |
| gemini_C2 | 65 | 249090 | 0.79 | 6  |
| gemini_C0rev | 65 | 100166 | 0.77 | 6  |
| gemma4_e2b_C0 | 65 | None | 3.11 |   |

Option-order sensitivity, space A: same top-1 in 1.00 of functions between C0 and reversed option order; mean total-variation distance of probability vectors 0.000

Option-order sensitivity, space B: same top-1 in 1.00 of functions between C0 and reversed option order; mean total-variation distance of probability vectors 0.000

Choice histogram gemini_C0/A: O3:58, O2:5, O2_novec:2

Choice histogram gemini_C0/B: default:26, vec4_il2:9, vec2_il1:7, vec2_il2:6, vec4_il1:5, vec4_il4:4, vec1_il1:4, sc_u8:1, sc_u1:1, vec8_il1:1, vec8_il4:1

Choice histogram gemini_C1/A: O2:50, O3:15

Choice histogram gemini_C1/B: default:34, vec4_il4:16, vec2_il4:9, vec4_il2:1, vec8_il4:1, vec4_il1:1, vec8_il1:1, vec2_il2:1, vec1_il1:1

Choice histogram gemini_C2/A: O2:41, O3:22, O3_noinline:2

Choice histogram gemini_C2/B: default:33, vec8_il4:15, vec4_il4:6, vec2_il1:3, vec8_il1:2, vec4_il1:2, sc_u8:1, vec8_il2:1, vec2_il4:1, sc_u1:1

Choice histogram gemini_C0rev/A: O3:58, O2:5, O2_novec:2

Choice histogram gemini_C0rev/B: default:26, vec4_il2:9, vec2_il1:7, vec2_il2:6, vec4_il1:5, vec4_il4:4, vec1_il1:4, sc_u8:1, sc_u1:1, vec8_il1:1, vec8_il4:1

Choice histogram gemma4_e2b_C0/A: O3_maxbw:65

Choice histogram gemma4_e2b_C0/B: vec4_il4:63, vec8_il4:2
