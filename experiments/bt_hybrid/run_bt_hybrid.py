#!/usr/bin/env python3
"""
Hybrid Binary Translation & Offline Decision-Routing Experiments (H2, H3, H4, H5).

Subcommands / flags:
  --lift       Extract x86-64 disasm + .rodata from suite.sg3, prompt local
               gemma4:e2b to lift each of the 27 kernels to standalone C99,
               compile with clang -O2 -arch arm64, and evaluate the 3-rung
               verification ladder (R1 compile, R2 weak smoke, R3 full difftest).
  --bench-llm  Benchmark Rung-3-verified LLM binaries vs native/rosetta/aot.
  --route      Query gemini-decision-1 (needs GEMINI_API_KEY via zsh -ic) on
               static lifted IR/disasm (no source, no runtime profile) and
               compute H4/H5 mixed interp+AOT coverage curves from bench_all.json.
  --all        Run --lift, --bench-llm, and --route (default if no flag given).
"""
import argparse
import concurrent.futures as cf
import hashlib
import json
import math
import os
import random
import re
import statistics
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
SUITE = os.path.join(REPO, "bench", "suite")
OUT = os.path.join(SUITE, "out")
CACHE = os.path.join(HERE, "cache")
BUILD = os.path.join(HERE, "build")
RESULTS = os.path.join(HERE, "results.json")

sys.path.insert(0, os.path.join(REPO, "recompiler"))
sys.path.insert(0, os.path.join(REPO, "tools"))
sys.path.insert(0, SUITE)

import aot_emit as A  # noqa: E402
import decide as D  # noqa: E402
import difftest as DT  # noqa: E402

OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "gemma4:e2b")


def read_sg3_segs(path):
    """Read raw data segments from a .sg3 file so .rodata constants can be decoded."""
    r = A.Reader(open(path, "rb").read())
    if r.bytes(8) != b"SIGIL3\0\0":
        raise ValueError(f"{path}: bad magic")
    ver, n, nent, nseg, _ntab, _nstr, _nmap = r.unpack("<IIIIIII")
    assert ver == 3
    r.unpack("<QQQQ")
    r.bytes(n * 32)
    r.bytes(n * 8)
    for _ in range(nent):
        (elen,) = r.unpack("<I")
        r.bytes(elen)
        r.unpack("<I")
    segs = []
    for _ in range(nseg):
        va, msz, fsz = r.unpack("<QQQ")
        segs.append((va, msz, r.bytes(fsz)))
    return segs


def seg_read(segs, va, size):
    for sva, _msz, data in segs:
        if sva <= va and va + size <= sva + len(data):
            off = va - sva
            return data[off:off + size]
    return None


