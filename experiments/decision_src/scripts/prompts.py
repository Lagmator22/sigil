import json, random, hashlib, os, sys
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{root}/scripts")
from variants import *
meta = json.load(open(f"{root}/results/meta.json"))
KS = sorted(meta)

A_DESC = {v[0]: v[2] for v in SPACE_A}
B_DESC = {"default": "no pragma: let the compiler's own -O2 heuristics choose width, interleave and unroll"}
for n, f, d in SPACE_B: B_DESC[n] = "#pragma " + d + " on the hot loop (compiled at -O2)"
B_DESC.update({n: d for n, d in B_DESC.items()})

HEADER = ("Target machine: Apple M2 Pro, AArch64 with 128-bit NEON, compiled with Apple clang 21 (LLVM) on macOS. "
          "Every compile option under consideration is semantics-preserving and results must stay bit-exact "
          "(no fast-math, -ffp-contract=off), so a wrong choice only costs speed. The function below is called with "
          "data that fits in cache, repeated many times (argument n is the repetition count); only wall-clock speed "
          "of the call matters. The hot innermost loop is the one marked /*HOT*/. Helper functions iniF/iniD/iniU/iniB/hashw/mixr "
          "are small deterministic initialisation/hash helpers outside the hot loop; DYN(c) is a constant the compiler cannot see.\n\n")

def base_input(k, cond, examples=None):
    m = meta[k]
    s = HEADER
    if examples:
        s += "Here are measured results for OTHER functions on this machine (for calibration of your judgement):\n\n" + "\n\n".join(examples) + "\n\n=== The function to decide for ===\n"
    s += "```c\n" + m["source"].strip() + "\n```\n"
    if cond == "C1":
        o2, o3 = m["variants"]["O2"], m["variants"]["O3"]
        def d(r): return "; ".join(r["remarks"]) if r["remarks"] else "(no loop-vectoriser remark for the hot loop)"
        s += f"\nLLVM loop-optimiser remarks for the hot loop at -O2: {d(o2)}\nat -O3: {d(o3)}\n"
        s += "\nAArch64 assembly of the -O2 build (first lines, comments and directives stripped):\n```\n" + m["asm"] + "\n```\n"
    return s

NOUL = {
 "n_o3": "Is the -O3 build of this function faster than the -O2 build on this machine?",
 "n_vec": "Is the default -O2 build (vectorisers enabled) faster than the same build with the loop and SLP vectorisers disabled?",
 "n_il4": "If the hot loop is forced to vectorize with width 4, is interleave_count(4) faster than interleave_count(1)?",
 "n_u4": "If vectorisation of the hot loop is disabled, is unroll_count(4) faster than unroll_count(1)?",
}
QA = "Choose the whole-function compile configuration that makes this function run fastest on the target machine."
QB = "Choose the loop-pragma setting for the hot loop that makes this function run fastest on the target machine (compiled at -O2)."

def questions(rev=False):
    from decide import choice, noul
    A, Bd = dict(A_DESC), dict(B_DESC)
    if rev: A = dict(reversed(list(A.items()))); Bd = dict(reversed(list(Bd.items())))
    q = {"A": choice(QA, A), "B": choice(QB, Bd)}
    for n, t in NOUL.items(): q[n] = noul(t)
    return q

def req_hash(obj): return hashlib.sha256(json.dumps(obj, sort_keys=False).encode()).hexdigest()[:24]
