#!/usr/bin/env python3
"""
SIGIL: intersect a dynamic execution trace with statically-discovered code.

coverage.py answers "what % of code BYTES can we discover ahead of time". The
number that actually decides the architecture is "% of EXECUTED instructions we
discover" -- the executed-but-undiscovered set is exactly what must fall through
to the slow instruction-at-a-time interpreter at runtime. This tool computes it.

  trace_intersect.py BINARY.exe TRACE.txt
  trace_intersect.py BINARY.exe --demo      # self-consistency check, no real trace

TRACE format: one executed instruction address per line (decimal or 0x-hex),
optionally more CSV fields after it; '#' comments and blank lines ignored. Both
absolute VAs and RVAs are accepted (a value >= ImageBase is treated as a VA).

Capturing a REAL trace later (this box has no qemu and these are Windows PEs):
  * QEMU x86 host:   qemu-x86_64 -d exec,nochain ...   (parse "Trace ... [pc]")
  * DynamoRIO:       drcov  -> drcov2trace the basic-block log
  * Intel PT:        perf record -e intel_pt ... ; perf script --insn-trace
The --demo mode substitutes the statically-discovered set as a stand-in trace so
the tool is runnable today; that measures self-consistency, NOT real coverage.
"""
import sys

import capstone

from coverage import ExecImage, collect_roots, Descender


def discovered_starts(path):
    """(img, set-of-discovered-instruction-start-RVAs) via recursive descent."""
    img = ExecImage(path)
    desc = Descender(img)
    for _name, roots in collect_roots(img):
        for r in roots:
            desc.add_root(r)
    desc.run()
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    starts = set()
    for start, end in img.exec_ranges:
        i = start
        while i < end:
            if not desc.visited[i]:
                i += 1
                continue
            j = i
            while j < end and desc.visited[j]:
                j += 1
            # a maximal run of discovered bytes: linear-decode to recover the
            # instruction boundaries the descent already validated
            for ins in md.disasm(bytes(img.mapped[i:j]), i):
                starts.add(ins.address)
            i = j
    return img, starts


def load_trace(path, img):
    executed = set()
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            tok = line.replace(",", " ").split()[0]
            try:
                v = int(tok, 0)
            except ValueError:
                continue
            rva = v - img.base if v >= img.base else v
            if img.in_exec(rva):
                executed.add(rva)
    return executed


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    demo = "--demo" in sys.argv
    if not args or (len(args) < 2 and not demo):
        sys.exit(__doc__)

    img, discovered = discovered_starts(args[0])

    if demo:
        executed = set(discovered)
        note = ("  NOTE: --demo uses the static set as the trace (self-consistency "
                "check, not real ground truth)")
    else:
        executed = load_trace(args[1], img)
        note = None

    hit = executed & discovered
    missed = sorted(executed - discovered)
    pct = 100.0 * len(hit) / len(executed) if executed else 0.0

    print(f"\n{args[0]}")
    print(f"  statically discovered instructions: {len(discovered):,}")
    print(f"  executed instructions (trace):       {len(executed):,}")
    print(f"  executed AND discovered:             {len(hit):,}")
    print(f"  executed but NOT discovered:         {len(missed):,}  "
          f"(these fall to the slow interpreter)")
    print(f"  executed-instruction coverage:       {pct:.2f}%")
    if note:
        print(note)
    if missed and not demo:
        print("  first undiscovered executed sites:")
        for rva in missed[:16]:
            print(f"    {hex(rva)}  {img.mapped[rva:rva+12].hex(' ')}")


if __name__ == "__main__":
    main()
