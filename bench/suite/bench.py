#!/usr/bin/env python3
"""Preliminary timing table: native arm64 vs Rosetta 2 (x86_64) vs SIGIL interpreter.

Each engine runs `--bench <kernel> <default_n> <seed> <reps>` in a single process; only the
kernel call is timed (buffer fill / hash / program load are outside the timed region).
Reports median and min ns over reps and the ratio to native arm64. Run engines
sequentially on an otherwise idle machine; numbers are PRELIMINARY (no CPU pinning,
no frequency control, small rep count).
"""
import argparse
import json
import os
import statistics
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")


def bench(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    if p.returncode != 0:
        return None
    return json.loads(p.stdout.strip().splitlines()[-1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=7)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--kernel", action="append")
    ap.add_argument("--json", help="also write raw results here")
    a = ap.parse_args()
    ks = []
    for l in subprocess.run([os.path.join(OUT, "suite_arm64"), "--list"], capture_output=True, text=True).stdout.split("\n"):
        if l.strip():
            n, dn = l.split()
            if not a.kernel or n in a.kernel:
                ks.append((n, int(dn)))
    stats = json.load(open(os.path.join(OUT, "lift_stats.json")))["kernels"]
    rows, raw = [], {}
    print(f"{'kernel':<12} {'n':>9} {'uops':>5} {'arm64 med(ns)':>14} {'rosetta med':>13} {'sigil med':>13} {'ros/nat':>8} {'sigil/nat':>9} {'sigil/ros':>9}")
    for k, n in ks:
        args = ["--bench", k, str(n), str(a.seed), str(a.reps)]
        nat = bench([os.path.join(OUT, "suite_arm64")] + args)
        ros = bench(["arch", "-x86_64", os.path.join(OUT, "suite_x86")] + args)
        sg = bench([os.path.join(OUT, "suite_sigil")] + args)
        if not (nat and ros and sg):
            print(f"{k:<12} FAILED to run"); continue
        ok = nat["ret"] == ros["ret"] == sg["ret"] and nat["bufhash"] == ros["bufhash"] == sg["bufhash"]
        m = {e: statistics.median(r["ns"]) for e, r in (("nat", nat), ("ros", ros), ("sg", sg))}
        mn = {e: min(r["ns"]) for e, r in (("nat", nat), ("ros", ros), ("sg", sg))}
        raw[k] = {"n": n, "median_ns": m, "min_ns": mn, "match": ok}
        print(f"{k:<12} {n:>9} {stats.get('k_' + k, {}).get('micro_ops', '?'):>5} {m['nat']:>14.0f} {m['ros']:>13.0f} {m['sg']:>13.0f} "
              f"{m['ros'] / m['nat']:>8.2f} {m['sg'] / m['nat']:>9.2f} {m['sg'] / m['ros']:>9.2f}{'' if ok else '  RESULT MISMATCH'}")
        sys.stdout.flush()
    gm = lambda xs: statistics.geometric_mean(xs)  # noqa: E731
    if raw:
        print(f"\ngeomean ratio to native arm64: rosetta {gm([v['median_ns']['ros'] / v['median_ns']['nat'] for v in raw.values()]):.2f}x, "
              f"sigil {gm([v['median_ns']['sg'] / v['median_ns']['nat'] for v in raw.values()]):.2f}x;  "
              f"sigil/rosetta {gm([v['median_ns']['sg'] / v['median_ns']['ros'] for v in raw.values()]):.2f}x")
    if a.json:
        json.dump(raw, open(a.json, "w"), indent=1)


if __name__ == "__main__":
    main()
