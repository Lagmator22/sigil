import re, sys, os
here = os.path.dirname(os.path.abspath(__file__)); root = os.path.dirname(here)
src = open(os.path.join(root, "kernels/kernels_all.c")).read()
parts = re.split(r"^/\*@@ (\w+) (\w+) @@\*/\s*$", src, flags=re.M)
out = os.path.join(root, "build/src"); os.makedirs(out, exist_ok=True)
meta = {}
for i in range(1, len(parts), 3):
    name, fam, body = parts[i], parts[i+1], parts[i+2]
    assert body.count("HOT") == 1, (name, body.count("HOT"))
    text = '#include "../../kernels/prelude.h"\n' + body.lstrip("\n")
    hotline = [j+1 for j, l in enumerate(text.split("\n")) if "HOT" in l][0]
    open(os.path.join(out, name + ".c"), "w").write(text)
    meta[name] = {"family": fam, "hot_line": hotline}
import json; json.dump(meta, open(os.path.join(root, "build/kernels.json"), "w"), indent=1)
print(len(meta), "kernels")
