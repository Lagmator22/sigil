# SIGIL Micro-op IR Specification

> Two formats coexist. **SIGIL1/SIGIL2** (text `.stp`, sections 1-8 below) is the legacy 32-bit register-only
> path used by `bench/run_difftest.sh`; it is unchanged. **SIGIL3** (binary `.sg3`, section 9) is the new
> format used by the realistic suite (`bench/suite/`); it is lifted from the x86_64 Mach-O by
> `analyzer/lift_x64.py` and executed by `interp/suite_sigil.cpp`.

Version: `SIGIL1` (matches the magic on line 1 of every `.stp` file).

This document specifies the **SIGIL micro-op IR**: the pure-data threaded-gadget
program that `analyzer/lift.py` produces and that the signed C++ interpreter
(`interp/sigil`) executes by direct threading. It is the contract between the
offline analyzer/optimizer and the on-device interpreter.

---

## 1. Rationale

SIGIL exists to run x86-64 code on a platform that forbids JIT (no runtime
`mmap(PROT_EXEC)`, no self-modified code pages). The trick is **"sign the
interpreter, not the code"**: all machine code lives in one pre-compiled,
code-signed interpreter that ships a fixed library of ARM gadgets. A program to
run is delivered as *data* — a table of micro-ops that the interpreter threads
through its gadgets. Nothing executable is ever created at runtime.

Three properties drive every design choice in the IR:

1. **Fixed-width records.** Every micro-op is exactly five integers
   `(op, dst, src, imm, target)`. Fixed width means the interpreter's inner loop
   never parses variable-length x86; it advances by one record and dispatches on
   `op`. This is what makes direct threading cheap.

2. **Dispatch-friendly opcodes.** `op` is a small dense integer (0..32 today).
   In the interpreter it indexes a jump table / array of gadget labels — one
   indirect branch per micro-op, the minimum a threaded interpreter can do.

3. **Flag-lazy semantics.** x86 flags are the single biggest tax on emulation:
   almost every ALU instruction writes six flags, almost none are read. SIGIL
   does not eagerly materialize a flags word. Flag-producing ops record just
   enough to answer the *one* conditional jump that consumes them, and the
   representation is chosen so that **compare-and-branch can later be fused into
   a single dispatch** (see §6). This is the central lever of the research
   thesis: speed comes from *offline* transformation of this table, not from a
   smarter runtime.

The load-bearing consequence: **branch targets are pre-resolved to program
indices, offline** (§5). The interpreter therefore never decodes an x86
instruction and never translates an address. It only reads data and jumps
through a gadget table. No JIT is required or possible.

---

## 2. Register model

- **16 general-purpose registers**, index `0..15`, in the canonical x86-64
  encoding order:

  | idx | reg | idx | reg | idx | reg | idx | reg |
  |----:|-----|----:|-----|----:|-----|----:|-----|
  | 0 | rax | 4 | rsp | 8  | r8  | 12 | r12 |
  | 1 | rcx | 5 | rbp | 9  | r9  | 13 | r13 |
  | 2 | rdx | 6 | rsi | 10 | r10 | 14 | r14 |
  | 3 | rbx | 7 | rdi | 11 | r11 | 15 | r15 |

  A register is a full 64-bit value. Sub-register names in the source x86 (`eax`,
  `ax`, `al`, `r8d`, …) all map to the same index; the *width* of the operation
  is carried by the micro-op, not the register field.

- **32-bit operations zero-extend to 64 bits.** This mirrors x86-64 semantics:
  any write to a 32-bit sub-register (`eax`, `r8d`, …) clears the upper 32 bits
  of the 64-bit register. The Phase-1 op set is 32-bit-dominant; every ALU/MOV
  micro-op writing a GP register is defined to compute a 32-bit result and
  zero-extend it into the 64-bit register file. (8/16-bit writes, which
  *preserve* the upper bits, are a known gap — see §7.)

- **Calling convention.** The Phase-1 kernels are Win64: the first integer
  argument arrives in `rcx` (index 1), the return value leaves in `rax`
  (index 0). The IR itself is convention-agnostic; this only affects how a
  harness sets up and reads registers around a `RET`.

