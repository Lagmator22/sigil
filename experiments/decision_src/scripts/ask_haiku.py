#!/usr/bin/env python3
"""Claude Haiku via the claude CLI, condition C0 only (source only), one call per function per space.
Cached by hash of the prompt in cache/haiku/. usage: ask_haiku.py [workers]"""
import json, os, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{root}/scripts")
from prompts import *
cdir = f"{root}/cache/haiku"; os.makedirs(cdir, exist_ok=True)
EMPTY = tempfile.mkdtemp()

def prompt(k, space):
    desc, q = (A_DESC, QA) if space == "A" else (B_DESC, QB)
    opts = "\n".join(f"  {o}: {d}" for o, d in desc.items())
    return (base_input(k, "C0") + f"\nQuestion: {q}\nAllowed answers (id: meaning):\n{opts}\n\n"
            'Reply with ONLY a JSON object {"choice": "<id>", "confidence": <integer 0-100, your probability that the chosen option is among the fastest>} and nothing else.')

def one(job):
    k, space = job; p = prompt(k, space); h = req_hash({"m": "haiku", "p": p}); path = f"{cdir}/C0{space}_{k}_{h}.json"
    if os.path.exists(path): return
    t0 = time.time()
    r = subprocess.run(["claude", "-p", "--model", "haiku", "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}'],
                       input=p, capture_output=True, text=True, cwd=EMPTY, timeout=180)
    dt = time.time() - t0
    json.dump({"kernel": k, "space": space, "raw": r.stdout, "rc": r.returncode, "latency_s": dt, "prompt_chars": len(p)}, open(path, "w"))
    print(k, space, round(dt, 1), r.stdout.strip()[:80].replace("\n", " "), flush=True)

if __name__ == "__main__":
    w = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    with ThreadPoolExecutor(w) as ex: list(ex.map(one, [(k, s) for k in KS for s in "AB"]))