def extract_kernel_disasm(name, ops, insns, addrs, entries, tables, segs, txt_lines):
    """Return deduplicated x86-64 disassembly, rodata notes, and static micro-op stats."""
    ename = f"k_{name}"
    reach, has_unrec = A.direct_reach([entries[ename]], insns, ops, tables)
    ordered = sorted(reach)

    seen_addrs = set()
    disasm_lines = []
    op_counts = {}
    backedges = 0
    rodata_notes = {}

    for idx in ordered:
        ins = insns[idx]
        _kind, opname = ops[ins.op]
        op_counts[opname] = op_counts.get(opname, 0) + 1
        if opname in ("JMP", "JCC") and ins.tgt >= 0 and ins.tgt <= idx:
            backedges += 1
        if opname in ("JMP_IND_R", "JMP_IND_M") and ins.tgt >= 0:
            rodata_notes[f"tab_{ins.tgt}"] = f"jump_table_{ins.tgt} targets={len(tables[ins.tgt])}"

        va = addrs[idx]
        if va not in seen_addrs:
            seen_addrs.add(va)
            raw_line = txt_lines[idx]
            asm = raw_line.split(";", 1)[1].strip() if ";" in raw_line else raw_line.strip()
            disasm_lines.append(f"0x{va:x}: {asm}")

        if ins.flags & 1:  # SG_F_DISP_RELOC
            dva = ins.disp & 0xFFFFFFFFFFFFFFFF
            if dva not in rodata_notes:
                if opname in ("MOVSD_LD", "ADDSD_RM", "SUBSD_RM", "MULSD_RM", "DIVSD_RM", "UCOMISD_RM"):
                    b = seg_read(segs, dva, 8)
                    if b:
                        val = struct.unpack("<d", b)[0]
                        u64 = struct.unpack("<Q", b)[0]
                        rodata_notes[dva] = f"[0x{dva:x}] (double) = {val!r} (0x{u64:016x})"
                elif opname in ("MOVSS_LD", "ADDSS_RM", "SUBSS_RM", "MULSS_RM", "DIVSS_RM", "UCOMISS_RM"):
                    b = seg_read(segs, dva, 4)
                    if b:
                        val = struct.unpack("<f", b)[0]
                        u32 = struct.unpack("<I", b)[0]
                        rodata_notes[dva] = f"[0x{dva:x}] (float) = {val!r} (0x{u32:08x})"
                elif opname == "MOV128_LD":
                    b = seg_read(segs, dva, 16)
                    if b:
                        rodata_notes[dva] = (
                            f"[0x{dva:x}] (16B) hex={b.hex()} "
                            f"u64={struct.unpack('<2Q', b)}"
                        )
                elif opname == "LEA":
                    b = seg_read(segs, dva, 256)
                    if b:
                        asc = "".join(chr(c) if 32 <= c < 127 else "" for c in b[:65])
                        if len(asc) >= 16 and all(32 <= c < 127 for c in b[:64]):
                            rodata_notes[dva] = f"[0x{dva:x}] (ascii) = {asc!r}"
                        else:
                            words = struct.unpack("<16I", b[:64])
                            rodata_notes[dva] = (
                                f"[0x{dva:x}] (first 16 u32) = "
                                + ", ".join(f"0x{w:08x}" for w in words)
                                + f" ; (first 32B raw: {b[:32].hex()})"
                            )

    fp_ops = sum(v for k, v in op_counts.items()
                 if any(t in k for t in ("SD_", "SS_", "128_", "CVT", "SQRT", "UCOMI")))
    mul_div = sum(v for k, v in op_counts.items() if "MUL" in k or "DIV" in k)
    mem_ops = op_counts.get("LOAD", 0) + op_counts.get("STORE", 0)
    stats = {
        "micro_ops": len(ordered),
        "x86_insns": len(disasm_lines),
        "backedges": backedges,
        "mem_ops": mem_ops,
        "mul_div_ops": mul_div,
        "fp_simd_ops": fp_ops,
        "has_jump_table": any(isinstance(k, str) and k.startswith("tab_") for k in rodata_notes),
        "has_unrec_ind": has_unrec,
    }
    return "\n".join(disasm_lines), list(rodata_notes.values()), stats


# ---------------------------------------------------------------------------
# H2 & H3: LLM Lifting via Ollama gemma4:e2b + 3-rung Verification Ladder
# ---------------------------------------------------------------------------

# Lifter backend. "ollama" = local OLLAMA_MODEL (default); "gemini" = a Gemini
# text model through generateContent (GEMINI_API_KEY), with up to
# LIFT_MAX_REPAIR rounds where the compile error or first failing test is fed
# back. Results for each model are stored under their own key in results.json.
LIFT_BACKEND = os.environ.get("LIFT_BACKEND", "ollama")
GEMINI_LIFT_MODEL = os.environ.get("LIFT_MODEL", "gemini-3.8-flash")
LIFT_MAX_REPAIR = int(os.environ.get("LIFT_MAX_REPAIR", "2")) if LIFT_BACKEND == "gemini" else 0
LIFT_MODEL_NAME = GEMINI_LIFT_MODEL if LIFT_BACKEND == "gemini" else OLLAMA_MODEL
LIFT_KEY = "llm_lift" if LIFT_BACKEND == "ollama" else f"llm_lift_{GEMINI_LIFT_MODEL}"
BENCH_KEY = "llm_bench" if LIFT_BACKEND == "ollama" else f"llm_bench_{GEMINI_LIFT_MODEL}"


