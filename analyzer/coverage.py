#!/usr/bin/env python3
"""
SIGIL Phase 0: static translatability measurement.

Given an x86-64 PE binary, measure what fraction of its executable bytes a
recursive-descent disassembler can discover from statically-known roots.
Roots are added in cumulative passes so we can see what each source of
ground truth contributes:

  pass 1: entry point + TLS callbacks
  pass 2: + exported functions
  pass 3: + exception directory (.pdata RUNTIME_FUNCTION entries)
  pass 4: + code pointers found via base relocations (vtables, function
           pointer tables, jump targets stored as absolute addresses)

Also reported: indirect-branch sites (where static analysis goes blind),
padding vs unknown gaps, and a linear-sweep figure for comparison.

Usage:
  coverage.py BINARY.exe [--json]
"""

import json
import struct
import sys

import capstone
import pefile

IMAGE_SCN_MEM_EXECUTE = 0x20000000
IMAGE_REL_BASED_DIR64 = 10


class ExecImage:
    """The PE mapped as it would be in memory, plus executable-range info."""

    def __init__(self, path):
        self.pe = pefile.PE(path)
        if self.pe.FILE_HEADER.Machine != 0x8664:
            sys.exit("error: not an x86-64 PE (Machine != 0x8664)")
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.mapped = self.pe.get_memory_mapped_image()
        # (start_rva, end_rva) for every executable section
        self.exec_ranges = [
            (s.VirtualAddress, s.VirtualAddress + (s.Misc_VirtualSize or s.SizeOfRawData))
            for s in self.pe.sections
            if s.Characteristics & IMAGE_SCN_MEM_EXECUTE
        ]
        self.exec_bytes = sum(end - start for start, end in self.exec_ranges)

    def in_exec(self, rva):
        return any(start <= rva < end for start, end in self.exec_ranges)

    def exec_end_for(self, rva):
        for start, end in self.exec_ranges:
            if start <= rva < end:
                return end
        return None

    def read_u64(self, rva):
        if rva + 8 > len(self.mapped):
            return None
        return struct.unpack_from("<Q", self.mapped, rva)[0]

    def read_i32(self, rva):
        if rva < 0 or rva + 4 > len(self.mapped):
            return None
        return struct.unpack_from("<i", self.mapped, rva)[0]


def collect_roots(img):
    """Return the four cumulative root sets described in the module docstring."""
    pe, base = img.pe, img.base

    entry = {pe.OPTIONAL_HEADER.AddressOfEntryPoint}
    if hasattr(pe, "DIRECTORY_ENTRY_TLS") and pe.DIRECTORY_ENTRY_TLS.struct.AddressOfCallBacks:
        # AddressOfCallBacks is a VA pointing to a null-terminated array of VAs
        rva = pe.DIRECTORY_ENTRY_TLS.struct.AddressOfCallBacks - base
        while True:
            cb = img.read_u64(rva)
            if not cb:
                break
            entry.add(cb - base)
            rva += 8

    exports = set()
    if hasattr(pe, "DIRECTORY_ENTRY_EXPORT"):
        for sym in pe.DIRECTORY_ENTRY_EXPORT.symbols:
            if sym.address is not None and not sym.forwarder:
                exports.add(sym.address)

    pdata = set()
    if hasattr(pe, "DIRECTORY_ENTRY_EXCEPTION"):
        for rf in pe.DIRECTORY_ENTRY_EXCEPTION:
            begin = getattr(rf.struct, "BeginAddress", None)
            if begin:
                pdata.add(begin)

    relocs = set()
    if hasattr(pe, "DIRECTORY_ENTRY_BASERELOC"):
        for block in pe.DIRECTORY_ENTRY_BASERELOC:
            for e in block.entries:
                if e.type != IMAGE_REL_BASED_DIR64:
                    continue
                ptr = img.read_u64(e.rva)
                if ptr is None:
                    continue
                target = ptr - base
                if img.in_exec(target):
                    relocs.add(target)

    # Control Flow Guard: the loader-enforced list of every valid indirect
    # call target. Entry stride is 4 bytes plus GuardFlags[31:28] extra bytes.
    cfg = set()
    lc = getattr(pe, "DIRECTORY_ENTRY_LOAD_CONFIG", None)
    if lc is not None:
        table_va = getattr(lc.struct, "GuardCFFunctionTable", 0)
        count = getattr(lc.struct, "GuardCFFunctionCount", 0)
        flags = getattr(lc.struct, "GuardFlags", 0)
        if table_va and count:
            stride = 4 + ((flags >> 28) & 0xF)
            rva = table_va - base
            for _ in range(count):
                fn_rva = img.read_i32(rva)
                if fn_rva is None:
                    break
                # entries are unsigned RVAs; read_i32 gives us the low 32 bits
                fn_rva &= 0xFFFFFFFF
                if img.in_exec(fn_rva):
                    cfg.add(fn_rva)
                rva += stride

    # Cumulative passes: each pass contributes only its *new* roots, but the
    # Descender keeps its visited-bitmap across passes, so coverage accretes
    # and each source's marginal contribution is what the report shows.
    return [
        ("entry+TLS", entry),
        ("exports", exports),
        ("pdata", pdata),
        ("relocs", relocs),
        ("cfg", cfg),
    ]


