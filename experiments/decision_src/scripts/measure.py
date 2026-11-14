#!/usr/bin/env python3
"""Re-measure. Usage:
  measure.py calib                 # choose n per kernel for ~TARGET_MS per call (O2), writes results/calib.json
  measure.py sweep <id> [rounds]   # interleaved timing of all variants of all kernels -> results/sweep_<id>.json
Run on a quiet machine; do not compile at the same time."""
import json, os, subprocess, sys, time
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
meta = json.load(open(f"{root}/build/kernels.json"))
TARGET_MS = 30
cal_path = f"{root}/results/calib.json"
def run(*a): return json.loads(subprocess.run(list(map(str, a)), capture_output=True, text=True, check=True).stdout)
if sys.argv[1] == "calib":
    cal = {}
    for k in sorted(meta):
        cal[k] = run(f"{root}/build/{k}/runner", "calib", TARGET_MS); print(k, cal[k], flush=True)
    json.dump(cal, open(cal_path, "w"), indent=1)
elif sys.argv[1] == "sweep":
    sid = sys.argv[2]; rounds = int(sys.argv[3]) if len(sys.argv) > 3 else 11
    cal = json.load(open(cal_path)); out = {"rounds": rounds, "start": time.time(), "loadavg_start": os.getloadavg(), "kernels": {}}
    for i, k in enumerate(sorted(meta)):
        out["kernels"][k] = run(f"{root}/build/{k}/runner", "bench", cal[k]["n"], rounds, 1000 + i)
        print(k, flush=True)
    out["end"] = time.time(); out["loadavg_end"] = os.getloadavg()
    json.dump(out, open(f"{root}/results/sweep_{sid}.json", "w"))
