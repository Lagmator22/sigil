#!/usr/bin/env python3
"""
SIGIL3 lifter: x86-64 machine code from a Mach-O executable -> pure-data micro-op
program (.sg3).

  lift_x64.py suite_x86 -o suite.sg3 [--entries k_a,k_b | --prefix _k_]
                        [--stats-json out.json] [--dump]

It reads the *exact bytes* the x86_64 executable contains (the same file Rosetta 2
runs), recursive-descends from every requested entry symbol through direct calls
and jumps, recovers compiler-emitted jump tables, and emits fixed-width micro-op
records (layout: interp/sigil_semantics.h `sg_insn`; ids: interp/sigil_ops.def;
spec: ir/SIGIL_IR.md section SIGIL3).

Invariant: anything not modelled becomes an explicit UNSUP record that aborts the
interpreter with a message at the point it would execute. Nothing is dropped
silently. (NOPs are the only instructions emitted as zero records; they have no
architectural effect.)
"""
import argparse
import bisect
import collections
import json
import os
import re
import struct
import sys

import capstone
from capstone import x86

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from macho import MachO  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OPS_DEF = os.path.join(HERE, "..", "interp", "sigil_ops.def")


def load_ops():
    src = open(OPS_DEF).read()
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    names = re.findall(r"\bSG[WC]?\((\w+)\)", src)
    kinds = {}
    for m in re.finditer(r"\b(SG[WC]?)\((\w+)\)", src):
        kinds[m.group(2)] = m.group(1)
    return {n: i for i, n in enumerate(names)}, kinds


OPID, OPKIND = load_ops()
F_DISP_RELOC, F_IMM_RELOC = 1, 2
R_ZERO, R_T0 = 16, 17

# ---- register tables ----------------------------------------------------
GPR = {}   # name -> (index, width)
for i, (q, d, w, b) in enumerate([("rax", "eax", "ax", "al"), ("rcx", "ecx", "cx", "cl"),
                                  ("rdx", "edx", "dx", "dl"), ("rbx", "ebx", "bx", "bl"),
                                  ("rsp", "esp", "sp", "spl"), ("rbp", "ebp", "bp", "bpl"),
                                  ("rsi", "esi", "si", "sil"), ("rdi", "edi", "di", "dil")]):
    GPR[q], GPR[d], GPR[w], GPR[b] = (i, 8), (i, 4), (i, 2), (i, 1)
for i in range(8, 16):
    GPR[f"r{i}"], GPR[f"r{i}d"], GPR[f"r{i}w"], GPR[f"r{i}b"] = (i, 8), (i, 4), (i, 2), (i, 1)
for k, n in enumerate(("ah", "ch", "dh", "bh")):
    GPR[n] = (24 + k, 1)
XMM = {f"xmm{i}": i for i in range(16)}

CC = {"o": 0, "no": 1, "b": 2, "c": 2, "nae": 2, "ae": 3, "nb": 3, "nc": 3, "e": 4, "z": 4,
      "ne": 5, "nz": 5, "be": 6, "na": 6, "a": 7, "nbe": 7, "s": 8, "ns": 9, "p": 10, "pe": 10,
      "np": 11, "po": 11, "l": 12, "nge": 12, "ge": 13, "nl": 13, "le": 14, "ng": 14, "g": 15, "nle": 15}


class Rec:
    __slots__ = ("op", "w", "w2", "cc", "d", "s", "base", "idx", "scale", "flags",
                 "tgt", "disp", "imm", "tgt_va", "ret_va", "table", "va", "txt")

    def __init__(self, op, w=0, w2=0, cc=0, d=0, s=0, base=R_ZERO, idx=R_ZERO, scale=1,
                 flags=0, tgt=-1, disp=0, imm=0):
        self.op, self.w, self.w2, self.cc, self.d, self.s = op, w, w2, cc, d, s
        self.base, self.idx, self.scale, self.flags = base, idx, scale, flags
        self.tgt, self.disp, self.imm = tgt, disp, imm
        self.tgt_va = None   # unresolved branch target VA
        self.ret_va = None   # return-address VA for calls
        self.table = None
        self.va = 0
        self.txt = ""


class Unsup(Exception):
    pass


