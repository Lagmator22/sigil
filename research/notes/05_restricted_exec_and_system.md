# 05 - Execution under platform restrictions and system-level alternatives (reading notes)

Date of notes: 2026-11-15. Scope: Part A (running foreign code without runtime codegen; AOT substitutes; App Store rules; server-side AOT) and Part B (cloud gaming, collaborative rendering, neural enhancement, memory and storage pressure, handheld/phone measurement studies).

## Method and status legend

- 14 PDFs downloaded to `/Users/lagmator22/sigil/research/papers/05_restricted_exec_and_system/`. Each was checked with `file`; one non-PDF response (Kahawai from the Microsoft Research URL, an HTML page) was deleted and the same paper was re-downloaded from a Princeton course mirror.
- **Reading method, stated plainly.** iLand (16 PDF pages) was read page by page with the Read tool. The other 13 PDFs were read as full text via `pdftotext` (the text layer, not the rendered page images), with the introduction, evaluation tables, conclusions and every limitation or discussion passage read directly. Page citations below are PDF page indices (page 1 = cover) and were located by searching the text per page. Where a figure is quoted from a printed table, I say so.
- Status tags: **PDF-READ** (I read the document); **WEB-READ** (I fetched the page through WebFetch, which returns a model-summarised version, so quoted wording is from that summary and should be checked against the live page); **SNIPPET** (taken from a search result, not from the document); **NOT OBTAINED** (could not open).
- Where a paper's own text contradicts a search snippet, I use the paper's text and say so.

---

## Part A - Running foreign code where runtime codegen is banned or costly