---

## 3. Flags model

SIGIL tracks the outcome of the **most recent flag-setting micro-op** and
resolves conditional jumps against it. The observable flag state is the classic
x86 trio needed by the supported jumps:

- **ZF** — zero flag (result == 0)
- **SF** — sign flag (result < 0, i.e. bit 31 of the 32-bit result)
- **OF** — signed-overflow flag

CF/PF/AF are not modelled: no supported micro-op consumes them.

**Producers** (ops that set flags): `CMP_RI`, `CMP_RR`, `TEST_RR`, `ADD_*`,
`SUB_*`, `XOR_RR`, `AND_RR`, `OR_RR`, `INC_R`, `DEC_R`, `NEG_R`, `SHL_RI`,
`SAR_RI`, `IMUL_RR`. (Only the subset actually feeding a jump matters for
correctness of the supported programs; a conforming interpreter may compute all
three flags eagerly, or lazily as below.)

**Consumers**: the six conditional jumps `JE JNE JLE JG JL JGE`.

**Lazy option (recommended).** Because only signed comparisons are consumed, a
flag producer may store `(kind, lhs, rhs)` — e.g. `("cmp", dst, src)` — instead
of computing ZF/SF/OF up front, and the consuming jump evaluates the condition
directly from `lhs`/`rhs`. This is semantically identical to eager flags for the
supported set and is precisely what makes **cmp+jcc fusion** free: the fused
gadget already has both operands and the condition in one record (§6, §8).

**Signed conditions** (relative to a `cmp lhs, rhs`):

| jump | taken when | signed meaning |
|------|-----------|----------------|
| `JE`  | ZF                 | lhs == rhs |
| `JNE` | ¬ZF                | lhs != rhs |
| `JL`  | SF ≠ OF            | lhs <  rhs |
| `JGE` | SF = OF            | lhs >= rhs |
| `JLE` | ZF ∨ (SF ≠ OF)     | lhs <= rhs |
| `JG`  | ¬ZF ∧ (SF = OF)    | lhs >  rhs |

---

## 4. The `.stp` file format

Produced by `analyzer/lift.py`; **the optimizer must preserve it** (baseline
mode) or extend it conservatively (§8).

```
Line 1:  SIGIL1 <name>
Line 2:  entry <idx>
Line 3:  count <N>
Lines 4..3+N:  <op> <dst> <src> <imm> <target>[\t; comment]
```

- `<name>` — human label for the program (the lifted function name).
- `entry <idx>` — program index of the first micro-op to execute. **Not always
  0**; it is the index of the entry address after recursive-descent sorts
  instructions by address.
- `count <N>` — number of micro-op records that follow.
- Each record is five whitespace-separated integers:
  - `op` — micro-op id (§5).
  - `dst` — destination register index, or `0` if unused.
  - `src` — source register index, or `0` if unused.
  - `imm` — 32-bit immediate (stored as an unsigned decimal, e.g.
    `0xffffffff` → `4294967295`), or `0` if unused.
  - `target` — **program index** of a branch destination for `JMP`/`Jcc`,
    or `-1` for non-branch ops (and for branches whose target fell outside the
    lifted region).
- An optional trailing `\t; …` comment (the original index, mnemonic and
  operands) is informational only and may be regenerated by tools.

Example (real lift of `sumsq`, a counted loop — note the two `NOP`s at 4–5, the
`CMP_RR`+`JNE` compare-and-branch at 10–11, and the **backward** target `6`):