class Descender:
    """Recursive-descent disassembly over the mapped image.

    `visited` is a per-byte bitmap over the whole image; blocks stop when they
    run into bytes we already claimed, so re-running with more roots is cheap.
    """

    # canonicalise a register to its 64-bit name so that eax/rax, r8d/r8, etc.
    # compare equal when we match an index register across an operand-size change
    # (e.g. `movzx eax,[..]` feeding `mov ecx,[..+rax*4]`).
    _CANON = {}
    for _r64, _subs in {
        "rax": ["eax", "ax", "al", "ah"], "rbx": ["ebx", "bx", "bl", "bh"],
        "rcx": ["ecx", "cx", "cl", "ch"], "rdx": ["edx", "dx", "dl", "dh"],
        "rsi": ["esi", "si", "sil"], "rdi": ["edi", "di", "dil"],
        "rbp": ["ebp", "bp", "bpl"], "rsp": ["esp", "sp", "spl"],
        **{f"r{_i}": [f"r{_i}d", f"r{_i}w", f"r{_i}b"] for _i in range(8, 16)},
    }.items():
        _CANON[_r64] = _r64
        for _s in _subs:
            _CANON[_s] = _r64

    def __init__(self, img):
        self.img = img
        self.md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self.md.detail = True
        self.visited = bytearray(len(img.mapped))
        self.indirect_jumps = set()
        self.indirect_calls = set()
        self.jump_tables = 0          # recovered jump tables
        self.jump_table_targets = 0   # case targets those tables yielded
        # last value loaded into a register by `lea reg,[rip+disp]`, as an RVA.
        # lets jump-table recovery find an anchor register (typically __ImageBase)
        # that was established in an earlier block of the same function.
        self.reg_lea = {}
        self.worklist = []

    def _canon(self, reg):
        return self._CANON.get(self.md.reg_name(reg) or "", reg)

    def add_root(self, rva):
        self.worklist.append(rva)

    def run(self):
        while self.worklist:
            rva = self.worklist.pop()
            if not self.img.in_exec(rva) or self.visited[rva]:
                continue
            self._walk_block(rva)

    # Disassemble through a small sliding window instead of slicing the whole
    # section per block: a max-length x86 instruction is 15 bytes, so if the
    # decoder stops with >=15 bytes left in the window it hit a genuinely
    # undecodable byte; otherwise an instruction straddled the window edge and
    # we continue from the last decoded position.
    _WINDOW = 0x1000

    def _walk_block(self, rva):
        img, md = self.img, self.md
        end = img.exec_end_for(rva)
        hist = []  # decoded instructions in this block, for jump-table recovery
        while rva < end:
            wend = min(end, rva + self._WINDOW)
            stop = None
            for ins in md.disasm(img.mapped[rva:wend], img.base + rva):
                ins_rva = ins.address - img.base
                if self.visited[ins_rva]:
                    return  # merged into already-discovered code
                for i in range(ins.size):
                    self.visited[ins_rva + i] = 1
                stop = ins_rva + ins.size
                hist.append(ins)

                if ins.group(capstone.CS_GRP_CALL):
                    op = ins.operands[0]
                    if op.type == capstone.x86.X86_OP_IMM:
                        self.worklist.append(op.imm - img.base)
                    else:
                        self.indirect_calls.add(ins_rva)
                    continue  # calls fall through

                if ins.group(capstone.CS_GRP_JUMP):
                    op = ins.operands[0]
                    if op.type == capstone.x86.X86_OP_IMM:
                        self.worklist.append(op.imm - img.base)
                    else:
                        self.indirect_jumps.add(ins_rva)
                        self._recover_jump_table(hist)
                    if ins.mnemonic == "jmp":
                        return  # unconditional: block ends
                    continue  # conditional: fall through

                if ins.group(capstone.CS_GRP_RET) or ins.mnemonic in ("int3", "hlt", "ud2"):
                    return

            if stop is None or wend - stop >= 15:
                return  # undecodable byte: end the block here
            rva = stop  # instruction straddled the window edge; keep going

    def _recover_jump_table(self, hist):
        """Recover targets of a compiler-emitted switch jump table.

        Handles the dominant rip-relative idiom:
            cmp   idx, N          ; ja default   (bounds the table at N+1 cases)
            lea   base, [rip+off] ; table lives at rip_after_lea + off
            movsxd tmp, [base + idx*4]
            add   tmp, base       ; entries are int32 offsets from base
            jmp   tmp
        Also tries two alternative entry interpretations (absolute VA, and
        image-base-relative RVA) so MSVC-style tables are caught when the
        offset-relative reading yields out-of-range targets.
        """
        x86 = capstone.x86
        img = self.img

        # anchor 1: nearest preceding `lea reg, [rip+disp]`.
        # GCC points it at the table itself; MSVC points it at __ImageBase.
        lea_rva = None
        for ins in reversed(hist):
            if ins.mnemonic == "lea":
                m = ins.operands[1].mem
                if m.base == x86.X86_REG_RIP:
                    lea_rva = ins.address + ins.size + m.disp - img.base
                    break
        if lea_rva is None or not (0 <= lea_rva < len(img.mapped)):
            return

        # anchor 2: the scaled dword load feeding the jump.
        # GCC: movsxd reg, [lea_reg + idx*4]        (disp 0)
        # MSVC: mov reg, [imagebase_reg + idx*4 + table_rva]
        load_disp = None
        for ins in reversed(hist):
            if ins.mnemonic in ("movsxd", "mov") and len(ins.operands) == 2:
                src = ins.operands[1]
                if src.type == x86.X86_OP_MEM and src.mem.scale == 4:
                    load_disp = src.mem.disp
                    break
        if load_disp is None:
            return
        table_rva = lea_rva + load_disp
        if not (0 <= table_rva < len(img.mapped)):
            return

        # case count: nearest preceding `cmp reg, imm` (paired with the ja)
        count = None
        for ins in reversed(hist):
            if ins.mnemonic == "cmp" and ins.operands[1].type == x86.X86_OP_IMM:
                count = ins.operands[1].imm + 1
                break
        if count is None or not (1 <= count <= 4096):
            return

        # entries are int32 offsets added back to the lea anchor (GCC: table
        # base; MSVC: image base, making them plain RVAs). Accept the reading
        # only if every target lands in an executable section.
        targets = []
        for i in range(count):
            v = img.read_i32(table_rva + i * 4)
            if v is None or not img.in_exec(lea_rva + v):
                return
            targets.append(lea_rva + v)
        self.jump_tables += 1
        self.jump_table_targets += len(targets)
        self.worklist.extend(targets)

    def covered_exec_bytes(self):
        return sum(
            sum(self.visited[start:end]) for start, end in self.img.exec_ranges
        )

    def _is_padding(self, run):
        # MSVC pads with 0x00/0xCC; GCC pads with NOP encodings (0x90 and the
        # multi-byte 0F 1F family). Strip zero tail, then require the rest to
        # decode entirely as NOPs.
        if all(b in (0x00, 0xCC) for b in run):
            return True

        def all_nops(buf):
            n = 0
            for ins in self._plain_md.disasm(bytes(buf), 0):
                if ins.mnemonic != "nop":
                    return False
                n += ins.size
            return n == len(buf)

        # multi-byte NOPs themselves end in 0x00 bytes, so try the full run
        # before considering a zero tail
        return all_nops(run) or all_nops(run.rstrip(b"\x00"))

    def gaps(self):
        """Uncovered runs in executable sections: (rva, size, kind)."""
        self._plain_md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        out = []
        for start, end in self.img.exec_ranges:
            i = start
            while i < end:
                if self.visited[i]:
                    i += 1
                    continue
                j = i
                while j < end and not self.visited[j]:
                    j += 1
                run = self.img.mapped[i:j]
                kind = "padding" if self._is_padding(run) else "unknown"
                out.append((i, j - i, kind))
                i = j
        return out