### A1. iLand: An Instruction-Level Dynamic Binary Instrumentation Framework for iOS (OSDI 2026)
- **Citation:** Kaitao Xie, Yizhuo Wang, Xiaolong Bai (Alibaba Group). *iLand: An Instruction-Level Dynamic Binary Instrumentation framework for iOS.* 20th USENIX Symposium on Operating Systems Design and Implementation (OSDI '26), Seattle, July 13-15, 2026. URL: https://www.usenix.org/conference/osdi26/presentation/xie-kaitao
- **Local file:** `2026_xie_iland.pdf` (PDF-READ, 16 pages, all read).
- **Problem.** No DBI tool runs on non-jailbroken iOS. Conventional DBI needs an RWX code cache, which the iOS sandbox forbids (PDF p.2-3, Fig. 1). Plain interpretation of the whole process is also infeasible: system libraries live in the dyld shared cache, which is 2.3-4.6 GB on recent iPhones (Table 2, PDF p.3), against 6 GB of RAM on iPhone 15 / iOS 17 (PDF p.2).
- **Key idea.** Translate Arm64 to an IR of predefined micro-ops (mu-ops) ahead of time. Interpret the IR with precompiled execution units in read-only memory, with no RWX pages (Sec. 3-4). "Application-only emulation" interprets only the app's own code and runs system libraries natively. A "stateless control-flow manager" builds trampolines in shared pages so that native-to-interpreter (N->I) returns and callbacks re-enter the interpreter (Sec. 6.2-6.3).
- **Evaluation setup and headline numbers.**
  - Group 1: iPhone X (A11, iOS 16.7.7, 3 GB), SPEC CPU 2017 (8 of 19 benchmarks usable; 8 excluded for toolchain and native-execution failures, PDF p.10). Baselines: native, Valgrind ported to iOS, and iLand.
  - Group 2: an Arm64 Linux server (Yitian 710), QEMU-JIT and QEMU-TCI (interpreter) as baselines.
  - Group 3: iPhone 14 Pro (iOS 17.3.1), 64 top free App Store apps (PDF p.11, Table A.1).
  - Results (Table 4, PDF p.11): on iPhone X, Valgrind is 5-10x native and iLand 15-90x native. Example: xalancbmk 34.2 s native vs 3228.2 s iLand. The paper's own summary: "qemu-tci incurs 100-600x overhead over native execution, while iLand achieves 15-90x" (PDF p.11).
  - Compatibility: 49 of 64 apps "completed their core functionality under iLand"; 11 showed functional anomalies, 4 self-terminated (PDF p.11).
  - Security study: 13 of 60 apps invoke private APIs; 15 of 60 call SVC directly to collect system information (Abstract, PDF p.1; Sec. 9.5).
- **Claims vs. demonstrations.** Demonstrated: the 15-90x slowdown on eight SPEC benchmarks and 49/64 app functionality (measured). Claimed but not measured here: "iLand remains practical for interactive use" (PDF p.11), judged from app UI responsiveness, not from frame-time or energy measurements.
- **Limitations and open problems (authors' words).**
  - Native-to-interpreter transitions are the central unsolved part: "native library code may return to or call back into interpreted app code (N->I transitions)... making it fundamentally difficult to recapture control" (PDF p.2). Coverage is layered (static analysis, interception, signal fallback) and the authors say the fallback is expensive: "resulting in operations up to a thousand times slower than native execution" (PDF p.9).
  - Callbacks cannot be enumerated: for Swift runtime, "it is impractical to statically enumerate all callback targets" (PDF p.9). Their fix: "iLand continues to interpret the libraries to reduce the enormous overhead caused by frequent signal handling" (PDF p.9), which means the libraries are interpreted in exactly the cases where they call back often.
  - Memory-access instrumentation is off by default: "Although we have extended execution units of memory-access instructions, this feature is disabled by default for performance reasons" (PDF p.9).
  - Dynamic analysis coverage: "Our case studies did not further analyze ObjC private-API usage" (PDF p.13), and "achieving full path coverage is challenging" (PDF p.13).
  - Only 8 of 19 SPEC benchmarks ran (PDF p.10); the Group 2 comparison is across different machines (Linux server vs iPhone) and the authors note the platform difference (PDF p.11).
  - Relevance to games: the paper's workloads are SPEC CPU and utility apps. It does not evaluate GPU-heavy 3D content, frame times, thermal behaviour or battery.

### A2. A fast in-place interpreter for WebAssembly (Wizard)
- **Citation:** Ben L. Titzer (Carnegie Mellon University). *A fast in-place interpreter for WebAssembly.* arXiv:2205.01183 (submitted 2 May 2022). Venue: OOPSLA 2022, DOI 10.1145/3563311 (SNIPPET, from search results; the PDF I downloaded is the arXiv version). URL: https://arxiv.org/abs/2205.01183
- **Local file:** `2022_titzer_fast_inplace_wasm_interpreter.pdf` (PDF-READ via full text; intro, design overview, evaluation section 4 and conclusion).
- **Problem.** Wasm was designed for optimizing compilers, not interpretation; rewriting interpreters first convert the bytecode to an internal format, which costs time and memory (PDF p.1).
- **Key idea.** An interpreter that runs on the original Wasm bytes, guided by a "sidetable" generated as a side effect of validation, so no rewrite step is needed (PDF p.1-2; Sec. 3).
- **Evaluation setup and headline numbers.**
  - Compared with rewriting interpreters (wasm3, WAMR, JSC interpreter), V8 Liftoff and TurboFan, SpiderMonkey, and JSC tiers (Sec. 4).
  - Sidetable generation is "a full order of magnitude cheaper than the cheapest rewriting interpreters" (Sec. 4).
  - Execution: "The common rule of thumb that interpreters are 10x slower than JITs turns out to be roughly accurate in the end, as there is a clear trend towards roughly 10x for wasm3 vs v8-turbofan here" (Sec. 4.4.1, Fig. 11, PDF p.18). Baselines "remain competitive" at about 2-3x the optimising JIT.
- **Stated motivation relevant to iOS.** Dynamic code generation "is sometimes impossible, either because is not allowed on the platform, like iOS, or code space is limited" (PDF p.2, intro item 6).
- **Limitations and open problems.** The paper has no dedicated limitations section. Its own admissions: interpretation is slower than tiers with JITs and "the interpreter falls behind" on mid-length benchmarks (Sec. 4.4.1). Measurements are on Wasm benchmark suites (PolyBench and similar kernels), not on game code, and the platform used is not something I confirmed from the text.

### A3. Whose baseline compiler is it anyway? (Wizard-SPC)
- **Citation:** Ben L. Titzer (CMU). *Whose baseline compiler is it anyway?* arXiv:2305.13241v2 (5 Nov 2023). URL: https://arxiv.org/abs/2305.13241
- **Local file:** `2023_titzer_whose_baseline_compiler.pdf` (PDF-READ, 12 pages, full text).
- **Problem.** Single-pass (baseline) Wasm compilers are fast to build but poorly documented; integrating one with an in-place interpreter while supporting instrumentation is hard.
- **Key idea.** A single-pass compiler, Wizard-SPC, that shares value-tag machinery with the interpreter, and "value tag optimizations that reduce their runtime cost nearly to zero" (PDF p.1-2).
- **Headline numbers.**
  - "the compiled code runs between 5x and 28x faster than the interpreter for all line items, while suites averages are 10x to 15x" (Sec. evaluation, PDF p.7, Fig. 4).
  - "JIT code runs 1030x faster than the interpreter" on one micro-measurement (branch monitor; the paper renormalises its monitor data against the JIT baseline; PDF p.7-8).
- **Limitations (authors' words).** The paper states that baseline compilers "are limited to generating code for one (or a small number) of instructions at a time based on limited context" (PDF p.3). It does not contain a limitations section. Measurements are on the Wizard research engine and on benchmark suites.

### A4. Copy-and-Patch Compilation
- **Citation:** Haoran Xu, Fredrik Kjolstad (Stanford). *Copy-and-Patch Compilation: A fast compilation algorithm for high-level languages and bytecode.* arXiv:2011.13127v3 (Sep 2021). Venue per search snippet: Proc. ACM Program. Lang. 5 (OOPSLA 2021), Art. 136 (SNIPPET). URL: https://arxiv.org/abs/2011.13127
- **Local file:** `2021_xu_copy_and_patch_compilation.pdf` (PDF-READ, 30 pages; full text, introduction, WebAssembly and SQL evaluations, register allocation and conclusion).
- **Problem.** Runtime compilers need to be fast to produce code, but baseline JITs (V8 Liftoff, Wasmer Singlepass) still take time per module.
- **Key idea.** Compile at build time to binary "stencils" (small machine-code templates with holes), then copy them into an executable buffer and patch the holes with runtime values (PDF p.1-3).
- **Headline numbers (from the paper's abstract and evaluation, PDF p.1).**
  - "Our WebAssembly compiler generates code 4.9x-6.5x faster than Liftoff" (compile speed, abstract), and "The generated code also outperforms Liftoff's by 39%-63% on the Coremark and PolyBenchC WebAssembly benchmarks."
  - SQL (TPC-H): "two orders of magnitude faster than LLVM -O0" compile time.
- **Limitations and open problems.**
  - Copy-and-patch needs executable memory at run time to place the patched code. The paper does not discuss iOS, Apple's W^X policy or entitlements. (My inference, not the authors' claim: on iOS this step needs the same RWX pages that iLand says are forbidden, so copy-and-patch is a JIT-tier technique that would need the same platform permission.)
  - The authors on register allocation: "it is only a trade-off between startup delay and execution performance, not a limitation of our technique" (PDF p.11). Their future-work list covers general optimisations and type speculation but not restricted platforms (Conclusion).

### A5. Deegen: A JIT-Capable VM Generator for Dynamic Languages
- **Citation:** Haoran Xu, Fredrik Kjolstad (Stanford). *Deegen: A JIT-Capable VM Generator for Dynamic Languages.* arXiv:2411.11469 (Nov 2024). URL: https://arxiv.org/abs/2411.11469
- **Local file:** `2024_xu_deegen_jit_vm_generator.pdf` (PDF-READ, 54 pages; read through the introduction, evaluation (Sec. on LuaJIT Remake), limitations paragraph and conclusion).
- **Problem.** Hand-written VMs (LuaJIT's assembly interpreter) are expensive to build and port.
- **Key idea.** Generate an interpreter, a baseline JIT (copy-and-patch) and tier-switching code from bytecode semantics written in C++, using LLVM at build time.
- **Evaluation setup and headline numbers.** Laptop with Intel i7-12700H, turbo on (PDF p.20). Across 44 benchmarks, the Lua 5.1 interpreter (LuaJIT Remake) is "on average 179% faster than the official PUC Lua interpreter, and 31% faster than the interpreter in LuaJIT 2.1" (Abstract, PDF p.1). Baseline JIT: 360% faster than PUC Lua, 33% slower than LuaJIT's optimising JIT.
- **Limitations (authors' words).**
  - "Third, Deegen only targets the x86-64 ISA. While Deegen offloads most heavy lifting of code generation to LLVM at build time, portability still requires non-trivial work" (PDF p.6, limitations paragraph).
  - Future work lists "portability to the ARM architecture" (Conclusion, PDF p.22). So the best-performing copy-and-patch VM generator in this set has no Arm64 backend, and Apple's platform is Arm64.
  - "Deegen is agnostic of garbage collection (GC)" (PDF p.6).
  - The baseline JIT lacks an optimising tier: "LJR is on average 33% slower than LuaJIT" and "the majority of the cases where LJR loses to LuaJIT are number-crunching workloads" (Sec. evaluation; page not mapped).

### A6. Interpreters vs. Compiler Performance at Run-Time
- **Citation:** M. Anton Ertl (TU Wien). *Interpreters vs. Compiler Performance at Run-Time.* Local file name uses 2024 (`ertl24`); venue not stated in the text I read. URL: https://www.complang.tuwien.ac.at/papers/ertl24-interpreter-speed.pdf
- **Local file:** `2024_ertl_interpreter_speed.pdf` (PDF-READ, 6 pages; full text).
- **Problem.** The gap between interpreters and compilers is often assumed, not measured.
- **Key idea/finding.** Compares Gforth (threaded interpreter with dynamic superinstructions and stack caching) with SwiftForth (a native-code concatenating compiler, copy-and-patch-like, PDF p.3). The paper's own summaries disagree:
  - Introduction: "In most benchmarks, SwiftForth is 2-4 times faster than Gforth" (PDF p.3).
  - Conclusion: "The Gforth interpreter shows performance in the same ballpark as the SwiftForth compiler" (PDF p.5).
  I report this tension and did not resolve it. The conclusion is the author's final position.
- **Limitations (authors' words).** Gforth "still suffers from the remainder of this overhead; in particular, the overhead on control flow and when dealing with immediate operands". The paper analyses one Forth system pair; it does not cover ARM or iOS.

### A7. Apple App Store Review Guidelines (rules on downloaded code and emulators) - WEB-READ
- **Source:** https://developer.apple.com/app-store/review/guidelines/ (fetched via WebFetch; the fetch returned a model summary; page date not shown; the guidelines page is about 114k characters and I received the first 100k).
- **Guideline 2.5.2 (verbatim per the fetch):** apps "may not... download, install, or execute code which introduces or changes features or functionality of the app, including other apps." The only exception is for educational apps that let students test executable code, in limited circumstances.
- **Guideline 4.7 (intro, verbatim per the fetch):** "Additionally, retro game console and PC emulator apps can offer to download games. You are responsible for all such software offered in your app..." The only emulator-specific text is that such apps may offer to download games. The page does not say emulators may execute downloaded code, and I did not find any text permitting game binaries to run as new code.
- **Limitation of this source:** I read the first 100k of 114k characters; the rest was not read. The exact current text should be checked directly on the live page before any decision.
- **My inference (not from the source):** a server-side translated game binary delivered to a phone would fall under 2.5.2's "download... code which... changes features or functionality" unless it is treated as a game asset. Apple's text does not settle this.

### A8. DiOShonored (github.com/ometavr/dioshonored) - WEB-READ
- **Source:** https://github.com/ometavr/dioshonored (fetched via WebFetch; model summary of the README, not the raw file).
- **What it is.** An unofficial fan project that runs the PC version of Dishonored (2012) on iPhone. The repo "contains no game code or data"; the user supplies their own Steam copy, checked by SHA-256. A Rust recompiler "translates the 32-bit x86 Windows executable and DLLs into C, which is compiled for ARM" and a runtime maps Direct3D 9 to Metal. Recompilation runs on the user's computer, not on a server.
- **Performance (README, per the fetch):** "About 50 fps in the first mission at 1558x720 (MetalFX-upscaled to 2532x1170) while the phone is cool"; GPU time about 13-14 ms per frame; memory about 1.1-1.45 GB; when hot, "held at a steady 30 by design". The README says "Not 60 fps yet".
- **Limitations (README, per the fetch):** early beta on one device (iPhone 13); hitches when new areas load and stutter on first shader compile; saving being verified; DLC not detected.
- **Status:** this is a single-author project with 2 stars and 8 commits at the time of fetch. It is a demonstration, not a measurement study. Its numbers are unverified by me.

### A9. Emulator and JIT-less systems: UTM SE, iSH, QEMU TCI/TCTI - SNIPPET only
- **UTM SE:** search results report that Apple rejected and then approved a no-JIT build in 2024, that it uses a threaded interpreter, and that the "SE" (slow edition) build is slower than JIT. Sources: Tom's Hardware and AppleInsider news (SNIPPET). I did not open the UTM repository or documentation. A UTM docs page (docs.getutm.app/advanced/qemu/) returned HTTP 404 (NOT OBTAINED).
- **iSH:** search results describe a user-mode x86 emulator with syscall translation and an interpreter called Asbestos. The author reportedly said it is "not actually a JIT" (SNIPPET, from forks). The iSH blog post at ish.app/blog/inside-ish returned HTTP 404 (NOT OBTAINED).
- **QEMU TCI:** the search returned no primary documentation; the iLand paper uses QEMU's TCI as a baseline (PDF-READ, iLand Table 3 and Group 2). The name "TCTI" that appears in UTM-related news is not confirmed.
- **Net:** no primary design note was read for either system. Their slowdown claims are not verified here.

### A10. Android AOT (dex2oat, baseline and cloud profiles) - SNIPPET only
- Search results from developer.android.com and secondary blogs: Baseline Profiles let ART "optimize specified code paths through Ahead-of-Time (AOT) compilation" once per release, and they merge with Cloud Profiles where available. Cloud profiles are described (secondary blog) as averaged across users and delivered at install (SNIPPET). I did not read the developer page. The AOSP ART design doc was not found.

### A11. Console static recompilation (N64Recomp, XenonRecomp, ReXGlue) - SNIPPET only
- Search results describe N64Recomp (MIPS to C, Zelda: Majora's Mask port) and XenonRecomp (PowerPC Xbox 360 to C, Sonic Unleashed port) (SNIPPET). I did not open the repositories or any paper; no peer-reviewed paper was found in the search.

### A12. Other Part A items not obtained
- Marr et al., "Are We There Yet?" (IEEE Software; interpreters vs JIT): search surfaced it, not downloaded (NOT OBTAINED).
- WebAssembly AOT on iOS, wasm3 and WAMR design papers: no separate paper found; the wasm3 and WAMR ratios come only from Titzer 2022 (A2).

---

## Part B - System-level alternatives and constraints

### B1. Kahawai: High-Quality Mobile Gaming Using GPU Offload
- **Citation:** Eduardo Cuervo, Alec Wolman, Landon P. Cox, Kiron Lebeck, Ali Razeen, Stefan Saroiu, Madanlal Musuvathi. *Kahawai: High-Quality Mobile Gaming Using GPU Offload.* MobiSys 2015 (venue per search snippet, SNIPPET; the PDF lists the authors' affiliations). Local copy from a Princeton course mirror (the Microsoft Research URL returned HTML): https://www.cs.princeton.edu/courses/archive/fall15/cos518/papers/kahawai.pdf
- **Local file:** `2015_cuervo_kahawai_gpu_offload.pdf` (PDF-READ, 15 pages; full text).
- **Problem.** Thin clients (cloud rendering) use much bandwidth; mobile GPUs cannot render high detail at 30-60 fps. "The primary reason for this performance gap is power consumption... high-end mobile GPU will consume less than 10 Watts" (PDF p.1).
- **Key idea.** Collaborative rendering: the phone renders a low-detail frame and a server streams per-frame differences (delta encoding), or the phone renders some frames while the server supplies I-frames (client-side I-frame rendering). Both use H.264 hardware decode on the phone (Abstract).
- **Evaluation setup and headline numbers.**
  - Prototype integrated into idTech 4 (Doom 3, 2004 engine), with partial deterministic replay (PDF p.1-2).
  - Tablet: Microsoft Surface Pro 3 (dual-core i5-4300U, 8 GB RAM) on LAN; server: quad-core i7-4770, 24 GB, GTX 780 Ti (PDF p.8).
  - Bandwidth: "as little as one-sixth of the bandwidth of the conventional thin-client approach" (Abstract); "an H.264 thin client requires up to six times as much bandwidth as client-side I-frame rendering" (Conclusions, PDF p.14); delta encoding better "when bandwidth is low - less than 0.6 Mbps" (PDF p.14).
  - 50-person user study: Kahawai "can deliver the same gaming experience as a thin client under excellent network conditions" (Abstract).
- **Limitations (authors' words).**
  - Software codec: "The use of software encoding and decoding limited the resolutions we could support to 720p" (PDF p.7).
  - Integration: "Fully integrating Kahawai into an engine requires access to the engine's source code" (Sec. 3), though the Conclusions claim "with access to the source code of only the game engine and with minimal changes, we can enable Kahawai for any game" (PDF p.14). "Even without any access to source code, it is possible to enable Kahawai for some games" (PDF p.14).
  - Latency: client-side I-frame rendering requires a minimum rate: "at least six FPS of high-detail output for client-side I-frame rendering to be worthwhile" (Sec. 5, PDF p.3); a single client-side frame can take about 250 ms on a slow GPU (PDF p.3).
  - Offline mode: "albeit with reduced visual quality" (Abstract).
  - Game set: a single 2004 engine and one shooter; the authors name no 2015-era high-end mobile GPU test.

### B2. Outatime: Using Speculation to Enable Low-Latency Continuous Interaction for Mobile Cloud Gaming
- **Citation:** Kyungmin Lee, David Chu, Eduardo Cuervo, Johannes Kopf, Yury Degtyarev, Sergey Grizan, Alec Wolman, Jason Flinn. MobiSys 2015 (venue per search snippet, SNIPPET; the MS Research version reports Best Paper per SNIPPET). Local copy from a Princeton course mirror: https://www.cs.princeton.edu/courses/archive/fall15/cos518/papers/outatime.pdf
- **Local file:** `2015_lee_outatime_speculation.pdf` (PDF-READ, 15 pages; full text).
- **Problem.** Wide-area RTTs above about 100 ms make cloud gaming feel unresponsive.
- **Key idea.** Render speculative future frames on the server and deliver them one RTT ahead. The client picks the right frame or uses image-based rendering to correct mispredictions. Combines state prediction, IBR with event time-shift, checkpoint and rollback, and state compression (Abstract).
- **Evaluation setup and headline numbers.**
  - Games: Doom 3 and Fable 3 (commercial). Server: HP z420, quad-core i7, 16 GB, GTX 680. Clients emulate RTT by delaying I/O (PDF p.10).
  - Abstract: "able to mask up to 120ms of network latency." User study: players "perceived only minor differences in responsiveness on Outatime when operating at up to 120ms RTT" and "Latencies up to 250ms RTT were even acceptable for less experienced players" (PDF p.1-2). The SNIPPET for the MobiSys version said 250 ms; the PDF I read says 120 ms, with 250 ms acceptable only for some players. I report the PDF.
  - Bitrate: "Thin Client median bitrate is 0.53Mbps" vs Outatime with joint encoding "consumes 2.41Mbps, which is 4.54x the bitrate of Thin Client" (PDF p.13). Compression cuts this to 1.04 Mbps at RTT <= 128 ms (PDF p.13).
- **Limitations (authors' words).**
  - "Outatime is currently unable to cope with some types of game events" (Discussion, PDF p.13): teleportation through wormholes.
  - "large numbers of simultaneous impulse events over short time horizons limit Outatime's ability to meet high frame rate performance targets. Certain genres of games (e.g., fighting, real-time strategy) exhibit this vulnerability more so" (PDF p.13).
  - Power: "We have not focused on client power consumption in this work, but it is potentially a very ripe area for savings" (PDF p.13). No client energy numbers are reported.
  - "Lastly, support for audio is an area of future work" (PDF p.13).
  - Each speculative branch "incurs the full cost of a normal execution" (PDF p.13), so server cost scales with branches.

### B3. Furion: Engineering High-Quality Immersive VR on Today's Mobile Devices (MobiCom 2017; TMC 2020)
- **Status: NOT OBTAINED.** The search returned an AMiner page, a Purdue newsroom release and an IEEE library record only (SNIPPET). The paper is not open access in what I could reach. Snippet claims (not verified): split rendering of background versus foreground content; under 14 ms latency and 60 fps over WiFi on Viking Village, Corridor and Nature (SNIPPET from the journal version abstract). Treat as unread.

### B4. A Network Analysis on Cloud Gaming: Stadia, GeForce Now and PSNow
- **Citation:** Andrea Di Domenico, Gianluca Perna, Martino Trevisan, Luca Vassio, Danilo Giordano. arXiv:2012.06774v4 (21 Oct 2021). The PDF's own header says "MDPI Network (2021)", DOI 10.3390/network1030015. URL: https://arxiv.org/abs/2012.06774
- **Local file:** `2021_didomenico_cloud_gaming_network.pdf` (PDF-READ, 23 pages; abstract, measurement setup, headline results; the limitations discussion was not located by text search and I did not read it separately).
- **Problem.** Cloud gaming services have released little information about their network use.
- **Key idea/method.** More than 200 packet traces from Stadia, GeForce Now and PS Now, using a Windows PC, an Android smartphone and a Stadia dongle, under tc-netem added latency (10-300 ms), bandwidth caps and 1-10% packet loss; and mobile networks reproduced with ERRANT (PDF p.2-4).
- **Headline numbers.** "Stadia and GeForce Now transmit video up to 45 Mbit/s, while PS Now does not exceed 13 Mbit/s" (PDF p.1). "mobile networks can sustain high-definition gaming sessions only in case of good-quality 4G connections" (PDF p.3).
- **Limitations.** Network-only study; it does not measure device CPU, GPU, battery or thermal use on the phone, and the tested services are from 2020-21.

### B5. Enabling Real-Time Neural Recovery for Cloud Gaming on Mobile Devices
- **Citation:** Zhaoyuan He, Yifan Yang, Shuozhe Li, Diyuan Dai, Lili Qiu, Yuqing Yang (UT Austin; Microsoft Research Asia Shanghai). arXiv:2307.07847v4 (23 Oct 2023). URL: https://arxiv.org/abs/2307.07847
- **Local file:** `2023_he_neural_video_recovery_mobile.pdf` (PDF-READ, 20 pages; read through the abstract, the local-rendering measurement in Sec. 3, the mobile design and the conclusion).
- **Problem.** Lost or late frames in cloud gaming need recovery within an 80 ms budget.
- **Key idea.** Use game state to recover lost or corrupted H.264 frames with a neural network, with a mask from the decoder to mark which parts to recover (Abstract).
- **Measurement that matters for this slice.** Local rendering of three Unity demos on an iPhone 12 (Apple A14): Viking Village 20 fps, Nature 23 fps, Corridor 17 fps; "the first three games achieve only 17-23 frames per second (FPS) on the iPhone 12, which is insufficient to support a typical requirement of 30 FPS" (PDF p.4, Table 1). The laptop (i5-9300H, GTX 1650) reaches over 30 fps on the first three, but only 18 fps on a larger "Viking Village+" (PDF p.4). The games were "originally designed for high-end PCs" (PDF p.4).
- **Headline numbers.** Latency target below 80 ms; supports 30 FPS cloud gaming on iPhone 12 with the recovery pipeline (PDF p.2-3). The paper's evaluation is about recovery quality under network conditions, not device energy.
- **Limitations.** The measured local-rendering FPS is on an iPhone 12 (2020 hardware) with unity demos; the authors do not state whether the builds were optimised for mobile. No thermal or battery measurements in the paper text I searched.

### B6. Real-Time Neural-Enhancement for Online Cloud Gaming (River)
- **Citation:** Shan Jiang, Zhenhua Han, Haisheng Tan, Xinyang Jiang, Yifan Yang et al. (USTC). arXiv:2501.06880v1 (12 Jan 2025), preprint. URL: https://arxiv.org/abs/2501.06880
- **Local file:** `2025_jiang_river_neural_cloud_gaming.pdf` (PDF-READ, 15 pages; abstract, setup, conclusion, mobile latency section).
- **Problem.** Neural super-resolution (SR) for cloud-gaming video needs per-segment fine-tuning, which takes minutes.
- **Key idea.** Reuse fine-tuned SR models from a lookup table keyed on content features; prefetch models to the client (Abstract).
- **Headline numbers.** Reduces redundant training overhead by 44% and PSNR improvement 1.81 dB (Conclusion, PDF p.14-15). Mobile test: "Xiaomi 13 with Snapdragon 8 Gen2" client and an Intel Xeon Gold 6330 + NVIDIA A100 server (PDF p.8). Server-side latency averages 5.59 ms; "meets the real-time requirements for end-to-end latency on mobile devices" (PDF p.8).
- **Limitations.** The paper's own mobile figure is end-to-end latency, not battery, thermal or sustained-fps behaviour on the phone. I did not verify what the FPS rows near the end of the document (around 20-21 fps) measure, so I do not quote them. The paper reports SR at 720p-class output on the phone (SNIPPET, from the search summary; not confirmed in my reading).

### B7. LevelUp: A thin-cloud approach to game livestreaming
- **Citation:** Landon P. Cox, Lixiang Ao (Microsoft Research; UC San Diego). Local file name indicates SEC 2020; venue not verified from the PDF's first page.
- **Local file:** `2020_cox_levelup_thin_cloud.pdf` (PDF-READ, 11 pages; abstract, introduction, mobile SR design and energy evaluation).
- **Problem and idea.** Shift multi-bitrate transcoding of game livestreams from the cloud to the broadcaster's phone, using the phone's hardware encoder and neural SR (Abstract, PDF p.1).
- **Headline numbers.** "energy experiments show that LevelUp clients spend only 5% of their total battery capacity" (PDF p.2). This is for livestream encoding, not for running a game.
- **Platform policy finding.** "LevelUp can use only 50MB of memory" under Apple's ReplayKit2 broadcast extension limits (PDF p.5). This is the single most concrete iOS memory-policy number in the set.
- **Limitations (authors' words).** "we limited ourselves to H264" (PDF p.6). The energy measurement covers encoding and upload, not a 3D game's GPU/CPU load. The paper is from 2020 and uses 2019-era iPhones.

### B8. SWAM: Revisiting Swap and OOMK for Improving Application Responsiveness on Mobile Devices
- **Citation:** Geunsik Lim, Donghyun Kang, MyungJoo Ham, Young Ik Eom (Sungkyunkwan University; Samsung Research; Gachon University). arXiv:2306.08345v1 (14 Jun 2023). URL: https://arxiv.org/abs/2306.08345
- **Local file:** `2023_lim_swam_swap_oomk.pdf` (PDF-READ, 15 pages; abstract, background, design, evaluation, discussion and conclusion).
- **Problem.** Android's zram, swap and low-memory killer interact badly: killing processes or swapping them out hurts app relaunch.
- **Key idea.** Adaptive swap plus an "OOM Cleaner" that reclaims shared-object pages from swap, plus an "EOOM killer" that prefers low-init-cost victims (Abstract).
- **Evaluation.** Android device with 8 GB RAM (PDF p.1 area; Sec. 5). Results vs NAND-swap, zram and zram/NAND-swap baselines: "significantly reduces the number of applications killed by OOMK (6.5x lower), and improves application launch time (36% faster) and response time (41% faster)" (Abstract, PDF p.1).
- **Limitations.** The paper contains no dedicated limitations section. Its target is app relaunch on Android with 6-8 GB RAM, not games. Authors are partly Samsung employees (affiliation on title page).

### B9. Ariadne: A Hotness-Aware and Size-Adaptive Compressed Swap Technique (HPCA 2025, arXiv extended)
- **Citation:** Yu Liang, Aofeng Shen, Chun Jason Xue, Riwei Pan, Haiyu Mao, Nika Mansouri Ghiasi, Qingcai Jiang, Rakesh Nadig, Lei Li, Rachata Ausavarungnirun, Mohammad Sadrosadati, Onur Mutlu (ETH Zurich and others). arXiv:2502.12826v1 (18 Feb 2025). Acknowledgments thank HPCA 2025 reviewers (PDF p.15). URL: https://arxiv.org/abs/2502.12826
- **Local file:** `2025_liang_ariadne_compressed_swap.pdf` (PDF-READ, 15 pages; intro, design, evaluation, conclusion).
- **Problem.** Compressed-swap (zram) on Android makes app relaunch slow and burns CPU on compression and decompression.
- **Key idea.** Hotness-aware compression chunk size, plus speculative decompression based on locality (Abstract).
- **Evaluation setup.** Google Pixel 7 (8-core CPU: 2x Cortex-X1, 2x Cortex-A78, 4x Cortex-A55; 12 GB DRAM; 128 GB UFS 3.1; Android 14), zpool size 3 GB (PDF p.10). Headline: "reduces application relaunch latency by 50% and decreases the CPU usage of compression and decompression procedures by 15% compared to the state-of-the-art compressed swap scheme" (Abstract, PDF p.1).
- **Memory trend claim.** "memory footprint of applications and systems is expected to grow in the future, e.g., with the rise of emerging generative artificial intelligence (GenAI) models and augmented reality (AR) games" (PDF p.4). This is the authors' motivation, not a measured game footprint.
- **Limitations.** The paper does not contain a limitations section that I could find by text search. It evaluates five commonly used apps (YouTube, Twitter, BangDream and others), not AAA games (PDF page not mapped).

### B10. Measurement of PC games on phones and handhelds - none found (academic)
- Search results: Steam Deck, ROG Ally and Android Winlator/GameHub results are all hardware reviews, blogs or Reddit threads (SNIPPET). One blog quotes ~27 W for the Steam Deck OLED, another (unverified) claims throttling after 30-40 minutes, another reports FLIR thermal images and battery runtime of about two hours for Elden Ring and Tekken 7 (SNIPPET). None is peer-reviewed; none is used as evidence in the conclusions below. Searches of arXiv for Box64/Wine-on-ARM and mobile-gaming power studies found nothing I could read.

### B11. Asset storage, deduplication and on-demand delivery - none found (academic)
- Google Play and Samsung developer docs (SNIPPET): app bundles "reduce app size by 20% on average"; Play Asset Delivery modes; Basis Universal texture transcoding; warning that compression has run-time decompression cost. One non-arXiv IEEE TMC paper on update differencing for 200 apps was surfaced (SNIPPET, not read). No paper on install-size reduction for 50-150 GB games was found.

### B12. Other Part B items surfaced but not read
- GameStreamSR (IEEE / Penn State; mobile game-stream super-resolution, 2024): SNIPPET only, not downloaded.
- NSDI, SIGCOMM, MobiSys or MobiCom 2021-2026 cloud-gaming papers: the search returned none that I could open.
- Furion (see B3): not obtained.

---

## Closing lists

### (a) Open problems that multiple sources name and none solves
1. **Fast execution of foreign code without RWX memory on Arm64.** iLand: interpreter-based DBI is 15-90x native (Table 4); Titzer 2022: interpreters are about 10x slower than JITs; Ertl and Deegen give different interpreter-vs-JIT ratios on x86; Deegen's authors list "portability to the ARM architecture" as unfinished (PDF p.22). No source shows an Arm64, iOS, whole-game interpreter or translator at acceptable speed.
2. **Recapturing control on native-to-interpreted transitions.** iLand's core difficulty (PDF p.2); its fallback is "up to a thousand times slower" (PDF p.9). Callback-heavy runtimes (Swift witness tables) are not enumerable (PDF p.9). No other source addresses this for games.
3. **Client-side power and energy for gaming.** Outatime: "We have not focused on client power consumption" (PDF p.13). Kahawai motivates power savings but reports none (PDF p.1). LevelUp reports energy only for livestream encoding (PDF p.2). No source gives energy per hour of a 3D game on phone or cloud-offloaded play.
4. **Frame-rate on phones for PC-class 3D content.** NVR measures 17-23 fps on iPhone 12 for PC-targeted Unity demos (PDF p.4). Kahawai's software codec capped it at 720p (PDF p.7). Outatime's throughput limits with many impulse events (PDF p.13). No source delivers a sustained 60 fps on a 2020s phone for such content without a substitute (DiOShonored reaches 50 fps in a short early test, WEB-READ only).
5. **Memory budget on phones for big games.** Ariadne and SWAM study Android app relaunch on 8-12 GB devices, not games (PDF p.1 both). LevelUp hits a 50 MB limit under iOS broadcast extensions (PDF p.5). iLand reports 3.3-4.6 GB shared-cache footprints (PDF p.2-3). No source quantifies a 16-32 GB PC game's working set on an 8 GB phone.

### (b) Things that nobody has measured or built, as far as I can tell from what I read
1. A measured breakdown of CPU, GPU, memory, thermal and battery for a current AAA PC game running on a current phone (any game, any platform). Only DiOShonored's README numbers (single device, unverified, beta) and NVR's FPS table (iPhone 12, Unity demos) exist, and neither reports thermal or battery.
2. A whole-game, Arm64, no-JIT translator for iOS. iLand traces apps and SPEC; DiOShonored is a hand translation for one game on the user's computer.
3. Server-side ahead-of-time translation of a user's game delivered to a phone as a signed artifact. No paper or system I read does this. Legal status is unclear (A7 inference).
4. Collaborative (split) rendering of a modern (Metal/Vulkan, shader-heavy) game between a phone and a server. Kahawai (2015) and Outatime (2015) are the last such systems I read; the search found no 2021-2026 MobiSys/MobiCom/NSDI/SIGCOMM successor.
5. Interpreter-vs-JIT ratios measured on Arm64 for real game code. Wizard and Deegen measure Wasm kernels and Lua on x86 (PDF p.18 and p.20).
6. Deduplication or transcoding of game install assets as an academic study.

### (c) Assumptions that look questionable for large PC games on mobile hardware
1. **x86-measured results transfer to Arm64 phones.** Deegen runs on an x86-64 laptop and is x86-only (PDF p.6, p.20). Wizard's ratios are x86 measurements of Wasm kernels. Apple GPU and CPU characteristics differ.
2. **Interpreter slowdowns of about 10-90x are acceptable for games.** iLand's 15-90x is for SPEC CPU and apps, where latency is not frame-bound. A game has a 16.7 ms frame budget, so 15x on CPU work is not viable for the whole frame (inference from iLand's Table 4 and the 60 fps target).
3. **A 2004 engine (Doom 3) and 2015 hardware represent the game workload.** Kahawai (PDF p.8) and Outatime (PDF p.11-13) used Doom 3, Fable 3 and 2013-2015 hardware. Modern shader, memory and asset loads are far larger.
4. **Server-side cost is cheap.** Outatime's speculation multiplies server cost per branch "full cost of a normal execution" (PDF p.13). Cost per concurrent player is not measured in any source I read.
5. **Phone-side memory and storage look like Android app numbers.** Ariadne uses a 12 GB Pixel 7 (PDF p.10); SWAM uses 8 GB (PDF p.1). iOS limits (LevelUp's 50 MB, PDF p.5) are much tighter for extensions and may not apply to foreground games, but no source measures foreground game memory limits on iOS.
6. **Network RTTs and bandwidth.** Di Domenico's mobile numbers (PDF p.3) show HD cloud gaming needs good 4G; Outatime's "120 ms" masking is measured with injected delay on a LAN, not on live cellular networks (PDF p.11).
7. **Interpreter ratio claims in the literature disagree.** Ertl's intro says SwiftForth is 2-4x faster than Gforth; his conclusion says the two are "in the same ballpark" (PDF p.3 vs p.5). Any planning number should use a measured value, not a secondhand ratio.

### Binding constraint (CPU translation, GPU/graphics translation, memory, thermal/power, storage, or platform policy)
**No study settles it.** None of the 14 PDFs measures all of CPU, GPU, memory, thermal and battery for a large game on a phone, so none can rank them. The evidence that exists points in different directions:
- For code translation, the binding cost is CPU: interpreters run 15-90x slower than native (iLand Table 4, PDF p.11), and Titzer measures about 10x for wasm3 against an optimising JIT (PDF p.18). This is a CPU-side constraint and is the main reason a translated game would miss its frame budget.
- For rendering on the phone, NVR measures 17-23 fps on an iPhone 12 for PC-targeted demos (PDF p.4). That is a frame-rate result; the paper does not split the cause between CPU and GPU, so I cannot say which resource it binds on.
- For memory, the evidence is for apps and phones, not games: SWAM and Ariadne are about relaunch latency on 8-12 GB Android devices, and the only iOS memory number (LevelUp's 50 MB extension limit, PDF p.5) concerns extensions, not foreground games.
- For platform policy, the binding rule for translated game code is Guideline 2.5.2 (A7). It is a legal and distribution constraint, and I could not find a measurement that weighs it against the technical ones.
- For thermal and battery, the one measurement (LevelUp, 5% of battery for livestream encoding, PDF p.2) is not a gaming workload.

If forced to name one resource from what I read: CPU-side translation overhead is the best-supported binding constraint for code that must run without JIT (iLand, Titzer). The graphics side is supported only by NVR's single frame-rate table, and nothing in the set measures thermal or battery for a game. This is my reading, not a finding of any study.

---

## Items not downloaded and why (summary)
- Furion (B3): no open-access PDF found; ACM/IEEE paywall, snippets only.
- Marr et al. "Are We There Yet?": search result only; not downloaded (not in the 12-18 set).
- GameStreamSR, River-adjacent SR papers and other 2023-2025 venue papers: surfaced by search, not opened.
- UTM SE docs (docs.getutm.app), iSH blog (ish.app/blog/inside-ish): HTTP 404 on fetch.
- Apple guidelines and DiOShonored README: read via WebFetch model summaries, not raw text; check live.
- N64Recomp, XenonRecomp, Android ART/AOSP docs: SNIPPET only.

No PDF in this slice was found to be non-PDF after the single Kahawai correction. Total PDFs in the folder: 14 (all verified with `file`, all read as described above).