```
SIGIL1 sumsq
entry 0
count 16
10 1 1 0 -1     ;   0 test ecx, ecx
16 0 0 0 14     ;   1 jle 0x4d4
1 0 0 0 -1      ;   2 mov eax, 0
1 2 0 0 -1      ;   3 mov edx, 0
0 0 0 0 -1      ;   4 nop dword ptr [rax]
0 0 0 0 -1      ;   5 nop word ptr cs:[rax + rax]
2 8 0 0 -1      ;   6 mov r8d, eax
7 8 0 0 -1      ;   7 imul r8d, eax
4 2 8 0 -1      ;   8 add edx, r8d
3 0 0 1 -1      ;   9 add eax, 1
9 1 0 0 -1      ;  10 cmp ecx, eax
15 0 0 0 6      ;  11 jne 0x4c0
2 0 2 0 -1      ;  12 mov eax, edx
20 0 0 0 -1     ;  13 ret
1 2 0 0 -1      ;  14 mov edx, 0
13 0 0 0 12     ;  15 jmp 0x4d1
```

---

## 5. Micro-op catalogue

Ids are the values of the `OPS` dict in `analyzer/lift.py` and **must match the
enum in the interpreter**. `dst`, `src`, `imm`, `target` columns note which
fields each op reads. All arithmetic is 32-bit with zero-extension of the result
into the 64-bit register (§2), unless noted.

| id | name | fields | semantics |
|---:|------|--------|-----------|
| 0  | `NOP`      | —              | No effect. Emitted for `nop`/`endbr64`/multi-byte nops. A pure identity — always removable. |
| 1  | `MOV_RI`   | dst, imm       | `dst = imm` (zero-extend imm to 64). |
| 2  | `MOV_RR`   | dst, src       | `dst = src` (32-bit copy, zero-extend). |
| 3  | `ADD_RI`   | dst, imm       | `dst += imm`; set flags. |
| 4  | `ADD_RR`   | dst, src       | `dst += src`; set flags. |
| 5  | `SUB_RI`   | dst, imm       | `dst -= imm`; set flags. |
| 6  | `SUB_RR`   | dst, src       | `dst -= src`; set flags. |
| 7  | `IMUL_RR`  | dst, src       | `dst = (int32)dst * (int32)src` (low 32); set flags. |
| 8  | `CMP_RI`   | dst, imm       | flags ← `dst - imm`; `dst` unchanged. |
| 9  | `CMP_RR`   | dst, src       | flags ← `dst - src`; regs unchanged. |
| 10 | `TEST_RR`  | dst, src       | flags ← `dst & src` (ZF/SF; OF=0); regs unchanged. |
| 11 | `CLTD`     | —              | Sign-extend `eax` into `edx` (`edx = eax<0 ? -1 : 0`). Sets up `IDIV_R`. |
| 12 | `IDIV_R`   | dst            | Signed divide `edx:eax` by reg `dst`: `eax=quotient`, `edx=remainder`. |
| 13 | `JMP`      | target         | Unconditional: next = `target`. |
| 14 | `JE`       | target         | If ZF: next = `target`, else fall through. |
| 15 | `JNE`      | target         | If ¬ZF: jump. |
| 16 | `JLE`      | target         | Signed `<=` (ZF ∨ SF≠OF): jump. |
| 17 | `JG`       | target         | Signed `>` : jump. |
| 18 | `JL`       | target         | Signed `<` (SF≠OF): jump. |
| 19 | `JGE`      | target         | Signed `>=`: jump. |
| 20 | `RET`      | —              | Return to caller (end of program / pop shadow frame). |
| 21 | `UNSUP`    | —              | Unlifted x86 instruction. **Correctness sentinel**: the interpreter must trap/abort rather than silently continue. Its presence marks a gap, never a no-op. |
| 22 | `XOR_RR`   | dst, src       | `dst ^= src`; set flags (OF=0). |
| 23 | `AND_RR`   | dst, src       | `dst &= src`; set flags (OF=0). |
| 24 | `OR_RR`    | dst, src       | `dst |= src`; set flags (OF=0). |
| 25 | `LEA`      | dst, src, imm  | **Reserved.** Address arithmetic `dst = src + imm` (no flags). Defined in the op table but *not currently emitted* by the lifter (memory forms lift to `UNSUP`); reserved for the memory-op extension (§7). |
| 26 | `INC_R`    | dst            | `dst += 1`; set flags (CF unaffected). |
| 27 | `DEC_R`    | dst            | `dst -= 1`; set flags (CF unaffected). |
| 28 | `NEG_R`    | dst            | `dst = -dst`; set flags. |
| 29 | `SHL_RI`   | dst, imm       | `dst <<= imm`; set flags. |
| 30 | `SAR_RI`   | dst, imm       | `dst >>= imm` (arithmetic / sign-preserving); set flags. |
| 31 | `MOVZX_RR` | dst, src       | `dst =` zero-extended low byte/word of `src`. **Width caveat**: the byte-vs-word width is not yet encoded (§7). |
| 32 | `MOVSXD_RR`| dst, src       | `dst =` sign-extend 32→64 of `src`. |