def gemini_generate(prompt):
    """One generateContent call; returns (c_code, raw_text, error)."""
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        return "", "", "GEMINI_API_KEY not set"
    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0, "maxOutputTokens": 16384,
                             "responseMimeType": "application/json"},
    }).encode()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_LIFT_MODEL}:generateContent"
    err = None
    for attempt in range(5):
        req = urllib.request.Request(url, data=body, method="POST", headers={
            "x-goog-api-key": key, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                out = json.load(r)
            parts = out.get("candidates", [{}])[0].get("content", {}).get("parts", [])
            raw = "".join(p.get("text", "") for p in parts)
            try:
                return json.loads(raw).get("c_code", ""), raw, None
            except ValueError as e:
                return "", raw, f"bad JSON from model: {e}"
        except urllib.error.HTTPError as e:
            err = f"HTTP {e.code}: {e.read().decode(errors='replace')[:200]}"
            if e.code not in (429, 500, 502, 503, 504):
                break
            time.sleep(15 * (attempt + 1))
        except Exception as e:
            err = f"{type(e).__name__}: {e}"
            time.sleep(5)
    return "", "", err


def ollama_lift(name, disasm, rodata, feedback=None):
    os.makedirs(CACHE, exist_ok=True)
    ro_txt = "\n".join(f"  {r}" for r in rodata) if rodata else "  (none)"
    prompt = (
        f"Lift this stripped x86-64 SysV ABI function `{name}` into equivalent, standalone C99 code "
        f"for Apple arm64.\n"
        f"Signature MUST be:\n"
        f"  #include <stdint.h>\n"
        f"  #include <stddef.h>\n"
        f"  uint64_t k_{name}(uint8_t *buf, uint64_t n, uint64_t seed)\n"
        f"Rules:\n"
        f"- SysV ABI args: rdi = buf (4 MiB = 4194304 bytes buffer), rsi = n, rdx = seed; return rax (uint64_t).\n"
        f"- You may define static helper functions in the same file (e.g. if recursive or called).\n"
        f"- Use ONLY standard C headers (<stdint.h>, <stddef.h>, <stdbool.h>, <string.h>, <math.h>).\n"
        f"- Return exact C99 source in JSON field `c_code` implementing the exact semantics including edge cases (n=0, n=1, overflows, memory writes to buf).\n\n"
        f"Referenced .rodata/.const values:\n{ro_txt}\n\n"
        f"x86-64 disassembly:\n{disasm}\n"
    )
    if feedback:
        prompt += ("\nYour previous attempt was wrong. Fix it and return the complete corrected file.\n"
                   f"{feedback}\n")
    if LIFT_BACKEND == "gemini":
        h = hashlib.sha256(f"{GEMINI_LIFT_MODEL}\n{prompt}".encode()).hexdigest()[:16]
        cpath = os.path.join(CACHE, f"{GEMINI_LIFT_MODEL}_lift_{name}_{h}.json")
        if os.path.exists(cpath):
            return json.load(open(cpath))
        t0 = time.monotonic()
        c_code, raw, err = gemini_generate(prompt)
        rec = {"kernel": name, "model": GEMINI_LIFT_MODEL, "latency_s": time.monotonic() - t0,
               "c_code": c_code, "raw": raw, "error": err}
        if err is None:                      # do not cache transport failures
            with open(cpath, "w") as f:
                json.dump(rec, f, indent=1)
        return rec
    h = hashlib.sha256(f"{OLLAMA_MODEL}\n{prompt}".encode()).hexdigest()[:16]
    cpath = os.path.join(CACHE, f"gemma4_lift_{name}_{h}.json")
    if os.path.exists(cpath):
        return json.load(open(cpath))

    schema = {
        "type": "object",
        "properties": {"c_code": {"type": "string"}},
        "required": ["c_code"],
    }
    raw = ""
    c_code = ""
    err = None
    t0 = time.monotonic()
    for fmt in (schema, "json"):
        body = json.dumps({
            "model": OLLAMA_MODEL,
            "prompt": prompt,
            "stream": False,
            "think": False,
            "format": fmt,
            "options": {"temperature": 0, "num_predict": 4096},
        }).encode()
        req = urllib.request.Request(
            OLLAMA_URL, data=body, method="POST",
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=240) as r:
                out = json.load(r)
            raw = out.get("response", "")
            parsed = json.loads(raw)
            c_code = parsed.get("c_code", "")
            err = None
            break
        except urllib.error.HTTPError as e:
            if e.code == 400 and fmt is schema:
                continue
            err = f"HTTP {e.code}"
        except Exception as e:
            err = f"{type(e).__name__}: {e}"
            break
    dt = time.monotonic() - t0
    rec = {"kernel": name, "model": OLLAMA_MODEL, "latency_s": dt, "c_code": c_code, "raw": raw, "error": err}
    with open(cpath, "w") as f:
        json.dump(rec, f, indent=1)
    return rec


def compile_llm_kernel(kinfo, c_code):
    name, dn, s1, s2, s3, med = kinfo
    kdir = os.path.join(BUILD, name)
    os.makedirs(kdir, exist_ok=True)
    src = os.path.join(kdir, f"k_{name}.c")
    hdr = os.path.join(kdir, f"reg_{name}.h")
    exe = os.path.join(kdir, f"runner_{name}")

    with open(src, "w") as f:
        f.write(c_code or "")
    with open(hdr, "w") as f:
        f.write(f"#define SUITE_KERNELS(X) X({name}, {dn}, {s1}, {s2}, {s3}, {med})\n")

    obj = os.path.join(kdir, f"k_{name}.o")
    p1 = subprocess.run(
        ["clang", "-arch", "arm64", "-O2", "-ffp-contract=off", "-fno-math-errno", "-c", src, "-o", obj],
        capture_output=True, text=True, timeout=30,
    )
    if p1.returncode != 0:
        return None, f"compile_kernel: {p1.stderr.strip()[:300]}"
    p2 = subprocess.run(
        ["clang", "-arch", "arm64", "-O2", "-I", kdir, "-I", SUITE,
         f'-DSUITE_REGISTRY_FILE="reg_{name}.h"',
         os.path.join(SUITE, "suite_main.c"), obj, "-lm", "-o", exe],
        capture_output=True, text=True, timeout=30,
    )
    if p2.returncode != 0:
        return None, f"link: {p2.stderr.strip()[:300]}"
    return exe, None


def run_oracle_and_llm(exe, kinfo):
    name, _dn, s1, s2, s3, med = kinfo
    suite_x86 = os.path.join(OUT, "suite_x86")
    seeds = DT.SEEDS[:3]

    def call(cmd):
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            if p.returncode != 0:
                return f"EXIT{p.returncode}"
            return p.stdout.strip()
        except subprocess.TimeoutExpired:
            return "TIMEOUT"

    # Match difftest.py non-full grid: sizes [0, 1, s1, s2, s3, med] x 3 seeds + (0, SEEDS[2]), (1, SEEDS[2])
    sizes = list(dict.fromkeys([0, 1, s1, s2, s3, med]))
    jobs = []
    for n in sizes:
        nseeds = 1 if n in (0, 1) else 3
        for sd in seeds[:nseeds]:
            jobs.append((n, sd))
    jobs.append((0, DT.SEEDS[2]))
    jobs.append((1, DT.SEEDS[2]))
    jobs = list(dict.fromkeys(jobs))

    # Rung 2 weak smoke test: (n=1, seed=0) ret-only, plus (n=s1, seed=0) ret-only
    def ret_of(s):
        m = re.search(r"ret=([0-9a-f]{16})", s)
        return m.group(1) if m else None

    ora_s0 = call(["arch", "-x86_64", suite_x86, name, "1", "0"])
    llm_s0 = call([exe, name, "1", "0"])
    r2_weak = (ret_of(ora_s0) is not None and ret_of(ora_s0) == ret_of(llm_s0))

    ora_s1 = call(["arch", "-x86_64", suite_x86, name, str(s1), "0"])
    llm_s1 = call([exe, name, str(s1), "0"])
    r2_s1_ret = (ret_of(ora_s1) is not None and ret_of(ora_s1) == ret_of(llm_s1))

    # Rung 3 full differential check (ret AND bufhash)
    passed = 0
    first_fail = None
    for n, sd in jobs:
        o = call(["arch", "-x86_64", suite_x86, name, str(n), str(sd)])
        l = call([exe, name, str(n), str(sd)])
        if o == l and re.fullmatch(r"ret=[0-9a-f]{16} bufhash=[0-9a-f]{16}", o):
            passed += 1
        elif first_fail is None:
            first_fail = f"n={n} seed={sd:#x} oracle=[{o}] llm=[{l}]"

    return {
        "rung2_weak_n1_ret": r2_weak,
        "rung2_s1_ret": r2_s1_ret,
        "rung3_full_diff": (passed == len(jobs)),
        "rung3_passed": passed,
        "rung3_total": len(jobs),
        "first_fail": first_fail,
    }


def run_lift_phase(ks, ops, insns, addrs, entries, tables, segs, txt_lines):
    out = {}
    for kinfo in ks:
        name = kinfo[0]
        disasm, rodata, _stats = extract_kernel_disasm(name, ops, insns, addrs, entries, tables, segs, txt_lines)
        rec = ollama_lift(name, disasm, rodata)
        c_code = rec.get("c_code", "")
        exe, cerr = compile_llm_kernel(kinfo, c_code) if c_code.strip() else (None, rec.get("error") or "empty_c_code")
        entry = {
            "latency_s": rec.get("latency_s"),
            "c_chars": len(c_code),
            "rung1_compile": exe is not None,
            "compile_err": cerr,
            "rung2_weak_n1_ret": False,
            "rung2_s1_ret": False,
            "rung3_full_diff": False,
            "rung3_passed": 0,
            "rung3_total": 0,
            "first_fail": None,
            "exe": exe,
        }
        if exe is not None:
            vr = run_oracle_and_llm(exe, kinfo)
            entry.update(vr)
        # Repair loop (gemini backend only): feed back the compile error or the
        # first failing differential test and re-ask. The verifier, not the
        # model, decides acceptance; first-shot outcome is kept for reporting.
        entry["first_shot"] = {k: entry[k] for k in
                               ("rung1_compile", "rung2_weak_n1_ret", "rung3_full_diff")}
        entry["repair_rounds"] = 0
        for rnd in range(LIFT_MAX_REPAIR):
            if entry["rung3_full_diff"]:
                break
            fb = (f"Compiler error:\n{str(entry['compile_err'])[:1500]}" if not entry["rung1_compile"]
                  else f"It compiles but a differential test fails: {entry['first_fail']}\n"
                       f"Your previous code:\n{c_code}")
            rec = ollama_lift(name, disasm, rodata, feedback=fb)
            c_code = rec.get("c_code", "")
            exe, cerr = compile_llm_kernel(kinfo, c_code) if c_code.strip() else (None, rec.get("error") or "empty_c_code")
            entry["repair_rounds"] = rnd + 1
            entry["latency_s"] = (entry["latency_s"] or 0) + (rec.get("latency_s") or 0)
            entry.update({"rung1_compile": exe is not None, "compile_err": cerr, "exe": exe,
                          "c_chars": len(c_code)})
            if exe is not None:
                entry.update(run_oracle_and_llm(exe, kinfo))
        out[name] = entry
        tag = ("PASS-R3" if entry["rung3_full_diff"] else
               "FALSE-POS-R2" if entry["rung2_weak_n1_ret"] else
               "FAIL-RUN" if entry["rung1_compile"] else "FAIL-COMPILE")
        print(f"  [LLM] {name:14s}: {tag:12s} r3={entry['rung3_passed']}/{entry['rung3_total']} "
              f"lat={entry['latency_s']:.1f}s", flush=True)
    return out


def run_bench_llm(ks, lift_res):
    verified = [k for k in ks if lift_res.get(k[0], {}).get("rung3_full_diff")]
    if not verified:
        return {}
    out = {}
    print(f"\nBenchmarking {len(verified)} Rung-3 verified LLM lifts vs suite_aot & rosetta:", flush=True)
    for name, dn, *_ in verified:
        exe = lift_res[name]["exe"]
        args = ["--bench", name, str(dn), "1", "7"]
        def run_b(cmd):
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            return json.loads(p.stdout.strip().splitlines()[-1]) if p.returncode == 0 else None
        b_nat = run_b([os.path.join(OUT, "suite_arm64")] + args)
        b_ros = run_b(["arch", "-x86_64", os.path.join(OUT, "suite_x86")] + args)
        b_aot = run_b([os.path.join(OUT, "suite_aot")] + args)
        b_llm = run_b([exe] + args)
        if b_nat and b_ros and b_aot and b_llm:
            mn = statistics.median(b_nat["ns"])
            mr = statistics.median(b_ros["ns"])
            ma = statistics.median(b_aot["ns"])
            ml = statistics.median(b_llm["ns"])
            out[name] = {
                "nat_ns": mn, "ros_ns": mr, "aot_ns": ma, "llm_ns": ml,
                "llm_vs_nat": ml / mn, "llm_vs_ros": ml / mr, "llm_vs_aot": ml / ma,
            }
            print(f"  {name:14s}: nat={mn/1e6:6.2f}ms ros={mr/1e6:6.2f}ms "
                  f"aot={ma/1e6:6.2f}ms llm={ml/1e6:6.2f}ms | llm/aot={ml/ma:.2f}x llm/ros={ml/mr:.2f}x", flush=True)
    return out


# ---------------------------------------------------------------------------
# H4 & H5: Mixed Interp+AOT Coverage Curve & Gemini Decision 1 Offline Routing
# ---------------------------------------------------------------------------

def gemini_route_one(name, disasm, rodata, stats):
    os.makedirs(CACHE, exist_ok=True)
    ro_txt = "\n".join(f"  {r}" for r in rodata) if rodata else "  (none)"
    shared = (
        f"You are ranking stripped x86-64 functions in an AOT-vs-Interpreter hybrid binary translator.\n"
        f"All functions start interpreted (`suite_sigil`, ~10x slower than native); we can statically AOT-compile\n"
        f"only the highest-impact hot compute loops under a static compilation budget, without any runtime profile.\n\n"
        f"Function: `{name}`\n"
        f"Static lifted summary: {stats}\n"
        f"Referenced .rodata constants:\n{ro_txt}\n\n"
        f"x86-64 disassembly:\n{disasm}\n"
    )
    qs = {
        "hot_tier": D.score(
            "Rate expected dynamic compute savings (T_interp - T_aot) from AOT-compiling this function on typical inputs.",
            [
                "Very low: short scalar / early-exit scan / tiny loop",
                "Low: light memory scan or low trip-count loop",
                "Moderate: single linear pass with arithmetic/memory traffic",
                "High: intense arithmetic, pointer-chasing, or nested loop",
                "Very high: deeply nested or high-trip-count tight compute kernel (matmul/crypto/stencil/VM)",
            ],
        ),
        "compute_heavy": D.noul(
            "Does this function execute a nested loop or high-trip-count arithmetic/crypto/VM inner loop where interpreter dispatch overhead dominates?"
        ),
    }
    h = hashlib.sha256(json.dumps({"model": D.MODEL, "input": shared, "q": qs}, sort_keys=True).encode()).hexdigest()[:16]
    cpath = os.path.join(CACHE, f"gemini_route_{name}_{h}.json")
    if os.path.exists(cpath):
        return json.load(open(cpath))

    for attempt in range(6):
        try:
            ans, info = D.decide(shared, qs)
            break
        except RuntimeError as e:
            if "429" in str(e) or "503" in str(e):
                time.sleep(min(45, 4 * 2 ** attempt))
                continue
            raise
    else:
        raise RuntimeError(f"gemini route failed for {name}")

    probs = ans.get("hot_tier", {}).get("probabilities", {})
    exp_tier = 0.0
    for idx, lvl in enumerate(qs["hot_tier"]["criteria"]):
        exp_tier += (idx + 1) * float(probs.get(lvl, 0.0))
    if not probs and "score" in ans.get("hot_tier", {}):
        exp_tier = float(ans["hot_tier"]["score"]) + 1.0
    p_heavy = float(ans.get("compute_heavy", {}).get("noul", 0.5))
    combined = exp_tier + 0.5 * p_heavy

    rec = {
        "kernel": name,
        "stats": stats,
        "answers": ans,
        "info": info,
        "expected_tier": exp_tier,
        "p_heavy": p_heavy,
        "priority_score": combined,
    }
    with open(cpath, "w") as f:
        json.dump(rec, f, indent=1)
    return rec


def curve_for_order(order, t_sg, t_aot):
    """Return total time & speedup vs 0% AOT for k=0..N compiled functions."""
    cur = sum(t_sg.values())
    t0 = cur
    t_all_aot = sum(t_aot.values())
    pts = [{"k": 0, "pct": 0.0, "total_ns": cur, "speedup_vs_interp": 1.0}]
    for i, k in enumerate(order, 1):
        cur = cur - t_sg[k] + t_aot[k]
        pts.append({
            "k": i,
            "kernel_added": k,
            "pct": 100.0 * i / len(order),
            "total_ns": cur,
            "speedup_vs_interp": t0 / cur,
            "fraction_of_full_gap_captured": (t0 - cur) / (t0 - t_all_aot) if t0 > t_all_aot else 1.0,
        })
    return pts


def spearman_rho(x, y):
    def ranks(vs):
        s = sorted((v, i) for i, v in enumerate(vs))
        r = [0.0] * len(vs)
        i = 0
        while i < len(s):
            j = i
            while j + 1 < len(s) and s[j + 1][0] == s[i][0]:
                j += 1
            avg = 0.5 * (i + j) + 1.0
            for k in range(i, j + 1):
                r[s[k][1]] = avg
            i = j + 1
        return r
    rx, ry = ranks(x), ranks(y)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    return num / den if den > 0 else 0.0


def run_route_phase(ks, ops, insns, addrs, entries, tables, segs, txt_lines):
    bench_path = os.path.join(OUT, "bench_all.json")
    if not os.path.exists(bench_path):
        raise FileNotFoundError(f"missing {bench_path}: run bench.py --json {bench_path} first")
    bench = json.load(open(bench_path))
    names = [k[0] for k in ks if k[0] in bench]

    per_k_info = {}
    for name in names:
        disasm, rodata, stats = extract_kernel_disasm(name, ops, insns, addrs, entries, tables, segs, txt_lines)
        per_k_info[name] = (disasm, rodata, stats)

    with cf.ThreadPoolExecutor(4) as pool:
        futs = {
            pool.submit(gemini_route_one, nm, *per_k_info[nm]): nm
            for nm in names
        }
        routes = {}
        for fut in cf.as_completed(futs):
            rec = fut.result()
            routes[rec["kernel"]] = rec
            print(f"  [ROUTE] {rec['kernel']:14s}: tier={rec['expected_tier']:.2f} "
                  f"p_heavy={rec['p_heavy']:.3f} score={rec['priority_score']:.3f}", flush=True)

    t_sg = {k: bench[k]["median_ns"]["sg"] for k in names}
    t_aot = {k: bench[k]["median_ns"]["aot"] for k in names}
    t_ros = {k: bench[k]["median_ns"]["ros"] for k in names}
    t_nat = {k: bench[k]["median_ns"]["nat"] for k in names}
    gains = {k: t_sg[k] - t_aot[k] for k in names}

    order_oracle = sorted(names, key=lambda k: -gains[k])
    order_worst = sorted(names, key=lambda k: gains[k])
    order_gemini = sorted(names, key=lambda k: (-routes[k]["priority_score"], -per_k_info[k][2]["micro_ops"]))
    order_uops = sorted(names, key=lambda k: -per_k_info[k][2]["micro_ops"])

    c_oracle = curve_for_order(order_oracle, t_sg, t_aot)
    c_worst = curve_for_order(order_worst, t_sg, t_aot)
    c_gemini = curve_for_order(order_gemini, t_sg, t_aot)
    c_uops = curve_for_order(order_uops, t_sg, t_aot)

    rng = random.Random(42)
    rand_totals = [[] for _ in range(len(names) + 1)]
    rand_speeds = [[] for _ in range(len(names) + 1)]
    t0 = sum(t_sg.values())
    for _ in range(1000):
        perm = list(names)
        rng.shuffle(perm)
        cur = t0
        rand_totals[0].append(cur)
        rand_speeds[0].append(1.0)
        for i, k in enumerate(perm, 1):
            cur = cur - t_sg[k] + t_aot[k]
            rand_totals[i].append(cur)
            rand_speeds[i].append(t0 / cur)

    c_random = []
    for k in range(len(names) + 1):
        xs = sorted(rand_speeds[k])
        c_random.append({
            "k": k,
            "pct": 100.0 * k / len(names),
            "mean_speedup_vs_interp": sum(xs) / len(xs),
            "p10_speedup": xs[int(0.10 * len(xs))],
            "p90_speedup": xs[int(0.90 * len(xs))],
        })

    rho_gemini = spearman_rho([routes[k]["priority_score"] for k in names], [gains[k] for k in names])
    rho_uops = spearman_rho([per_k_info[k][2]["micro_ops"] for k in names], [gains[k] for k in names])

    total_nat = sum(t_nat.values())
    total_ros = sum(t_ros.values())
    total_sg = sum(t_sg.values())
    total_aot = sum(t_aot.values())

    print(f"\n=== H4/H5 Coverage Curve (N={len(names)}, T_interp={total_sg/1e9:.2f}s, "
          f"T_aot={total_aot/1e9:.2f}s, T_ros={total_ros/1e9:.2f}s, T_nat={total_nat/1e9:.2f}s) ===")
    print(f"Rank correlation with true (T_interp - T_aot): gemini rho={rho_gemini:.3f}, uops rho={rho_uops:.3f}")
    print(f"{'k':>3} {'%':>5}  {'oracle':>8}  {'gemini':>8}  {'uops':>8}  {'rand_mean':>9}  {'worst':>8}")
    for i in [0, 3, 7, 13, 20, len(names)]:
        if i <= len(names):
            print(f"{i:3d} {100*i/len(names):5.1f}%  {c_oracle[i]['speedup_vs_interp']:7.2f}x  "
                  f"{c_gemini[i]['speedup_vs_interp']:7.2f}x  {c_uops[i]['speedup_vs_interp']:7.2f}x  "
                  f"{c_random[i]['mean_speedup_vs_interp']:8.2f}x  {c_worst[i]['speedup_vs_interp']:7.2f}x")

    return {
        "n_kernels": len(names),
        "totals_ns": {"nat": total_nat, "ros": total_ros, "sg": total_sg, "aot": total_aot},
        "spearman_rho": {"gemini_decision_1": rho_gemini, "static_uops": rho_uops},
        "orders": {
            "oracle": order_oracle,
            "gemini": order_gemini,
            "uops": order_uops,
            "worst": order_worst,
        },
        "routes": routes,
        "curves": {
            "oracle": c_oracle,
            "gemini": c_gemini,
            "uops": c_uops,
            "random_1000": c_random,
            "worst": c_worst,
        },
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lift", action="store_true")
    ap.add_argument("--bench-llm", action="store_true")
    ap.add_argument("--route", action="store_true")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    do_all = a.all or not (a.lift or a.bench_llm or a.route)

    ops = A.load_ops()
    sg3_path = os.path.join(OUT, "suite.sg3")
    insns, addrs, entries, tables, _strs, _codemap = A.load_sg3(sg3_path)
    segs = read_sg3_segs(sg3_path)
    txt_lines = open(os.path.join(OUT, "suite.sg3.txt")).read().splitlines()
    ks = DT.registry(isa=False)

    res = json.load(open(RESULTS)) if os.path.exists(RESULTS) else {}

    if do_all or a.lift:
        print(f"=== H2/H3: {LIFT_MODEL_NAME} Static Lift & Verification Ladder ===", flush=True)
        lift_res = run_lift_phase(ks, ops, insns, addrs, entries, tables, segs, txt_lines)
        n = len(lift_res)
        r1 = sum(1 for v in lift_res.values() if v["rung1_compile"])
        r2 = sum(1 for v in lift_res.values() if v["rung2_weak_n1_ret"])
        r2s = sum(1 for v in lift_res.values() if v["rung2_s1_ret"])
        r3 = sum(1 for v in lift_res.values() if v["rung3_full_diff"])
        print(f"Summary: total={n}, R1_compile={r1}/{n}, R2_smoke(n=1)={r2}/{n}, "
              f"R2_smoke(s1)={r2s}/{n}, R3_full_diff={r3}/{n}, "
              f"weak_test_false_positives={r2 - r3}/{r2 if r2 else 1}")
        res[LIFT_KEY] = {
            "model": LIFT_MODEL_NAME,
            "repair_rounds_allowed": LIFT_MAX_REPAIR,
            "summary": {
                "total": n, "rung1_compile": r1, "rung2_weak_n1_ret": r2,
                "rung2_s1_ret": r2s, "rung3_full_diff": r3,
                "false_positive_gap_n1_vs_full": r2 - r3,
                "false_positive_gap_s1_vs_full": r2s - r3,
            },
            "kernels": lift_res,
        }
        with open(RESULTS, "w") as f:
            json.dump(res, f, indent=1)

    if do_all or a.bench_llm:
        if LIFT_KEY not in res:
            sys.exit("Run --lift first so verified kernels are populated in results.json")
        res[BENCH_KEY] = run_bench_llm(ks, res[LIFT_KEY]["kernels"])
        with open(RESULTS, "w") as f:
            json.dump(res, f, indent=1)

    if do_all or a.route:
        print("\n=== H4/H5: Mixed Interp+AOT Curve & gemini-decision-1 Offline Routing ===", flush=True)
        res["hybrid_routing"] = run_route_phase(ks, ops, insns, addrs, entries, tables, segs, txt_lines)
        with open(RESULTS, "w") as f:
            json.dump(res, f, indent=1)


if __name__ == "__main__":
    main()
