# SIGIL top-level Makefile
#
# Ties the pipeline together: analyzer -> lifter -> .stp -> signed interpreter,
# plus the differential test that proves lifted x86-64 runs correctly.
#
# Targets are tolerant: a sibling deliverable that hasn't landed yet prints a
# clear "not built yet" message and does NOT fail the whole build.

# Prefer the project venv; fall back to system python3 so `make analyzer`
# still limps along on a fresh checkout.
PY := $(shell if [ -x .venv/bin/python ]; then echo .venv/bin/python; else echo python3; fi)

MAZE := testbin/maze.exe

.PHONY: all analyzer interp difftest optimizer clean help suite suite-difftest suite-isa suite-bench

help:
	@echo "SIGIL make targets:"
	@echo "  make analyzer   static translatability measurement on $(MAZE)"
	@echo "  make interp     build the signed direct-threaded interpreter (interp/sigil)"
	@echo "  make difftest   build interp, then diff lifted-x86 vs native (bench/run_difftest.sh)"
	@echo "  make all        interp + difftest"
	@echo "  make suite          build the realistic-kernel suite: suite_x86 / suite_arm64 / suite_sigil + lifted suite.sg3"
	@echo "  make suite-difftest Rosetta oracle vs native arm64 vs SIGIL on every kernel (bench/suite/difftest.py)"
	@echo "  make suite-isa      x86 ISA conformance kernels: Rosetta oracle vs SIGIL"
	@echo "  make suite-bench    preliminary timing table (arm64 vs Rosetta vs SIGIL)"
	@echo "  make clean      remove generated *.o *.bin *.stp and interp/sigil"
	@echo ""
	@echo "One-command end-to-end demo:  ./run.sh"

# --- analyzer: how much of a real PE is statically translatable ------------
# Each recipe is ONE shell block (backslash-continued) so a "not built yet"
# guard actually skips the command instead of just exiting its own sub-shell.
analyzer:
	@if [ ! -f analyzer/coverage.py ]; then echo "not built yet: analyzer/coverage.py"; \
	elif [ ! -f $(MAZE) ]; then echo "not built yet: $(MAZE)  (run: make -C testbin)"; \
	else $(PY) analyzer/coverage.py $(MAZE); fi

# --- interp: the signed interpreter that owns all the machine code ---------
interp:
	@if [ ! -f interp/sigil.cpp ]; then echo "not built yet: interp/sigil.cpp (interpreter sibling)"; \
	elif [ ! -f interp/Makefile ]; then echo "not built yet: interp/Makefile (interpreter sibling)"; \
	else $(MAKE) -C interp; fi

# --- difftest: prove lifted x86-64 executes correctly vs native ------------
difftest: interp
	@if [ ! -f bench/run_difftest.sh ]; then echo "not built yet: bench/run_difftest.sh (bench sibling)"; \
	elif [ ! -x interp/sigil ]; then echo "not built yet: interp/sigil (build it with 'make interp')"; \
	else bash bench/run_difftest.sh; fi

# --- optimizer: offline .stp superinstruction / NOP-elimination pass -------
optimizer:
	@test -f optimizer/superblock.py || { echo "not built yet: optimizer/superblock.py (optimizer sibling)"; exit 0; }
	@echo "optimizer present: optimizer/superblock.py (invoked per-.stp; see ./run.sh)"

# --- realistic benchmark suite (SIGIL3 format; independent of the legacy .stp path) ---
suite:
	$(MAKE) -C bench/suite all isa

suite-difftest: suite
	$(PY) bench/suite/difftest.py --full
	bash bench/suite/test_unsup.sh

suite-isa: suite
	$(PY) bench/suite/difftest.py --isa

suite-bench: suite
	$(PY) bench/suite/bench.py

all: interp difftest

# Conservative clean: only known generated artifacts, and never touch testbin/
# (which holds committed PE subjects and sources).
clean:
	$(MAKE) -C bench/suite clean
	rm -f interp/sigil interp/*.o
	@find . -path ./.git -prune -o -path ./.venv -prune -o -path ./testbin -prune -o \
		\( -name '*.o' -o -name '*.bin' -o -name '*.stp' \) -print -delete 2>/dev/null || true
