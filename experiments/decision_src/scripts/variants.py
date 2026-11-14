"""Variant definitions shared by build / measure / analysis."""
# Space A: whole-function compile configurations (flags are applied to one function's TU).
SPACE_A = [
    ("O2",           ["-O2"],                                                   "default -O2 (the baseline)"),
    ("O1",           ["-O1"],                                                   "-O1"),
    ("O3",           ["-O3"],                                                   "-O3"),
    ("Os",           ["-Os"],                                                   "-Os (optimise for size)"),
    ("O2_novec",     ["-O2", "-fno-vectorize", "-fno-slp-vectorize"],           "-O2 with loop and SLP vectorisers disabled"),
    ("O3_unroll",    ["-O3", "-funroll-loops"],                                 "-O3 plus aggressive loop unrolling"),
    ("O2_nounroll",  ["-O2", "-fno-unroll-loops"],                              "-O2 with loop unrolling disabled"),
    ("O3_noinline",  ["-O3", "-fno-inline"],                                    "-O3 with inlining disabled"),
    ("O3_maxbw",     ["-O3", "-mllvm", "-vectorizer-maximize-bandwidth"],       "-O3 with the vectoriser cost model allowed to pick wider vectors (maximize-bandwidth)"),
    ("O2_unroll600", ["-O2", "-mllvm", "-unroll-threshold=600"],                "-O2 with the full-unroll cost threshold raised from 300 to 600"),
]
# Space B: per-loop pragma on the marked hot innermost loop, compiled at -O2.
SPACE_B = []
for W in (1, 2, 4, 8):
    for I in (1, 2, 4):
        SPACE_B.append((f"vec{W}_il{I}", ["-O2"], f"clang loop vectorize_width({W}) interleave_count({I})"))
for U in (1, 2, 4, 8):
    SPACE_B.append((f"sc_u{U}", ["-O2"], f"clang loop vectorize(disable) unroll_count({U})"))
# duplicates of an identical object, used only to measure the noise floor
DUPS = [("O2dup", "O2"), ("O3dup", "O3")]
REF = ("ref_O0", ["-O0"], "reference for output checking only")

def pragma_of(name):
    for n, f, d in SPACE_B:
        if n == name:
            return d
    return None

# Order of variants inside each runner binary. Index 0 must be O2.
ALL = [v[0] for v in SPACE_A] + [v[0] for v in SPACE_B]
