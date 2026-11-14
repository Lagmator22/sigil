#!/usr/bin/env python3
"""Differential test for the SIGIL benchmark suite.

For every kernel and a set of (n, seed) inputs (edge cases n=0/1, the registry's
small and medium sizes, optionally the default size), run
  oracle : suite_x86 under Rosetta 2   (arch -x86_64)
  native : suite_arm64
  sigil  : suite_sigil executing the program lifted from the SAME suite_x86 bytes
and compare `ret` and `bufhash`. Exit status is non-zero on any mismatch.

  difftest.py [--full] [--kernel NAME ...] [--seeds N] [-j JOBS]
--full additionally runs every kernel at its default (benchmark) size.
"""
import argparse
import concurrent.futures as cf
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
SEEDS = [0, 1, 0xDEADBEEFCAFEF00D, 12345, 0xFFFFFFFFFFFFFFFF]


def registry(isa=False):
    src = open(os.path.join(HERE, "isa_registry.h" if isa else "registry.h")).read()
    ks = []
    for m in re.finditer(r"X\((\w+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+)\)", src):
        name, dn, a, b, c, med = m.group(1), *map(int, m.groups()[1:])
        ks.append((name, dn, a, b, c, med))
    return ks


def run(cmd, timeout=300):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return "TIMEOUT"
    if p.returncode != 0:
        return f"EXIT{p.returncode}: {(p.stderr or p.stdout).strip()[:200]}"
    return p.stdout.strip()


ISA = False


def one(job):
    k, n, seed = job
    args = [k, str(n), str(seed)]
    if ISA:      # x86-only conformance kernels: no arm64 reference exists
        oracle = run(["arch", "-x86_64", os.path.join(OUT, "isa_x86")] + args)
        sigil = run([os.path.join(OUT, "suite_sigil"), "--prog", os.path.join(OUT, "isa.sg3")] + args)
        aot_bin = os.path.join(OUT, "isa_aot")
        aot = run([aot_bin, "--prog", os.path.join(OUT, "isa.sg3")] + args) if os.path.exists(aot_bin) else None
        return job, oracle, oracle, sigil, aot, None
    oracle = run(["arch", "-x86_64", os.path.join(OUT, "suite_x86")] + args)
    native = run([os.path.join(OUT, "suite_arm64")] + args)
    sigil = run([os.path.join(OUT, "suite_sigil")] + args)
    aot_bin = os.path.join(OUT, "suite_aot")
    naive_bin = os.path.join(OUT, "suite_aot_naive")
    aot = run([aot_bin] + args) if os.path.exists(aot_bin) else None
    naive = run([naive_bin] + args) if os.path.exists(naive_bin) else None
    return job, oracle, native, sigil, aot, naive


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--isa", action="store_true", help="run the x86-only ISA conformance kernels (oracle vs sigil)")
    ap.add_argument("--kernel", action="append")
    ap.add_argument("--seeds", type=int, default=3, help="seeds per size (max 5)")
    ap.add_argument("-j", type=int, default=os.cpu_count() or 4)
    a = ap.parse_args()
    global ISA
    ISA = a.isa
    for exe in (("isa_x86", "suite_sigil", "isa.sg3", "isa_lift_stats.json") if ISA else
                ("suite_x86", "suite_arm64", "suite_sigil", "suite.sg3")):
        if not os.path.exists(os.path.join(OUT, exe)):
            sys.exit(f"missing {OUT}/{exe}: run `make -C bench/suite` first")
    has_aot = os.path.exists(os.path.join(OUT, "isa_aot" if ISA else "suite_aot"))
    has_naive = (not ISA) and os.path.exists(os.path.join(OUT, "suite_aot_naive"))
    stats = json.load(open(os.path.join(OUT, "isa_lift_stats.json" if ISA else "lift_stats.json")))
    ks = [k for k in registry(ISA) if not a.kernel or k[0] in a.kernel]
    jobs = []
    for name, dn, s1, s2, s3, med in ks:
        sizes = [0, 1, s1, s2, s3, med] + ([dn] if a.full else [])
        seen = []
        for n in sizes:
            if n not in seen:
                seen.append(n)
        for n in seen:
            nseeds = 1 if n in (0, 1) or n == dn else a.seeds
            for sd in SEEDS[:max(1, min(nseeds, 5))]:
                jobs.append((name, n, sd))
        if True:                                  # an extra distinct seed at the edge sizes
            jobs.append((name, 0, SEEDS[2])); jobs.append((name, 1, SEEDS[2]))
    jobs = list(dict.fromkeys(jobs))
    res = {}
    with cf.ThreadPoolExecutor(a.j) as ex:
        for job, o, nat, sg, aot, nv in ex.map(one, jobs):
            res.setdefault(job[0], []).append((job, o, nat, sg, aot, nv))
    bad = 0
    hdr = f"{'kernel':<12} {'inputs':>6} {'UNSUP':>5} {'uops':>5}  {'arm64==oracle':>13}  {'sigil==oracle':>13}"
    if has_aot:
        hdr += f"  {'aot==oracle':>13}"
    if has_naive:
        hdr += f"  {'naive==oracle':>13}"
    print(hdr)
    for name, *_ in ks:
        rs = res.get(name, [])
        ok_n = sum(1 for _, o, n, s, aot, nv in rs if n == o)
        ok_s = sum(1 for _, o, n, s, aot, nv in rs if s == o)
        ok_a = sum(1 for _, o, n, s, aot, nv in rs if aot == o) if has_aot else len(rs)
        ok_v = sum(1 for _, o, n, s, aot, nv in rs if nv == o) if has_naive else len(rs)
        valid_oracle = all(re.fullmatch(r"ret=[0-9a-f]{16} bufhash=[0-9a-f]{16}", o) for _, o, *_ in rs)
        st = stats["kernels"].get(f"k_{name}", {})
        if ISA:
            ok_n = len(rs)
        flag = "" if (ok_n == len(rs) and ok_s == len(rs) and ok_a == len(rs) and ok_v == len(rs) and valid_oracle) else "  <-- FAIL"
        row = (f"{name:<12} {len(rs):>6} {st.get('unsup', '?'):>5} {st.get('micro_ops', '?'):>5}  "
               f"{('n/a' if ISA else ('PASS' if ok_n == len(rs) else 'FAIL')):>5} {'' if ISA else str(ok_n) + '/' + str(len(rs)):>7}  "
               f"{'PASS' if ok_s == len(rs) else 'FAIL':>5} {ok_s:>3}/{len(rs):<3}")
        if has_aot:
            row += f"  {'PASS' if ok_a == len(rs) else 'FAIL':>5} {ok_a:>3}/{len(rs):<3}"
        if has_naive:
            row += f"  {'PASS' if ok_v == len(rs) else 'FAIL':>5} {ok_v:>3}/{len(rs):<3}"
        print(row + flag)
        if flag:
            bad += 1
            shown = 0
            for (k, n, sd), o, nat, sg, aot, nv in rs:
                if nat != o or sg != o or (has_aot and aot != o) or (has_naive and nv != o) or not valid_oracle:
                    print(f"    n={n} seed={sd:#x}\n      oracle: {o}\n      arm64 : {nat}\n      sigil : {sg}")
                    if has_aot:
                        print(f"      aot   : {aot}")
                    if has_naive:
                        print(f"      naive : {nv}")
                    shown += 1
                    if shown >= 3:
                        break
    tot = sum(len(v) for v in res.values())
    print(f"\n{tot} runs across {len(ks)} kernels; "
          f"{'ALL PASS' if not bad else str(bad) + ' kernel(s) FAILED'}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