---

## 6. Branch-target-as-program-index — and why it matters

Every `JMP`/`Jcc` stores its destination as a **program index** (`target`), not
an x86 address and not a byte offset. `lift.py` builds `addr2idx` during
recursive descent and resolves each branch to the index of the destination
micro-op **before** the file is ever written.

Why this is the whole point:

- **The interpreter never decodes x86.** A jump is `pc = target` — a single
  data-driven index update. There is no instruction-address lookup, no
  translation cache, no second decode of the destination.
- **In direct threading, `target` is already the thread index.** The gadget
  table is parallel to the micro-op table, so a taken branch is one array index
  plus one indirect jump into the next gadget. This is the minimal possible cost
  and it is *fixed, signed code* — no new code is generated.
- **All the intelligence is offline.** Resolving addresses to indices ahead of
  time is what removes the JIT. Anything an optimizer does to this table
  (renumbering after dead-op removal, fusing compare-and-branch, forming traces)
  is *also* offline, and simply produces another valid index-linked table. The
  device keeps running the same signed interpreter.

Because targets are indices, **any structural edit to the table must renumber
every target.** This is the core correctness obligation of the optimizer
(`optimizer/superblock.py`): build an `old_index → new_index` map, drop/merge
records, then rewrite every `target` (and the `entry`) through the map, and
prove every surviving target still lands on a real instruction.

---

## 7. Planned extensions

The IR is deliberately minimal today; these are the intended growth directions.
None of them may change the meaning of an existing op — extensions add ids and
fields, they do not repurpose them.

- **Memory operands.** A `LOAD`/`STORE`/`LEA` family with a base+index*scale+disp
  addressing sub-record. `LEA` (id 25) is already reserved for this. Today any
  memory form lifts to `UNSUP`, keeping the gap visible.
- **Full width coverage.** Encode operand width (8/16/32/64) so that
  `MOVZX`/`MOVSXD` byte-vs-word is exact and 8/16-bit *partial* writes (which
  preserve the upper bits, unlike 32-bit writes) are representable. Today width
  is implicit and 32-bit-centric — a known imprecision.
- **SSE / scalar FP.** A parallel register file and op range for the FP subset
  the subject binaries use.
- **Superinstructions (fused ops).** Offline fusion of common adjacent pairs and
  hot traces into single-dispatch gadgets — `cmp+jcc` compare-and-branch is the
  first (§8). These live in a *separate op-id range above the standard set* so
  that a plain interpreter can ignore them and a baseline lowering always
  exists.

---

## 8. The correctness invariant (non-negotiable)

> **Correctness must never depend on any optimization, model, or fused gadget.
> The baseline single-op interpretation is always a valid fallback.**

Concretely:

1. Every fused/super op is defined as a **pure semantic composition of standard
   micro-ops** and can be lowered back to them. `optimizer/superblock.py`
   guarantees a `--baseline` mode that emits *only* standard ids `0..32`, so the
   existing interpreter runs the optimized program unchanged.
2. A fused **compare-and-branch** op is defined to *first* perform the compare
   (updating flags exactly as the standalone `CMP`/`TEST` would) and *then*
   branch on the condition. Updating flags is what keeps fusion safe even if a
   *subsequent* micro-op also reads flags — the observable state is identical to
   running the two ops separately.
