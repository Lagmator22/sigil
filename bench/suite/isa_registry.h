/* ISA conformance kernels (x86_64-only; oracle = Rosetta 2). Same X() layout as registry.h. */
#ifndef ISA_REGISTRY_H
#define ISA_REGISTRY_H
#define SUITE_KERNELS(X) \
  X(isa_alu,    2000, 1, 7, 33, 300) \
  X(isa_unary,  2000, 1, 7, 33, 300) \
  X(isa_shift,  2000, 1, 7, 33, 300) \
  X(isa_muldiv, 2000, 1, 7, 33, 300) \
  X(isa_move,   2000, 1, 7, 33, 300) \
  X(isa_cc,     2000, 1, 7, 33, 300) \
  X(isa_jcc,    2000, 1, 7, 33, 300) \
  X(isa_fp,     2000, 1, 7, 33, 300) \
  X(isa_ctl,    2000, 1, 7, 33, 300) \
  X(isa_forms,  2000, 1, 7, 33, 300)
#endif
