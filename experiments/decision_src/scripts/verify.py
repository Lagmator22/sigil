#!/usr/bin/env python3
"""Run every kernel's verify mode; compare each variant to -O2 on 6 sizes (ret + buffer hash);
also compare -O2 to the -O0 reference. Writes results/verify.json."""
import json, os, subprocess, sys
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
meta = json.load(open(f"{root}/build/kernels.json"))
res = {}
for k in sorted(meta):
    out = json.loads(subprocess.run([f"{root}/build/{k}/runner", "verify"], capture_output=True, text=True).stdout)
    names, o = out["names"], out["out"]; base = o[names.index("O2")]
    res[k] = {"ref_matches_O2": o[names.index("ref_O0")] == base,
              "mismatch": [n for n, x in zip(names, o) if x != base and n != "ref_O0"]}
json.dump(res, open(f"{root}/results/verify.json", "w"), indent=1)
bad = {k: v for k, v in res.items() if v["mismatch"] or not v["ref_matches_O2"]}
print(len(res), "kernels;", len(bad), "with any mismatch")
for k, v in bad.items(): print(k, "ref_ok" if v["ref_matches_O2"] else "REF_DIFFERS", v["mismatch"])
