# Decision-Model Compiler Chooser Evaluation

- Kernels: 66 | Sweeps: ['s1', 's2']
- Noise floor: same-binary std=0.0365, run-to-run std=0.0345, 2σ threshold=0.0729 (7.56%)

## Headroom (Oracle vs -O2 / -O3)

| Space | Geomean vs O2 | Median vs O2 | p90 vs O2 | Max vs O2 | Geomean vs O3 | Kernels >2σ vs O2 |
|---|---:|---:|---:|---:|---:|---:|
| A | 1.0928x | 1.0026x | 1.0817x | 45.6121x | 1.0387x | 7/66 |
| B | 1.1210x | 1.0034x | 1.3601x | 8.2132x | 1.0654x | 13/66 |

## Policy Capture — Space A

| Policy | Geomean vs O2 | Headroom Captured | Wins (>2σ) | Losses (<-2σ) | Worst vs O2 | Top-2 Tournament |
|---|---:|---:|---:|---:|---:|---:|
| Always O2 | 1.0000x | 0.0% | 0 | 0 | 1.000x | - |
| Always O3 | 1.0521x | 57.2% | 4 | 2 | 0.506x | - |
| Uniform Random | 0.7461x | -329.9% | - | - | - | - |
| gemini_C0 | 1.0521x | 57.2% | 4 | 2 | 0.506x | 1.0666x (72.6%) |
| gemini_C1 | 1.0040x | 4.5% | 2 | 0 | 0.993x | 1.0666x (72.6%) |
| gemini_C2 | 1.0505x | 55.5% | 3 | 2 | 0.506x | 1.0668x (72.8%) |
| gemini_C0rev | 1.0521x | 57.2% | 4 | 2 | 0.506x | 1.0666x (72.6%) |
| gemma4_e2b_C0 | 1.0521x | 57.2% | 4 | 2 | 0.506x | 1.0521x (57.2%) |

## Policy Capture — Space B

| Policy | Geomean vs O2 | Headroom Captured | Wins (>2σ) | Losses (<-2σ) | Worst vs O2 | Top-2 Tournament |
|---|---:|---:|---:|---:|---:|---:|
| Always O2 | 1.0000x | 0.0% | 0 | 0 | 1.000x | - |
| Uniform Random | 0.7003x | -312.0% | - | - | - | - |
| gemini_C0 | 0.9747x | -22.5% | 3 | 10 | 0.483x | 1.0520x (44.4%) |
| gemini_C1 | 1.0286x | 24.7% | 2 | 2 | 0.721x | 1.0713x (60.3%) |
| gemini_C2 | 1.0167x | 14.5% | 5 | 9 | 0.483x | 1.0702x (59.4%) |
| gemini_C0rev | 0.9747x | -22.5% | 3 | 10 | 0.483x | 1.0520x (44.4%) |
| gemma4_e2b_C0 | 0.9215x | -71.6% | 5 | 19 | 0.114x | 0.9215x (-71.6%) |

## Binary (noul) Calibration

| Condition | Accuracy (all) | Accuracy (>2σ) | Brier | Base-rate Brier | 5-bin ECE |
|---|---:|---:|---:|---:|---:|
| C0 | 56.5% | 61.5% (104) | 0.2173 | 0.2488 | 0.0550 |
| C1 | 68.3% | 70.2% (104) | 0.2016 | 0.2488 | 0.0586 |
| C2 | 74.8% | 70.2% (104) | 0.1835 | 0.2488 | 0.0774 |
| C0rev | 56.5% | 61.5% (104) | 0.2173 | 0.2488 | 0.0550 |
| gemma4_e2b_C0 | 47.7% | 84.6% (104) | 0.2662 | 0.2488 | 0.0749 |

## Positional / Order Sensitivity (C0 vs C0rev)

- Space A: top-1 agreement = 100.0%, mean TVD = 0.0000, max TVD = 0.0000
- Space B: top-1 agreement = 100.0%, mean TVD = 0.0000, max TVD = 0.0000