class Program:
    def __init__(self, path, entries_prefix="_k_", entries=None):
        self.m = MachO(path)
        if self.m.cputype != 0x01000007:
            raise SystemExit("error: not an x86_64 Mach-O")
        self.text_lo, tsize = self.m.text_section()
        self.text_hi = self.text_lo + tsize
        self.image = {}
        for s in self.m.loadable():
            self.image[s.vmaddr] = bytearray(self.m.seg_bytes(s))
        # apply dyld chained fixups: slots now hold plain preferred-base VAs; the loader
        # re-bases every listed slot by the image delta (a pure data relocation).
        self.rebases, self.binds = self.m.chained_fixups()
        for slot, target in self.rebases:
            for base, data in self.image.items():
                if base <= slot < base + len(data):
                    struct.pack_into("<Q", data, slot - base, target)
                    break
        self.md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self.md.detail = True
        if entries:
            self.entries = {}
            for e in entries:
                nm = e if e in self.m.symbols else "_" + e
                if nm not in self.m.symbols:
                    raise SystemExit(f"error: no symbol {e}")
                self.entries[nm] = self.m.symbols[nm]
        else:
            self.entries = {k: v for k, v in self.m.symbols.items() if k.startswith(entries_prefix)}
        self.insns = {}        # va -> CsInsn
        self.owner = {}        # va -> function entry va
        self.tables = []       # list of list[va]
        self.table_of = {}     # jmp va -> table id
        self.unrec_ind = []    # indirect jumps with no recovered table
        self.table_ranges = [] # (start, end) VA ranges of recovered jump-table data
        self.addr_taken = set()  # text addresses whose address is taken by `lea r,[rip+X]`
        self.extra_roots = []
        for _, tgt in self.rebases:      # code pointers found in relocated data (function/label address tables)
            if self.in_text(tgt):
                self.addr_taken.add(tgt)

    def read(self, va, n):
        for base, d in self.image.items():
            if base <= va < base + len(d):
                return d[va - base:va - base + n]
        return b""

    def in_text(self, va):
        return self.text_lo <= va < self.text_hi

    # ---- discovery ---------------------------------------------------------
    def discover(self):
        work = [(va, va) for va in self.entries.values()] + [(va, va) for va in self.extra_roots]
        while True:
            self.drain(work)
            # address-taken code (function pointers, label addresses): `lea r,[rip+X]` with
            # X in __text. Skip jump-table data and anything mid-instruction.
            new = []
            for x in sorted(self.addr_taken):
                if x in self.insns or any(a <= x < b for a, b in self.table_ranges):
                    continue
                if any(a < x < a + i.size for a, i in self.insns.items() if i is not None and a < x < a + 15):
                    continue
                new.append((x, x))
            if not new:
                break
            work = new
            self.addr_taken -= {x for x, _ in new}
        self.check_no_overlap()

    def drain(self, work):
        while work:
            va, own = work.pop()
            hist = []
            while self.in_text(va) and va not in self.insns:
                code = self.read(va, 16)
                ins = next(self.md.disasm(code, va), None)
                if ins is None:
                    self.insns[va] = None          # undecodable -> UNSUP at lift time
                    break
                self.insns[va] = ins
                self.owner[va] = own
                hist.append(ins)
                m = ins.mnemonic
                if m == "lea" and len(ins.operands) == 2 and ins.operands[1].type == x86.X86_OP_MEM:
                    mm = ins.operands[1].mem
                    if mm.base and self.md.reg_name(mm.base) == "rip" and not mm.index:
                        x = ins.address + ins.size + mm.disp
                        if self.in_text(x):
                            self.addr_taken.add(x)
                if m in ("ret", "ud2", "hlt", "int3"):
                    break
                is_j = ins.group(capstone.CS_GRP_JUMP)
                is_c = ins.group(capstone.CS_GRP_CALL)
                if is_j or is_c:
                    o = ins.operands[0] if ins.operands else None
                    if o is not None and o.type == x86.X86_OP_IMM:
                        if self.in_text(o.imm):
                            work.append((o.imm, o.imm if is_c else own))
                    elif m == "jmp":
                        tbl = self.recover_table(ins, hist, own)
                        if tbl is not None:
                            self.table_of[va] = len(self.tables)
                            self.tables.append(tbl)
                            for t in tbl:
                                work.append((t, own))
                        else:
                            self.unrec_ind.append(va)
                    if m == "jmp":
                        break
                va += ins.size

    def check_no_overlap(self):
        """Integrity: no decoded instruction may start inside another one. A violation
        means a bad jump table / branch target dragged the decoder out of sync."""
        starts = sorted(a for a, i in self.insns.items() if i is not None)
        for a, b in zip(starts, starts[1:]):
            if a + self.insns[a].size > b:
                raise SystemExit(f"lift error: overlapping decode at 0x{a:x} / 0x{b:x} "
                                 f"(bad jump-table recovery or branch target)")

    def recover_table(self, jmp, hist, own):
        """clang/gcc x86-64 switch idiom:
              [cmp idx, N ; ja default]  ...  lea B,[rip+T]  ...
              movslq (B,idx,4), R ; add B, R ; jmp *R
        Entries are int32 offsets relative to B. Returns case-target VAs or None."""
        o = jmp.operands[0]
        if o.type != x86.X86_OP_REG:
            return None
        R = self.md.reg_name(o.reg)
        # find `add R, B` then `movsxd R, [B + idx*4 + disp]` going backwards
        B = None
        stage = 0
        disp = 0
        scale = 1
        for ins in reversed(hist[:-1][-10:]):
            ops = ins.operands
            if stage == 0 and ins.mnemonic == "add" and len(ops) == 2 and ops[0].type == x86.X86_OP_REG \
                    and ops[1].type == x86.X86_OP_REG and self.md.reg_name(ops[0].reg) == R:
                B = self.md.reg_name(ops[1].reg)
                stage = 1
            elif stage == 1 and ins.mnemonic == "movsxd" and ops[0].type == x86.X86_OP_REG \
                    and self.md.reg_name(ops[0].reg) == R and ops[1].type == x86.X86_OP_MEM:
                mem = ops[1].mem
                if mem.base and self.md.reg_name(mem.base) == B and mem.index and mem.scale == 4:
                    disp = mem.disp
                    stage = 2
                    break
        if stage != 2:
            return None
        # locate `lea B,[rip+T]` : nearest earlier decoded instruction of this function
        addrs = sorted(a for a, i in self.insns.items() if i is not None and self.owner.get(a) == own and a < jmp.address)
        base_va = None
        for a in reversed(addrs):
            i = self.insns[a]
            if i.mnemonic == "lea" and i.operands[0].type == x86.X86_OP_REG \
                    and self.md.reg_name(i.operands[0].reg) == B and i.operands[1].type == x86.X86_OP_MEM \
                    and i.operands[1].mem.base and self.md.reg_name(i.operands[1].mem.base) == "rip":
                base_va = i.address + i.size + i.operands[1].mem.disp
                break
        if base_va is None:
            return None
        # bound: nearest `cmp reg, imm` followed (within 4 instructions, no other flag
        # writer in between) by ja/jae. Unbounded tables are NOT guessed at.
        count = None
        FLAG_SAFE = ("mov", "movabs", "lea", "movzx", "movsxd", "movsx", "nop")
        for k in range(len(addrs) - 1, max(len(addrs) - 28, -1), -1):
            i = self.insns[addrs[k]]
            if i.mnemonic == "cmp" and len(i.operands) == 2 and i.operands[1].type == x86.X86_OP_IMM \
                    and i.operands[0].type == x86.X86_OP_REG:
                for j in range(k + 1, min(k + 9, len(addrs))):
                    nx = self.insns[addrs[j]]
                    if nx.mnemonic == "ja":
                        count = i.operands[1].imm + 1
                    elif nx.mnemonic == "jae":
                        count = i.operands[1].imm
                    if count is not None or nx.mnemonic not in FLAG_SAFE:
                        break
                if count is not None:
                    break
        if count is None or not (0 < count <= 4096):
            self.table_ranges.append((base_va, base_va + 4))   # data, never an address-taken root
            return None
        tbl = []
        ent = base_va + disp
        for k in range(count):
            raw = self.read(ent + 4 * k, 4)
            if len(raw) < 4:
                return None
            t = base_va + struct.unpack("<i", raw)[0]
            if not self.in_text(t):
                self.table_ranges.append((base_va, base_va + 4))
                return None          # a bounded table must be fully valid
            tbl.append(t)
        self.table_ranges.append((base_va, ent + 4 * count))
        return tbl

    # ---- lifting -----------------------------------------------------------
    def reg(self, op):
        n = self.md.reg_name(op.reg)
        if n in GPR:
            return GPR[n]
        if n in XMM:
            return (XMM[n], 16)
        raise Unsup(f"register {n}")

    def mem(self, ins, op, rec):
        mm = op.mem
        if mm.segment != 0:
            raise Unsup("segment override")
        if ins.prefix[3] == 0x67:
            raise Unsup("32-bit address size")
        rec.scale = mm.scale or 1
        rec.idx = R_ZERO
        rec.base = R_ZERO
        if mm.base:
            n = self.md.reg_name(mm.base)
            if n == "rip":
                rec.disp = ins.address + ins.size + mm.disp
                rec.flags |= F_DISP_RELOC
            else:
                rec.base = GPR[n][0]
                rec.disp = mm.disp
        else:
            rec.disp = mm.disp
        if mm.index:
            n = self.md.reg_name(mm.index)
            rec.idx = GPR[n][0]
        if rec.base >= 24 or rec.idx >= 24:
            raise Unsup("bad address register")

    def lift(self, ins):
        """Return a list of Rec for one instruction (may raise Unsup)."""
        m = ins.mnemonic
        ops = ins.operands
        R = lambda o: self.reg(o)            # noqa: E731
        kind = lambda o: {x86.X86_OP_REG: "r", x86.X86_OP_IMM: "i", x86.X86_OP_MEM: "m"}[o.type]  # noqa: E731
        out = []

        def mk(name, **kw):
            r = Rec(OPID[name], **kw)
            out.append(r)
            return r

        if m.startswith("nop") or m in ("endbr64", "pause"):
            return []
        if m == "ret":
            if ops:
                raise Unsup("ret imm")
            mk("RET")
            return out
        if m == "leave":
            mk("LEAVE")
            return out
        # ---- control flow
        if m == "jmp" or m == "call":
            o = ops[0]
            if o.type == x86.X86_OP_IMM:
                r = mk("JMP" if m == "jmp" else "CALL_D")
                r.tgt_va = o.imm
                if m == "call":
                    r.ret_va = ins.address + ins.size
                    r.imm = r.ret_va
                    r.flags |= F_IMM_RELOC
            elif o.type == x86.X86_OP_REG:
                r = mk("JMP_IND_R" if m == "jmp" else "CALL_IND_R", s=R(o)[0])
                if m == "call":
                    r.ret_va = ins.address + ins.size
                    r.imm = r.ret_va
                    r.flags |= F_IMM_RELOC
            else:
                r = mk("JMP_IND_M" if m == "jmp" else "CALL_IND_M")
                self.mem(ins, o, r)
                if m == "call":
                    r.ret_va = ins.address + ins.size
                    r.imm = r.ret_va
                    r.flags |= F_IMM_RELOC
            return out
        if m[0] == "j" and m[1:] in CC:
            r = mk("JCC", cc=CC[m[1:]])
            r.tgt_va = ops[0].imm
            return out
        # ---- moves
        if m in ("mov", "movabs"):
            d, s_ = ops
            w = d.size
            if kind(d) == "r" and kind(s_) == "r":
                mk("MOV_RR", w=w, d=R(d)[0], s=R(s_)[0])
            elif kind(d) == "r" and kind(s_) == "i":
                mk("MOV_RI", w=w, d=R(d)[0], imm=s_.imm)
            elif kind(d) == "r" and kind(s_) == "m":
                r = mk("LOAD", w=w, d=R(d)[0]); self.mem(ins, s_, r)
            elif kind(d) == "m" and kind(s_) == "r":
                r = mk("STORE", w=w, s=R(s_)[0]); self.mem(ins, d, r)
            elif kind(d) == "m" and kind(s_) == "i":
                r = mk("STORE_I", w=w, imm=s_.imm); self.mem(ins, d, r)
            else:
                raise Unsup("mov form")
            return out
        if m in ("movzx", "movsx", "movsxd"):
            d, s_ = ops
            base = "MOVZX" if m == "movzx" else "MOVSX"
            if kind(s_) == "r":
                mk(base + "_RR", w=s_.size, w2=d.size, d=R(d)[0], s=R(s_)[0])
            else:
                r = mk(base + "_LD", w=s_.size, w2=d.size, d=R(d)[0]); self.mem(ins, s_, r)
            return out
        if m == "cdqe":
            mk("MOVSX_RR", w=4, w2=8, d=0, s=0); return out
        if m == "cwde":
            mk("MOVSX_RR", w=2, w2=4, d=0, s=0); return out
        if m == "cbw":
            mk("MOVSX_RR", w=1, w2=2, d=0, s=0); return out
        if m in ("cwd", "cdq", "cqo"):
            mk("CDQ", w={"cwd": 2, "cdq": 4, "cqo": 8}[m]); return out
        if m == "lea":
            d, s_ = ops
            if d.size not in (2, 4, 8):
                raise Unsup("lea size")
            r = mk("LEA", w=d.size, d=R(d)[0]); self.mem(ins, s_, r)
            return out
        if m == "xchg" and kind(ops[0]) == "r" and kind(ops[1]) == "r":
            mk("XCHG_RR", w=ops[0].size, d=R(ops[0])[0], s=R(ops[1])[0]); return out
        if m == "bswap":
            mk("BSWAP", w=ops[0].size, d=R(ops[0])[0]); return out
        if m.startswith("cmov") and m[4:] in CC:
            d, s_ = ops
            if kind(s_) == "r":
                mk("CMOV_RR", w=d.size, cc=CC[m[4:]], d=R(d)[0], s=R(s_)[0])
            else:
                r = mk("CMOV_LD", w=d.size, cc=CC[m[4:]], d=R(d)[0]); self.mem(ins, s_, r)
            return out
        if m.startswith("set") and m[3:] in CC:
            d = ops[0]
            if kind(d) == "r":
                mk("SETCC_R", w=1, cc=CC[m[3:]], d=R(d)[0])
            else:
                r = mk("SETCC_M", w=1, cc=CC[m[3:]]); self.mem(ins, d, r)
            return out
        if m == "push":
            o = ops[0]
            if kind(o) == "r":
                mk("PUSH_R", w=8, d=R(o)[0])
            elif kind(o) == "i":
                mk("PUSH_I", w=8, imm=o.imm)
            else:
                raise Unsup("push mem")
            return out
        if m == "pop":
            o = ops[0]
            if kind(o) != "r":
                raise Unsup("pop mem")
            mk("POP_R", w=8, d=R(o)[0]); return out
        # ---- ALU
        if m in ("add", "or", "adc", "sbb", "and", "sub", "xor", "cmp", "test"):
            K = m.upper()
            a, b = ops
            w = a.size
            if kind(a) == "r" and kind(b) == "r":
                mk(f"{K}_RR", w=w, d=R(a)[0], s=R(b)[0])
            elif kind(a) == "r" and kind(b) == "i":
                mk(f"{K}_RI", w=w, d=R(a)[0], imm=b.imm)
            elif kind(a) == "r" and kind(b) == "m":
                r = mk(f"{K}_RM", w=w, d=R(a)[0]); self.mem(ins, b, r)
            elif kind(a) == "m" and kind(b) == "r":
                r = mk(f"{K}_MR", w=w, s=R(b)[0]); self.mem(ins, a, r)
            elif kind(a) == "m" and kind(b) == "i":
                r = mk(f"{K}_MI", w=w, imm=b.imm); self.mem(ins, a, r)
            else:
                raise Unsup("alu form")
            return out
        if m in ("not", "neg", "inc", "dec"):
            o = ops[0]
            if kind(o) == "r":
                mk(f"{m.upper()}_R", w=o.size, d=R(o)[0])
            else:
                r = mk(f"{m.upper()}_M", w=o.size); self.mem(ins, o, r)
            return out
        if m in ("shl", "sal", "shr", "sar", "rol", "ror"):
            K = {"sal": "SHL"}.get(m, m.upper())
            a = ops[0]
            if len(ops) == 1:
                cnt, by = 1, "I"
            elif ops[1].type == x86.X86_OP_IMM:
                cnt, by = ops[1].imm & 0xff, "I"
            elif ops[1].type == x86.X86_OP_REG and self.md.reg_name(ops[1].reg) == "cl":
                cnt, by = 0, "C"
            else:
                raise Unsup("shift count")
            if kind(a) == "r":
                mk(f"{K}_R{by}", w=a.size, d=R(a)[0], imm=cnt)
            else:
                r = mk(f"{K}_M{by}", w=a.size, imm=cnt); self.mem(ins, a, r)
            return out
        if m in ("mul", "imul", "div", "idiv") and len(ops) == 1:
            o = ops[0]
            K = {"mul": "MUL", "imul": "IMUL1", "div": "DIV", "idiv": "IDIV"}[m]
            if kind(o) == "r":
                mk(f"{K}_R", w=o.size, s=R(o)[0])
            else:
                r = mk(f"{K}_M", w=o.size); self.mem(ins, o, r)
            return out
        if m == "imul":
            if len(ops) == 2:
                d, s_ = ops
                if kind(s_) == "r":
                    mk("IMUL_RR", w=d.size, d=R(d)[0], s=R(s_)[0])
                else:
                    r = mk("IMUL_RM", w=d.size, d=R(d)[0]); self.mem(ins, s_, r)
            else:
                d, s_, im = ops
                if kind(s_) == "r":
                    mk("IMUL_RRI", w=d.size, d=R(d)[0], s=R(s_)[0], imm=im.imm)
                else:
                    r = mk("IMUL_RMI", w=d.size, d=R(d)[0], imm=im.imm); self.mem(ins, s_, r)
            return out
        # ---- SSE
        if m in ("movsd", "movq", "movss", "movd") and len(ops) == 2:
            d, s_ = ops
            kd, ks = kind(d), kind(s_)
            xd = kd == "r" and self.md.reg_name(d.reg) in XMM
            xs = ks == "r" and self.md.reg_name(s_.reg) in XMM
            if m in ("movsd", "movq") and xd and ks == "m" and (m == "movq" or s_.size == 8):
                r = mk("MOVSD_LD", d=R(d)[0]); self.mem(ins, s_, r); return out
            if m in ("movsd", "movq") and kd == "m" and xs:
                r = mk("MOVSD_ST", s=R(s_)[0]); self.mem(ins, d, r); return out
            if m == "movsd" and xd and xs:
                mk("MOVSD_RR", d=R(d)[0], s=R(s_)[0]); return out
            if m == "movq" and xd and ks == "r" and not xs:
                mk("MOVQ_XR", d=R(d)[0], s=R(s_)[0]); return out
            if m == "movq" and xs and kd == "r" and not xd:
                mk("MOVQ_RX", d=R(d)[0], s=R(s_)[0]); return out
            if m == "movd" and xd and ks == "r" and not xs:
                mk("MOVD_XR", d=R(d)[0], s=R(s_)[0]); return out
            if m == "movd" and xs and kd == "r" and not xd:
                mk("MOVD_RX", d=R(d)[0], s=R(s_)[0]); return out
            raise Unsup(f"{m} form")
        if m in ("movaps", "movapd", "movups", "movupd", "movdqa", "movdqu"):
            d, s_ = ops
            if kind(d) == "r" and kind(s_) == "r":
                mk("MOV128_RR", d=R(d)[0], s=R(s_)[0])
            elif kind(d) == "r":
                r = mk("MOV128_LD", d=R(d)[0]); self.mem(ins, s_, r)
            else:
                r = mk("MOV128_ST", s=R(s_)[0]); self.mem(ins, d, r)
            return out
        fp2 = {"addsd": "ADDSD", "subsd": "SUBSD", "mulsd": "MULSD", "divsd": "DIVSD",
               "minsd": "MINSD", "maxsd": "MAXSD", "sqrtsd": "SQRTSD",
               "ucomisd": "UCOMISD", "comisd": "UCOMISD",
               "andpd": "ANDPD", "andps": "ANDPD", "pand": "ANDPD",
               "andnpd": "ANDNPD", "andnps": "ANDNPD", "pandn": "ANDNPD",
               "orpd": "ORPD", "orps": "ORPD", "por": "ORPD",
               "xorpd": "XORPD", "xorps": "XORPD", "pxor": "XORPD"}
        if m in fp2:
            d, s_ = ops
            K = fp2[m]
            if kind(s_) == "r":
                mk(f"{K}_RR", d=R(d)[0], s=R(s_)[0])
            else:
                if m.endswith("sd") and s_.size != 8:
                    raise Unsup("fp mem size")
                r = mk(f"{K}_RM", d=R(d)[0]); self.mem(ins, s_, r)
            return out
        if m == "cvtsi2sd":
            d, s_ = ops
            if kind(s_) == "r":
                mk("CVTSI2SD_R", w=s_.size, d=R(d)[0], s=R(s_)[0])
            else:
                r = mk("CVTSI2SD_M", w=s_.size, d=R(d)[0]); self.mem(ins, s_, r)
            return out
        if m == "cvttsd2si":
            d, s_ = ops
            if kind(s_) == "r":
                mk("CVTTSD2SI_R", w=d.size, d=R(d)[0], s=R(s_)[0])
            else:
                r = mk("CVTTSD2SI_M", w=d.size, d=R(d)[0]); self.mem(ins, s_, r)
            return out
        raise Unsup(f"unmodelled instruction {m}")

    def build(self):
        self.discover()
        recs = []
        addr2idx = {}
        self.strs = []
        order = sorted(self.insns)
        for va in order:
            ins = self.insns[va]
            addr2idx[va] = len(recs)
            if ins is None:
                r = Rec(OPID["UNSUP"])
                r.txt = "undecodable bytes at 0x%x" % va
                r.va = va
                recs.append(r)
                continue
            try:
                rs = self.lift(ins)
            except (Unsup, KeyError, IndexError) as e:
                r = Rec(OPID["UNSUP"])
                r.txt = f"UNSUP {ins.mnemonic} {ins.op_str} ({e})"
                rs = [r]
            for r in rs:
                r.va = va
                if not r.txt:
                    r.txt = f"{ins.mnemonic} {ins.op_str}"
                recs.append(r)
        # a trailing x86 instruction that emitted zero records (nop) points past the end: add guard
        guard = Rec(OPID["UNSUP"]); guard.txt = "fell off end of lifted code"; guard.va = 0
        recs.append(guard)
        # resolve branch targets
        for r in recs:
            if r.tgt_va is not None:
                if r.tgt_va in addr2idx and r.op in (OPID["JMP"], OPID["JCC"], OPID["CALL_D"]):
                    r.tgt = addr2idx[r.tgt_va]
                else:
                    name = [k for k, v in OPID.items() if v == r.op][0]
                    r.op = OPID["UNSUP"]
                    r.txt = f"UNSUP {name} to non-lifted target 0x{r.tgt_va:x}"
            elif r.op in (OPID["JMP_IND_R"], OPID["JMP_IND_M"]):
                r.tgt = self.table_of.get(r.va, -1)
        self.recs, self.addr2idx = recs, addr2idx
        self.tables_idx = [[addr2idx[t] for t in tb if t in addr2idx] for tb in self.tables]
        return recs

    # ---- static statistics ------------------------------------------------
    def reach_stats(self):
        """Per entry: reachable static micro-ops, x86 insns and UNSUP count."""
        succ_cache = {}
        n = len(self.recs)
        names = {v: k for k, v in OPID.items()}

        def succ(i):
            r = self.recs[i]
            nm = names[r.op]
            out = []
            if nm in ("JMP",):
                out.append(r.tgt)
            elif nm == "JCC":
                out += [r.tgt, i + 1]
            elif nm == "CALL_D":
                out += [r.tgt, i + 1]
            elif nm in ("JMP_IND_R", "JMP_IND_M"):
                if r.tgt >= 0:
                    out += self.tables_idx[r.tgt]
            elif nm in ("CALL_IND_R", "CALL_IND_M"):
                out.append(i + 1)
            elif nm in ("RET", "UNSUP"):
                pass
            else:
                out.append(i + 1)
            return [x for x in out if 0 <= x < n]

        res = {}
        for name, va in self.entries.items():
            seen, st = set(), [self.addr2idx[va]]
            while st:
                i = st.pop()
                if i in seen:
                    continue
                seen.add(i)
                st.extend(succ(i))
            uns = sum(1 for i in seen if self.recs[i].op == OPID["UNSUP"])
            x86s = len({self.recs[i].va for i in seen})
            res[name] = {"micro_ops": len(seen), "x86_insns": x86s, "unsup": uns}
        return res

    # ---- serialisation ----------------------------------------------------
    def write(self, path):
        recs = self.recs
        b = bytearray()
        # strings: UNSUP messages
        strs = []
        for r in recs:
            if r.op == OPID["UNSUP"]:
                r.imm = len(strs)
                strs.append(f"0x{r.va:x}: {r.txt}")
                r.flags &= ~F_IMM_RELOC
        lo = min(s.vmaddr for s in self.m.loadable())
        hi = max(s.vmaddr + s.vmsize for s in self.m.loadable())
        b += b"SIGIL3\0\0"
        b += struct.pack("<IIIIIII", 3, len(recs), len(self.entries), len(self.m.loadable()),
                         len(self.tables_idx), len(strs), len(self.addr2idx))
        b += struct.pack("<QQQQ", lo, hi, self.text_lo, self.text_hi)
        for r in recs:
            imm = r.imm
            imm = imm - (1 << 64) if imm >= (1 << 63) else imm
            b += struct.pack("<HBBBBBBBBBBiqq", r.op, r.w, r.w2, r.cc, r.d, r.s, r.base, r.idx,
                             r.scale, r.flags, 0, r.tgt, r.disp, imm)
        for r in recs:
            b += struct.pack("<Q", r.va)
        for nm, va in sorted(self.entries.items(), key=lambda kv: kv[1]):
            nb = nm.lstrip("_").encode()
            b += struct.pack("<I", len(nb)) + nb + struct.pack("<I", self.addr2idx[va])
        for s in self.m.loadable():
            data = bytes(self.image[s.vmaddr][:s.filesize])
            b += struct.pack("<QQQ", s.vmaddr, s.vmsize, len(data)) + data
        b += struct.pack("<I", len(self.rebases))
        for slot, _ in self.rebases:
            b += struct.pack("<Q", slot)
        b += struct.pack("<I", len(self.binds))
        for slot, ordinal in self.binds:
            b += struct.pack("<QI", slot, ordinal)
        for tb in self.tables_idx:
            b += struct.pack("<I", len(tb)) + struct.pack(f"<{len(tb)}I", *tb)
        for s in strs:
            sb = s.encode()
            b += struct.pack("<I", len(sb)) + sb
        for va, idx in sorted(self.addr2idx.items()):
            b += struct.pack("<QI", va, idx)
        open(path, "wb").write(bytes(b))

    def dump(self, out):
        names = {v: k for k, v in OPID.items()}
        for i, r in enumerate(self.recs):
            f = []
            for k in ("w", "w2", "cc", "d", "s"):
                v = getattr(r, k)
                if v:
                    f.append(f"{k}={v}")
            if r.base != R_ZERO or r.idx != R_ZERO or r.disp or r.op in (OPID["LOAD"], OPID["STORE"]):
                f.append(f"[b={r.base} i={r.idx}*{r.scale} +{r.disp:#x}{'(rel)' if r.flags & 1 else ''}]")
            if r.imm:
                f.append(f"imm={r.imm:#x}")
            if r.tgt >= 0:
                f.append(f"tgt={r.tgt}")
            out.write(f"{i:6d} {r.va:#x} {names[r.op]:<12} {' '.join(f):<44} ; {r.txt}\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("binary")
    ap.add_argument("-o", "--out")
    ap.add_argument("--entries", help="comma-separated symbol names")
    ap.add_argument("--prefix", default="_k_")
    ap.add_argument("--roots", help="comma-separated extra root symbols (e.g. functions reached only indirectly)")
    ap.add_argument("--stats-json")
    ap.add_argument("--dump", help="write a human-readable listing to this file")
    a = ap.parse_args()
    p = Program(a.binary, a.prefix, a.entries.split(",") if a.entries else None)
    for r in (a.roots.split(",") if a.roots else []):
        p.extra_roots.append(p.m.symbols[r if r in p.m.symbols else "_" + r])
    p.build()
    st = p.reach_stats()
    if a.out:
        p.write(a.out)
    if a.stats_json:
        tot_unsup = sum(1 for r in p.recs if r.op == OPID["UNSUP"] and r.va)
        json.dump({"total_micro_ops": len(p.recs), "total_unsup": tot_unsup,
                   "jump_tables": len(p.tables), "unrecovered_indirect_jumps": [hex(x) for x in p.unrec_ind],
                   "kernels": {k.lstrip("_"): v for k, v in st.items()}}, open(a.stats_json, "w"), indent=1)
    if a.dump:
        with open(a.dump, "w") as f:
            p.dump(f)
    uns = collections.Counter(r.txt for r in p.recs if r.op == OPID["UNSUP"])
    sys.stderr.write(f"[lift_x64] {len(p.insns)} x86 insns -> {len(p.recs)} micro-ops, "
                     f"{len(p.tables)} jump tables, {sum(uns.values())} UNSUP records\n")
    for t, c in uns.most_common(20):
        sys.stderr.write(f"   UNSUP x{c}: {t}\n")


if __name__ == "__main__":
    main()
