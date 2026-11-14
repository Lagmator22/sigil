#!/usr/bin/env python3
"""Build every (kernel, variant): asm + remarks + object, then one runner per kernel.
Usage: build.py [kernel ...]   (default: all). Idempotent (rebuilds everything requested)."""
import os, sys, json, re, hashlib, subprocess
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from variants import *
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = os.path.join(root, "build")
CC = "clang"
meta = json.load(open(os.path.join(B, "kernels.json")))
kernels = sys.argv[1:] or sorted(meta)
RM = ["-Rpass=loop-vectorize|loop-unroll", "-Rpass-missed=loop-vectorize|loop-unroll", "-Rpass-analysis=loop-vectorize"]

def all_variants():
    vs = [(n, f, None) for n, f, _ in SPACE_A]
    for n, f, d in SPACE_B: vs.append((n, f, d))
    for dn, base in DUPS:
        flags = [v[1] for v in SPACE_A if v[0] == base][0]; vs.append((dn, flags, None))
    vs.append((REF[0], REF[1], None))
    return vs

def norm_asm(txt, k, suf):
    out = []
    for l in txt.split("\n"):
        l = l.split(";")[0].rstrip()
        if not l or l.startswith("\t.build_version") or l.startswith(".subsections"): continue
        out.append(l.replace(f"k_{k}{suf}", "KFUNC"))
    return "\n".join(out)

def build_one(args):
    k, (name, flags, prag) = args
    d = os.path.join(B, k); os.makedirs(d, exist_ok=True)
    suf = "_" + name
    cmd = [CC] + flags + ["-ffp-contract=off", f"-DVSUF={suf}", "-Wno-unused-function", "-g0"]
    if prag: cmd.append("-DLP=\"%s\"" % prag)
    cmd += ["-S", "-o", f"{d}/{name}.s", f"{B}/src/{k}.c"]
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode: raise RuntimeError(p.stderr)
    # remarks need line tables; get them from a separate compile so the codegen build is untouched
    cmd2 = [CC] + cmd[1:-3] + RM + ["-gline-tables-only", "-S", "-o", "/dev/null", f"{B}/src/{k}.c"]
    cmd2 = [c for c in cmd2 if c != "-g0"]
    p = subprocess.run(cmd2, capture_output=True, text=True)
    if p.returncode: raise RuntimeError(p.stderr)
    open(f"{d}/{name}.remarks", "w").write(p.stderr)
    r = subprocess.run([CC, "-c", "-o", f"{d}/{name}.o", f"{d}/{name}.s"], capture_output=True, text=True)
    if r.returncode: raise RuntimeError(r.stderr)
    na = norm_asm(open(f"{d}/{name}.s").read(), k, suf)
    open(f"{d}/{name}.norm.s", "w").write(na)
    return k, name, hashlib.sha256(na.encode()).hexdigest()[:16], na.count("\n")

def make_runner(k):
    d = os.path.join(B, k); vs = all_variants()
    names = [v[0] for v in vs]
    t = "".join(f"uint64_t k_{k}_{n}(uint8_t *, uint64_t, uint64_t);\n" for n in names)
    t += "static struct ent VARS[] = {\n" + "".join(f'  {{"{n}", k_{k}_{n}}},\n' for n in names) + "};\n"
    t += f"#define NV {len(names)}\n#define REFIDX {len(names)-1}\n"
    open(f"{d}/table.h", "w").write(t)
    cmd = [CC, "-O2", "-Wno-unused-function", f'-DTABLE="{d}/table.h"', f"{root}/scripts/runner.c"] + [f"{d}/{n}.o" for n in names] + ["-o", f"{d}/runner"]
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode: raise RuntimeError(p.stderr)

jobs = [(k, v) for k in kernels for v in all_variants()]
with ThreadPoolExecutor(8) as ex: res = list(ex.map(build_one, jobs))
info = {}
for k, n, h, lines in res: info.setdefault(k, {})[n] = {"code_hash": h, "asm_lines": lines}
for k in kernels:
    make_runner(k)
    json.dump(info[k], open(os.path.join(B, k, "codehash.json"), "w"), indent=1)
print("built", len(kernels), "kernels,", len(jobs), "variant compiles")
