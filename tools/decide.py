#!/usr/bin/env python3
"""
Minimal client for the Gemini Decisions API (model gemini-decision-1).

A decision model does not generate text: it scores closed-set questions against
one shared input and returns probabilities. Endpoint and request shape were
taken from the google-genai 3.3.0 SDK types (the public docs page was 404 on
2026-11-14) and confirmed with live calls:

  POST https://generativelanguage.googleapis.com/v1beta/decisions
  { "model": "models/gemini-decision-1",
    "input": "<shared text>",
    "questions": { "<id>": <question>, ... } }

  question :=
    {"type": "noul",   "instructions": str}                       # yes/no
    {"type": "choice", "instructions": str, "criteria": {opt: description}}
    {"type": "score",  "instructions": str, "criteria": [level0, level1, ...]}

  answer :=
    noul   -> {"noul": P(true), "confidence": ...}
    choice -> {"choice": opt, "probabilities": {opt: p}, "confidence": ...}
    score  -> {"score": expected level, "probabilities": {level: p}, ...}

The key is read from GEMINI_API_KEY and is only ever sent to Google's endpoint.

Usage as a library:
    from decide import decide, choice, noul, score
    ans = decide("...input...", {"q": choice("Which is fastest?", {"a": "", "b": ""})})

Usage from the shell:
    decide.py request.json        # request.json holds {"input": ..., "questions": ...}
"""
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request

ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/decisions"
MODEL = "models/gemini-decision-1"
_LEDGER_LOCK = threading.Lock()

# Spend guard. Every call's token count is added to a ledger file next to the
# repo root, and calls are refused once the running total would pass the budget.
# The owner's AI Studio project has no billing attached (free tier), so this is
# a runaway guard rather than a cost limit; at the listed paid rate ($0.10 per
# 1M input tokens, output free) the default would still only be $1.
LEDGER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      ".decide_usage.json")
TOKEN_BUDGET = int(os.environ.get("DECIDE_TOKEN_BUDGET", "10000000"))


def _ledger_read():
    with _LEDGER_LOCK:
        try:
            with open(LEDGER) as f:
                return json.load(f)
        except (OSError, ValueError):
            return {"total_tokens": 0, "requests": 0}


def _ledger_add(tokens):
    with _LEDGER_LOCK:
        try:
            with open(LEDGER) as f:
                led = json.load(f)
        except (OSError, ValueError):
            led = {"total_tokens": 0, "requests": 0}
        led["total_tokens"] += int(tokens)
        led["requests"] += 1
        with open(LEDGER, "w") as f:
            json.dump(led, f)
        return led


def usage():
    """Return the ledger: {'total_tokens': ..., 'requests': ...}."""
    return _ledger_read()


def noul(instructions):
    return {"type": "noul", "instructions": instructions}


def choice(instructions, options):
    """options: dict option-id -> description (may be empty), 2..255 entries."""
    return {"type": "choice", "instructions": instructions, "criteria": dict(options)}


def score(instructions, levels):
    """levels: list of level descriptions; index i is numeric level i."""
    return {"type": "score", "instructions": instructions, "criteria": list(levels)}


def decide(shared_input, questions, model=MODEL, timeout=60, retries=3):
    """Return (answers dict, info dict with latency_s and usage). Raises on failure."""
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY is not set in this environment")
    body = json.dumps({"model": model, "input": shared_input,
                       "questions": questions}).encode()
    # Refuse before sending if the budget is spent. len(body)/3 is a deliberate
    # over-estimate of the request's tokens so the guard errs on the safe side.
    spent = _ledger_read()["total_tokens"]
    if spent + len(body) // 3 > TOKEN_BUDGET:
        raise RuntimeError(
            f"decision token budget exhausted: {spent} of {TOKEN_BUDGET} used "
            f"(raise DECIDE_TOKEN_BUDGET to continue)")
    last = None
    for attempt in range(retries):
        req = urllib.request.Request(
            ENDPOINT, data=body, method="POST",
            headers={"x-goog-api-key": key, "Content-Type": "application/json"})
        t0 = time.monotonic()
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                out = json.load(r)
            _ledger_add(out.get("usage", {}).get("total_tokens", len(body) // 3))
            return out.get("answers", {}), {
                "latency_s": time.monotonic() - t0, "usage": out.get("usage", {})}
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}: {e.read().decode(errors='replace')[:400]}"
            if e.code not in (429, 500, 502, 503, 504):
                break
        except (urllib.error.URLError, TimeoutError) as e:
            last = str(e)
        time.sleep(2 ** attempt)
    raise RuntimeError(f"decision request failed: {last}")


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    if sys.argv[1] == "--usage":
        led = usage()
        print(f"{led['total_tokens']} of {TOKEN_BUDGET} tokens used "
              f"in {led['requests']} requests")
        return
    req = json.load(open(sys.argv[1]))
    answers, info = decide(req["input"], req["questions"])
    json.dump({"answers": answers, **info}, sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    main()
