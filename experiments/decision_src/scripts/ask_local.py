#!/usr/bin/env python3
"""Query local gemma4:e2b via Ollama on condition C0 (closed-set JSON). Cached to cache/gemma4_e2b/."""
import json
import os
import sys
import time
import urllib.error
import urllib.request

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{root}/scripts")
sys.path.insert(0, f"{root}/../../tools")
from prompts import *  # noqa: F403, E402

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = os.environ.get("OLLAMA_MODEL", "gemma4:e2b")
cdir = f"{root}/cache/gemma4_e2b"
os.makedirs(cdir, exist_ok=True)


def build_prompt(k):
    inp = base_input(k, "C0")
    a_opts = "\n".join(f"  - {oid}: {desc}" for oid, desc in A_DESC.items())
    b_opts = "\n".join(f"  - {oid}: {desc}" for oid, desc in B_DESC.items())
    n_opts = "\n".join(f"  - {nid}: {desc}" for nid, desc in NOUL.items())
    return (
        f"{inp}\n"
        f"Answer the following closed-set compiler optimization questions for the function above.\n"
        f"Question A ({QA})\nAllowed values for A:\n{a_opts}\n\n"
        f"Question B ({QB})\nAllowed values for B:\n{b_opts}\n\n"
        f"Yes/no probability questions (output a float in [0.0, 1.0] for P(yes)):\n{n_opts}\n\n"
        f"Return ONLY a JSON object with exact keys: "
        f'\"A\" (string from Space A), \"B\" (string from Space B), '
        f'\"n_o3\" (float), \"n_vec\" (float), \"n_il4\" (float), \"n_u4\" (float).'
    )


def ask_ollama(prompt):
    schema = {
        "type": "object",
        "properties": {
            "A": {"type": "string", "enum": list(A_DESC.keys())},
            "B": {"type": "string", "enum": list(B_DESC.keys())},
            "n_o3": {"type": "number"},
            "n_vec": {"type": "number"},
            "n_il4": {"type": "number"},
            "n_u4": {"type": "number"},
        },
        "required": ["A", "B", "n_o3", "n_vec", "n_il4", "n_u4"],
    }
    for fmt in (schema, "json"):
        body = json.dumps({
            "model": MODEL,
            "prompt": prompt,
            "stream": False,
            "think": False,
            "format": fmt,
            "options": {"temperature": 0, "num_predict": 256},
        }).encode()
        req = urllib.request.Request(
            OLLAMA_URL, data=body, method="POST",
            headers={"Content-Type": "application/json"},
        )
        t0 = time.monotonic()
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                out = json.load(r)
            break
        except urllib.error.HTTPError as e:
            if e.code == 400 and fmt is schema:
                continue
            raise
    dt = time.monotonic() - t0
    raw = out.get("response", "{}")
    parsed = json.loads(raw)
    return parsed, raw, dt


def main():
    ks = sys.argv[1:] or KS
    for k in ks:
        prompt = build_prompt(k)
        h = req_hash({"model": MODEL, "prompt": prompt})
        p = f"{cdir}/C0_{k}_{h}.json"
        if os.path.exists(p):
            print(f"gemma4:e2b C0 {k} (cached)", flush=True)
            continue
        parsed, raw, dt = ask_ollama(prompt)
        a_ch = parsed.get("A", "O2")
        if a_ch not in A_DESC:
            a_ch = "O2"
        b_ch = parsed.get("B", "default")
        if b_ch not in B_DESC:
            b_ch = "default"
        answers = {
            "A": {"type": "choice", "choice": a_ch, "probabilities": {a_ch: 1.0}, "confidence": 1.0},
            "B": {"type": "choice", "choice": b_ch, "probabilities": {b_ch: 1.0}, "confidence": 1.0},
        }
        for nid in NOUL:
            try:
                prob = float(parsed.get(nid, 0.5))
            except (TypeError, ValueError):
                prob = 0.5
            prob = max(0.0, min(1.0, prob))
            answers[nid] = {"type": "noul", "noul": prob, "confidence": max(prob, 1.0 - prob)}
        rec = {"cond": "C0", "model": MODEL, "kernel": k, "answers": answers, "raw": raw, "latency_s": dt}
        with open(p, "w") as f:
            json.dump(rec, f)
        print(f"gemma4:e2b C0 {k} A={a_ch} B={b_ch} {dt:.2f}s", flush=True)


if __name__ == "__main__":
    main()
