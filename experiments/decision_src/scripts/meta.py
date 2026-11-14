#!/usr/bin/env python3
"""Per-kernel static metadata: hot-loop remarks per variant, whether pragma honoured, LLVM default choice,
prompt material (source, asm excerpt). Writes results/meta.json."""
import json, os, re, sys
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{root}/scripts")
from variants import *
B = f"{root}/build"
km = json.load(open(f"{B}/kernels.json")); verify = json.load(open(f"{root}/results/verify.json"))

def hot_remarks(k, v):
    hl = km[k]["hot_line"]; txt = open(f"{B}/{k}/{v}.remarks").read()
    rem = []
    for l in txt.split("\n"):
        m = re.search(rf"/{k}\.c:{hl}:\d+: remark: (.*) \[-Rpass", l)
        if m: rem.append(m.group(1))
    w = i = None; vec = False
    for r in rem:
        m = re.match(r"vectorized loop \(vectorization width: (\d+), interleaved count: (\d+)\)", r)
        if m: w, i, vec = int(m.group(1)), int(m.group(2)), True
        m = re.match(r"interleaved loop \(interleaved count: (\d+)\)", r)
        if m and not vec: w, i = 1, int(m.group(1))
    um = [int(x) for r in rem for x in re.findall(r"unrolled loop by a factor of (\d+)", r)]
    return {"remarks": rem, "width": w, "interleave": i, "unroll": um}

def asm_excerpt(k, maxl=110):
    out = []
    for l in open(f"{B}/{k}/O2.norm.s").read().split("\n"):
        s = l.strip()
        if not s or s.startswith(".") or s.startswith("; ") : continue
        out.append(s)
    return "\n".join(out[:maxl]) + ("\n... (truncated)" if len(out) > maxl else "")

meta = {}
for k in sorted(km):
    ch = json.load(open(f"{B}/{k}/codehash.json"))
    src = open(f"{B}/src/{k}.c").read().split("\n", 1)[1].replace("HOT", "/*HOT*/")
    d = {"family": km[k]["family"], "source": src, "variants": {}, "asm": asm_excerpt(k),
         "excluded": verify[k]["mismatch"], "ref_ok": verify[k]["ref_matches_O2"]}
    for v in ALL + [x[0] for x in DUPS]:
        r = hot_remarks(k, v); r["code_hash"] = ch[v]["code_hash"]; r["same_as_O2"] = ch[v]["code_hash"] == ch["O2"]["code_hash"]
        if v.startswith("vec"):
            W, I = map(int, re.match(r"vec(\d+)_il(\d+)", v).groups())
            r["honoured"] = (not r["same_as_O2"]) and r["width"] == W and r["interleave"] == I
        d["variants"][v] = r
    meta[k] = d
json.dump(meta, open(f"{root}/results/meta.json", "w"), indent=1)
print("ok", len(meta))