3. Fusion of an adjacent `CMP/TEST` + `Jcc` pair is permitted **only if no
   branch targets the `Jcc`'s index.** Landing on the `Jcc` from elsewhere must
   consume previously-established flags without redoing the compare; folding the
   compare in would corrupt that path. Landing on the `CMP` is always fine (it is
   identical to executing `CMP` then `Jcc`).
4. Any pass that removes or merges records **must** renumber `entry` and every
   `target` through an `old→new` map, and self-check that all surviving targets
   are in range and point at real instructions (§6).

### Fused op-id range (extended `.stp`)

Standard micro-ops occupy `0..32`; ids `33..63` are reserved for future standard
ops. **Fused/super ops start at 64** so a baseline interpreter can reject/ignore
anything `≥ 64` it doesn't implement, and lower it from the paired standard ops.

`optimizer/superblock.py` currently defines the compare-and-branch family. Each
encodes the compare in `(dst, src, imm)` and the branch destination in `target`;
the condition is baked into the op id (one gadget per condition — the
dispatch-friendly choice):

| id | name | lowers to | record meaning |
|---:|------|-----------|----------------|
| 64 | `CMPJE_RR`  | `CMP_RR dst,src` ; `JE  target`  | if `dst == src` → `target` |
| 65 | `CMPJNE_RR` | `CMP_RR dst,src` ; `JNE target`  | if `dst != src` → `target` |
| 66 | `CMPJLE_RR` | `CMP_RR dst,src` ; `JLE target`  | if `dst <= src` → `target` |
| 67 | `CMPJG_RR`  | `CMP_RR dst,src` ; `JG  target`  | if `dst >  src` → `target` |
| 68 | `CMPJL_RR`  | `CMP_RR dst,src` ; `JL  target`  | if `dst <  src` → `target` |
| 69 | `CMPJGE_RR` | `CMP_RR dst,src` ; `JGE target`  | if `dst >= src` → `target` |
| 70 | `CMPJE_RI`  | `CMP_RI dst,imm` ; `JE  target`  | if `dst == imm` → `target` |
| 71 | `CMPJNE_RI` | `CMP_RI dst,imm` ; `JNE target`  | if `dst != imm` → `target` |
| 72 | `CMPJLE_RI` | `CMP_RI dst,imm` ; `JLE target`  | if `dst <= imm` → `target` |
| 73 | `CMPJG_RI`  | `CMP_RI dst,imm` ; `JG  target`  | if `dst >  imm` → `target` |
| 74 | `CMPJL_RI`  | `CMP_RI dst,imm` ; `JL  target`  | if `dst <  imm` → `target` |
| 75 | `CMPJGE_RI` | `CMP_RI dst,imm` ; `JGE target`  | if `dst >= imm` → `target` |
| 76 | `TESTJE_RR` | `TEST_RR dst,src`; `JE  target`  | if `dst & src == 0` → `target` |
| 77 | `TESTJNE_RR`| `TEST_RR dst,src`; `JNE target`  | if `dst & src != 0` → `target` |

Semantics of every fused op: perform the compare/test (setting ZF/SF/OF as the
standard op would), then take the branch on the encoded condition; on
not-taken, fall through to the next record. Each is exactly equivalent to its
two-op lowering, so a plain interpreter that does not implement id ≥ 64 stays
correct by consuming the `--baseline` output instead.


---

## 9. SIGIL3 (binary `.sg3`) -- suite format

**Single source of truth.** Op ids = order of `SG`/`SGW`/`SGC` entries in `interp/sigil_ops.def` (the lifter
parses that file). **Semantics of every data op live in `interp/sigil_semantics.h`** as `static inline`
functions `sg_op_<NAME>(sg_state*, const sg_insn*[, int w])` over an explicit guest state
(`r[32]` GPR file, `x[16][2]` XMM, flags `cf zf sf of` + `pfv`). The interpreter gadgets are one-line calls
into them; a static recompiler emits calls to the same functions with constant records
(`SGW` ops take a literal width; `SGC` control ops use the helpers `sg_cond`, `sg_push`, `sg_pop`).

