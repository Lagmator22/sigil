# Benchmark suite builds. Outputs land in bench/suite/out/.
CC      ?= clang
KFLAGS  := -O2 -fno-vectorize -fno-slp-vectorize -fno-builtin -fno-stack-protector \
           -ffp-contract=off -fno-math-errno -fno-unwind-tables -fno-asynchronous-unwind-tables  -Wall
OUT     := out
HDRS    := harness.h registry.h

all: $(OUT)/suite_x86 $(OUT)/suite_arm64 $(OUT)/suite_sigil $(OUT)/suite.sg3 $(OUT)/suite_aot $(OUT)/suite_aot_naive

$(OUT):
	mkdir -p $(OUT)

$(OUT)/kernels_x86.o: kernels.c $(HDRS) | $(OUT)
	$(CC) -arch x86_64 $(KFLAGS) -c kernels.c -o $@
$(OUT)/kernels_arm64.o: kernels.c $(HDRS) | $(OUT)
	$(CC) -arch arm64 $(KFLAGS) -c kernels.c -o $@
$(OUT)/main_x86.o: suite_main.c $(HDRS) | $(OUT)
	$(CC) -arch x86_64 -O1 -c suite_main.c -o $@
$(OUT)/main_arm64.o: suite_main.c $(HDRS) | $(OUT)
	$(CC) -arch arm64 -O1 -c suite_main.c -o $@
$(OUT)/suite_x86: $(OUT)/kernels_x86.o $(OUT)/main_x86.o
	$(CC) -arch x86_64 $^ -o $@
$(OUT)/suite_arm64: $(OUT)/kernels_arm64.o $(OUT)/main_arm64.o
	$(CC) -arch arm64 $^ -o $@

# ---- SIGIL: lift the x86_64 Mach-O (the same bytes Rosetta runs) and build the interpreter
PY      := $(shell if [ -x ../../.venv/bin/python ]; then echo ../../.venv/bin/python; else echo python3; fi)
IDIR    := ../../interp
$(OUT)/suite.sg3: $(OUT)/suite_x86 ../../analyzer/lift_x64.py ../../analyzer/macho.py $(IDIR)/sigil_ops.def
	$(PY) ../../analyzer/lift_x64.py $(OUT)/suite_x86 -o $@ --stats-json $(OUT)/lift_stats.json --dump $(OUT)/suite.sg3.txt
$(OUT)/suite_sigil: $(IDIR)/suite_sigil.cpp $(IDIR)/sigil_semantics.h $(IDIR)/sigil_ops.def $(HDRS) | $(OUT)
	clang++ -std=c++17 -O2 -ffp-contract=off -fno-math-errno -Wall -Wno-unused-label -Wno-unused-variable $(IDIR)/suite_sigil.cpp -o $@
$(OUT)/suite_aot_gen.h: $(OUT)/suite.sg3 ../../recompiler/aot_emit.py $(IDIR)/sigil_ops.def
	$(PY) ../../recompiler/aot_emit.py $< -o $@
$(OUT)/suite_aot: $(IDIR)/suite_aot.cpp $(OUT)/suite_aot_gen.h $(IDIR)/sigil_semantics.h $(IDIR)/sigil_ops.def $(HDRS) | $(OUT)
	clang++ -std=c++17 -O2 -ffp-contract=off -fno-math-errno -Wall -Wno-unused-label -Wno-unused-variable -I$(OUT) -DSUITE_AOT_GEN_H='"suite_aot_gen.h"' $(IDIR)/suite_aot.cpp -o $@
$(OUT)/suite_aot_naive: $(IDIR)/suite_aot.cpp $(OUT)/suite_aot_gen.h $(IDIR)/sigil_semantics.h $(IDIR)/sigil_ops.def $(HDRS) | $(OUT)
	clang++ -std=c++17 -O2 -ffp-contract=off -fno-math-errno -DSG_NAIVE_FLAGS -Wall -Wno-unused-label -Wno-unused-variable -I$(OUT) -DSUITE_AOT_GEN_H='"suite_aot_gen.h"' $(IDIR)/suite_aot.cpp -o $@

# ---- ISA conformance kernels (x86_64 only; Rosetta is the oracle)
isa: $(OUT)/isa_x86 $(OUT)/isa_sigil $(OUT)/isa.sg3 $(OUT)/isa_aot
$(OUT)/isa_tests_x86.o: isa_tests.c | $(OUT)
	$(CC) -arch x86_64 $(KFLAGS) -mno-red-zone -c isa_tests.c -o $@
$(OUT)/isa_main_x86.o: suite_main.c $(HDRS) isa_registry.h | $(OUT)
	$(CC) -arch x86_64 -O1 -DISA_SUITE -c suite_main.c -o $@
$(OUT)/isa_x86: $(OUT)/isa_tests_x86.o $(OUT)/isa_main_x86.o
	$(CC) -arch x86_64 $^ -o $@
$(OUT)/isa.sg3: $(OUT)/isa_x86 ../../analyzer/lift_x64.py $(IDIR)/sigil_ops.def
	$(PY) ../../analyzer/lift_x64.py $(OUT)/isa_x86 -o $@ --prefix _k_isa_ --stats-json $(OUT)/isa_lift_stats.json --dump $(OUT)/isa.sg3.txt
$(OUT)/isa_sigil: $(OUT)/suite_sigil
	cp $(OUT)/suite_sigil $@
$(OUT)/isa_aot_gen.h: $(OUT)/isa.sg3 ../../recompiler/aot_emit.py $(IDIR)/sigil_ops.def
	$(PY) ../../recompiler/aot_emit.py $< -o $@
$(OUT)/isa_aot: $(IDIR)/suite_aot.cpp $(OUT)/isa_aot_gen.h $(IDIR)/sigil_semantics.h $(IDIR)/sigil_ops.def $(HDRS) | $(OUT)
	clang++ -std=c++17 -O2 -ffp-contract=off -fno-math-errno -DISA_SUITE -Wall -Wno-unused-label -Wno-unused-variable -I$(OUT) -DSUITE_AOT_GEN_H='"isa_aot_gen.h"' $(IDIR)/suite_aot.cpp -o $@

clean:
	rm -rf $(OUT)
.PHONY: all clean isa
