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
    has_aot = os.path.exists(os.path.join(OUT, "suite_aot"))
    has_naive = os.path.exists(os.path.join(OUT, "suite_aot_naive"))
    stats = json.load(open(os.path.join(OUT, "lift_stats.json")))["kernels"]
    raw = {}
    hdr = f"{'kernel':<12} {'n':>9} {'uops':>5} {'arm64(ns)':>12} {'rosetta':>11} {'interp':>11}"
    if has_naive:
        hdr += f" {'aot_naive':>11}"
    if has_aot:
        hdr += f" {'aot':>11} {'aot/nat':>8} {'aot/ros':>8}"
    hdr += f" {'ros/nat':>8} {'sg/ros':>8}"
    print(hdr)
    for k, n in ks:
        args = ["--bench", k, str(n), str(a.seed), str(a.reps)]
        nat = bench([os.path.join(OUT, "suite_arm64")] + args)
        ros = bench(["arch", "-x86_64", os.path.join(OUT, "suite_x86")] + args)
        sg = bench([os.path.join(OUT, "suite_sigil")] + args)
        nv = bench([os.path.join(OUT, "suite_aot_naive")] + args) if has_naive else None
        aot = bench([os.path.join(OUT, "suite_aot")] + args) if has_aot else None
        if not (nat and ros and sg) or (has_naive and not nv) or (has_aot and not aot):
            print(f"{k:<12} FAILED to run"); continue
        engines = [("nat", nat), ("ros", ros), ("sg", sg)]
        if has_naive:
            engines.append(("aot_naive", nv))
        if has_aot:
            engines.append(("aot", aot))
        ok = len({(r["ret"], r["bufhash"]) for _, r in engines}) == 1
        m = {e: statistics.median(r["ns"]) for e, r in engines}
        mn = {e: min(r["ns"]) for e, r in engines}
        raw[k] = {"n": n, "median_ns": m, "min_ns": mn, "match": ok}
        row = f"{k:<12} {n:>9} {stats.get('k_' + k, {}).get('micro_ops', '?'):>5} {m['nat']:>12.0f} {m['ros']:>11.0f} {m['sg']:>11.0f}"
        if has_naive:
            row += f" {m['aot_naive']:>11.0f}"
        if has_aot:
            row += f" {m['aot']:>11.0f} {m['aot'] / m['nat']:>8.2f} {m['aot'] / m['ros']:>8.2f}"
        row += f" {m['ros'] / m['nat']:>8.2f} {m['sg'] / m['ros']:>8.2f}{'' if ok else '  RESULT MISMATCH'}"
        print(row)
        sys.stdout.flush()
    gm = lambda xs: statistics.geometric_mean(xs)  # noqa: E731
    if raw:
        msg = f"\ngeomean ratio to native arm64: rosetta {gm([v['median_ns']['ros'] / v['median_ns']['nat'] for v in raw.values()]):.2f}x"
        msg += f", interp {gm([v['median_ns']['sg'] / v['median_ns']['nat'] for v in raw.values()]):.2f}x"
        if has_naive:
            msg += f", aot_naive {gm([v['median_ns']['aot_naive'] / v['median_ns']['nat'] for v in raw.values()]):.2f}x"
        if has_aot:
            msg += f", aot {gm([v['median_ns']['aot'] / v['median_ns']['nat'] for v in raw.values()]):.2f}x"
            msg += f";  aot/rosetta {gm([v['median_ns']['aot'] / v['median_ns']['ros'] for v in raw.values()]):.2f}x"
        msg += f";  interp/rosetta {gm([v['median_ns']['sg'] / v['median_ns']['ros'] for v in raw.values()]):.2f}x"
        print(msg)
    if a.json:
        json.dump(raw, open(a.json, "w"), indent=1)


if __name__ == "__main__":
    main()