**Record** (`sg_insn`, 32 bytes, little endian): `u16 op; u8 w, w2, cc, d, s, base, idx, scale, flags, pad; i32 tgt; i64 disp; i64 imm`.
`w` = operand width in bytes (source width for movzx/movsx, `w2` = destination width). Register fields:
0-15 GPR, 16 = constant zero (absent base/index), 17-19 scratch, 24-27 = AH/CH/DH/BH (byte ops).
Effective address = `r[base] + r[idx]*scale + disp` (guest pointers are host pointers). `cc` = x86 condition 0..15.
`tgt` = program index (JMP/JCC/CALL_D) or jump-table id (JMP_IND_*, -1 if unrecovered).
`flags`: bit0 `disp` is a guest VA, bit1 `imm` is a guest VA (call return address); the loader adds the image delta.

**File**: magic `SIGIL3\0\0`; u32 version(3), n_insn, n_entries, n_segs, n_tables, n_strs, n_map; u64 image lo/hi,
text lo/hi; records; u64 guest VA per record; entries (name, record index); segments (va, memsize, filesize,
bytes); dyld rebase slots (u32 count, u64 VAs: loader adds delta) + bind slots (ignored, left zero);
jump tables (lists of record indices); UNSUP message strings; code map (guest VA -> record index, every lifted
x86 instruction start). Mach-O chained fixups are applied by the lifter.

**Memory/addresses.** The loader mmaps the Mach-O image RW (never executable) preserving layout, so
`host = guest VA + delta`. RIP-relative operands become absolute `disp` (+delta at load). Code addresses are
symbolic: values held in registers/data are `VA + delta`; indirect jmp/call/ret look the target up in the code
map and trap (`sg_fatal`) if absent. Jump tables are recovered statically (`lea B,[rip+T]; cmp i,N; ja; movsxd [B+i*4]; add; jmp`)
only to *discover* case blocks; dispatch always uses the sound runtime lookup. Address-taken code (`lea` into
`__text`, rebased code pointers) is also used as discovery roots.

**Op families** (`W` = specialised per width 1/2/4/8): control `JMP JCC JMP_IND_{R,M} CALL_D CALL_IND_{R,M} RET UNSUP`;
data `MOV_{RR,RI} LOAD STORE STORE_I LEA MOVZX_{RR,LD} MOVSX_{RR,LD} XCHG_RR BSWAP CMOV_{RR,LD} SETCC_{R,M} CDQ PUSH_{R,I} POP_R LEAVE NOP`;
ALU `{ADD OR ADC SBB AND SUB XOR CMP TEST}_{RR,RI,RM,MR,MI}`; unary `{NOT NEG INC DEC}_{R,M}`;
shifts `{SHL SHR SAR ROL ROR}_{RI,RC,MI,MC}`; `MUL/IMUL1/DIV/IDIV_{R,M}`, `IMUL_{RR,RM,RRI,RMI}`;
SSE `MOVSD_{LD,ST,RR} MOV128_{LD,ST,RR} MOVQ_{XR,RX} MOVD_{XR,RX} {ADD SUB MUL DIV MIN MAX SQRT}SD_{RR,RM} UCOMISD_{RR,RM}
CVTSI2SD_{R,M} CVTTSD2SI_{R,M} {ANDPD ANDNPD ORPD XORPD}_{RR,RM}`. Anything else lifts to `UNSUP`, which aborts
(exit 2, message with address and disassembly) only if executed.

**Known approximations.** AF not modelled. Undefined-on-x86 flags (OF for multi-bit shifts, SF/ZF/PF after MUL/DIV,
8/16-bit shift by >= width) are computed by some deterministic rule that is not guaranteed to equal hardware.
x86 NaN rules (default QNaN, operand-order quieting, min/max second-operand rule, cvtt indefinite) are emulated.
`xchg`/`push`/`pop` with memory, string ops, x87, packed SIMD beyond the listed bitwise/move ops, `lock`, segment
overrides and 32-bit addressing are UNSUP. Division faults and bad indirect targets abort with exit 70.
Profiling: `suite_sigil --stats` / `--profile FILE` (per-family, per-adjacent-pair, per-record counts); `--trace` dumps state per micro-op.