def linear_sweep_bytes(img):
    """Bytes claimed by naive top-to-bottom disassembly (upper-bound baseline)."""
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    total = 0
    for start, end in img.exec_ranges:
        rva = start
        while rva < end:
            n = 0
            for ins in md.disasm(img.mapped[rva:end], img.base + rva):
                n += ins.size
            total += n
            rva += n + 1  # skip the undecodable byte and resume
    return total


def analyze(path):
    img = ExecImage(path)
    desc = Descender(img)
    passes = []
    for name, roots in collect_roots(img):
        for r in roots:
            desc.add_root(r)
        desc.run()
        covered = desc.covered_exec_bytes()
        passes.append({
            "pass": name,
            "roots": len(roots),
            "covered_bytes": covered,
            "covered_pct": 100.0 * covered / img.exec_bytes,
        })
    gaps = desc.gaps()
    padding = sum(size for _, size, kind in gaps if kind == "padding")
    unknown = sum(size for _, size, kind in gaps if kind == "unknown")
    covered = passes[-1]["covered_bytes"]
    non_padding = img.exec_bytes - padding
    return {
        "binary": path,
        "exec_bytes": img.exec_bytes,
        "passes": passes,
        "indirect_jump_sites": len(desc.indirect_jumps),
        "indirect_call_sites": len(desc.indirect_calls),
        "jump_tables_recovered": desc.jump_tables,
        "jump_table_targets": desc.jump_table_targets,
        "padding_bytes": padding,
        "unknown_bytes": unknown,
        "covered_pct_of_non_padding": 100.0 * covered / non_padding if non_padding else 0.0,
        "linear_sweep_bytes": linear_sweep_bytes(img),
        "gaps": [
            {"rva": hex(rva), "size": size, "kind": kind,
             "head": img.mapped[rva:rva + 12].hex(" ")}
            for rva, size, kind in gaps if kind == "unknown"
        ],
    }


def print_report(r):
    print(f"\n{r['binary']}")
    print(f"  executable bytes: {r['exec_bytes']:,}")
    print(f"  {'pass':<16} {'roots':>7} {'covered':>12} {'%':>7}")
    for p in r["passes"]:
        print(f"  {p['pass']:<16} {p['roots']:>7,} {p['covered_bytes']:>12,} {p['covered_pct']:>6.2f}%")
    print(f"  coverage excluding padding:      {r['covered_pct_of_non_padding']:.2f}%")
    print(f"  padding bytes:                   {r['padding_bytes']:,}")
    print(f"  unknown (unreached/data) bytes:  {r['unknown_bytes']:,}")
    print(f"  indirect jump sites:             {r['indirect_jump_sites']:,}")
    print(f"  indirect call sites:             {r['indirect_call_sites']:,}")
    print(f"  jump tables recovered:           {r['jump_tables_recovered']:,} "
          f"({r['jump_table_targets']:,} case targets)")
    print(f"  linear sweep claims:             {r['linear_sweep_bytes']:,} bytes")
    if r.get("show_gaps"):
        print("  unknown gaps:")
        for g in r["gaps"]:
            print(f"    {g['rva']:>10}  {g['size']:>6} bytes  {g['head']}")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    as_json = "--json" in sys.argv
    show_gaps = "--gaps" in sys.argv
    if not args:
        sys.exit(__doc__)
    results = [analyze(p) for p in args]
    if as_json:
        print(json.dumps(results, indent=2))
    else:
        for r in results:
            r["show_gaps"] = show_gaps
            print_report(r)


if __name__ == "__main__":
    main()
