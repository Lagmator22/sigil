# 07 Prior-art search: "Where does the frame go when a PC game runs on ARM through translation?"

Date of search: 2026-11-15. Method: web search plus fetches of primary pages where they were readable.
Status legend: OPENED = read the page or abstract; SNIPPET = seen only in search-result text, not opened; BLOCKED = fetch failed.
Tool note: the ACM PDF for the closest paper returned HTTP 403, and two academic PDFs (Ma et al./Pathania-era and a 2012-era NCSU-linked PDF) came back as undecodable binary. Their contents are therefore not verified.

## 1. Table of relevant studies

| # | Study (citation) | Year | URL | Platform | Workloads | Measured | NOT measured | Status |
|---|---|---|---|---|---|---|---|---|
| 1 | "ARMing x86 Games: Accelerating Binary Translation Using ..." (ACM DOI 10.1145/3711875.3729163) | ~2025 (DOI series; venue not confirmed) | https://dl.acm.org/doi/pdf/10.1145/3711875.3729163 | x86-to-ARM translation | Games (per title) | Per SNIPPET: EFLAGS emulation overhead; gains "up to 18%" on some workloads; QEMU comparison | Per-layer breakdown with GPU/Wine/power not confirmed | SNIPPET (fetch 403) |
| 2 | "Practical and Efficient x86-64 Emulation on RISC-V" (Tan, Liu, Chevalier, Chen, Liu, Fu), EuroSys 2026, pp. 192-207 | 2026 | https://researchr.org/publication/TanLCCLF26 | RISC-V (Box64 technique paper) | Microbenchmarks per SNIPPET | Per COSCUP abstract (SNIPPET): median 67% of native CPU on ARM64 microbenchmarks; median 4x over QEMU, up to 40x with wrapping | Games, GPU, power, Wine layer not confirmed | OPENED (researchr metadata); numbers SNIPPET |
| 3 | Box64 COSCUP 2026 talk "Box64 in Action" | 2026 | https://pretalx.coscup.org/coscup-2026/speaker/LSA8G9/ | Raspberry Pi 5, RISC-V | Steam games (title only) | Abstract numbers as in row 2 | Per-layer GPU/power | SNIPPET |
| 4 | FEX talk, Tony Wasserka, "Breaking architecture barriers: Running x86 games on ARM", FOSDEM 2026 Gaming devroom | 2026 | https://archive.fosdem.org/2026/schedule/event/3ZRNDY-fex/ | ARM with Wine, GPU | Windows games, Steam | Topics only | Any numbers, profilers, power | OPENED (abstract only; no figures) |
| 5 | "Performance and Power Consumption Characterization of 3D Mobile Games" (IEEE Computer, preprint page), authors per SNIPPET Ma, Deng, Dong, Zhong | ~2013 | https://cg4games.csc.ncsu.edu/2012/05/spotted-charactering-3d-mobile.html | TI OMAP3430, Snapdragon S2, Tegra 2 | Quake3, XRace | Performance and power; stages disabled at source level; geometry stage = leading bottleneck; game logic significant share of power | Modern APIs, Vulkan, translation, Wine, frame-time pacing | OPENED (blog page) |
| 6 | Pathania, Jiao, Prakash, Mitra, "integrated CPU-GPU power management for 3D mobile games", DAC 2014 | 2014 | https://www.comp.nus.edu.sg/~tulika/DAC14.pdf | Mobile SoC (Exynos 5410 per PDF metadata) | 3D mobile games | CPU-GPU power characterization (SNIPPET) | Translation layers; x86 | BLOCKED (undecodable PDF) |
| 7 | Roca et al., "Workload Characterization of 3D Games", IEEE IISWC 2006 | 2006 | https://hgpu.org/?p=4785 | Desktop PC | Modern PC 3D games, API-level and micro-architectural (Attila) | API call and microarch behaviour | Translation, ARM, power | SNIPPET |
| 8 | Intel, "3D Workload Subsetting for GPU Architecture Pathfinding", IISWC 2015 | 2015 | https://search.isc.ac/inventory/49/3682588.htm | GPU simulator | 3D frame traces | Subset selection vs parent under GPU frequency scaling | Translation, ARM | SNIPPET |
| 9 | Mitra and Chiueh, "Dynamic 3D graphics workload characterization and the architectural implications" | year not confirmed | https://search.isc.ac/inventory/49/3370322.htm | PC-class 3D | 3D graphics | Rasterization, framebuffer, texture memory, bus | Translation, ARM | SNIPPET |
| 10 | Ceballos et al., data demands of modern graphics rendering across games (NUS PDF) | ~2018 (from filename; not confirmed) | https://www.comp.nus.edu.sg/~tcarlson/pdfs/ceballos2018btsmaogwotg.pdf | GPU | Complex games vs simple apps | Memory bandwidth and reuse | Translation, power | SNIPPET |
| 11 | "Graphics Workload Library" (escholarship qt6kx6t4x6) | not confirmed | https://escholarship.org/content/qt6kx6t4x6/qt6kx6t4x6.pdf | Host GPU profiling + GPU simulator | 42 games, DirectX frame traces | Frame-trace profiling and prediction on simulator (SNIPPET) | Translation layers, ARM | BLOCKED (undecodable PDF); useful as trace-suite precedent |
| 12 | SNIP, IISWC 2020 (mobile game energy, event processing) | 2020 | (no URL captured) | Mobile | Mobile games | Energy, up to 32% saving claimed | GPU translation | SNIPPET |
| 13 | Qing Jiao thesis, mobile GPU DVFS workload characterization | not confirmed | https://escholarship.org/uc/item/8mq1n6sd | Mobile GPU | Mobile 3D workloads | Energy per frame, up to 18% over governors (SNIPPET) | Translation | SNIPPET |
| 14 | "Rosetta 2" benchmarks, AnandTech M1 Mac mini review (SPEC 2017 native vs Rosetta) | 2020 | https://www.anandtech.com/show/16252/mac-mini-apple-m1-tested/6 | Apple M1 | SPEC CPU2017 | gcc about half of native; fp about 70-80% (SNIPPET) | Games, GPU, power over time | SNIPPET |
| 15 | Dougall Johnson analysis of Rosetta 2 (cited via Mr. Tsai blog) | ~2020 | https://mjtsai.com/blog/wp-json/wp/v2/posts/37749 | Apple M1 | Code-level | Translate-once and call/return rewrite | Games | SNIPPET |
| 16 | Game Porting Toolkit 4 coverage (Macworld, Korben, AlternativeTo) | 2026 | https://www.macworld.com/article/3189951/apples-latest-game-porting-toolkit-beta-changed-how-i-think-about-mac-gaming.html ; https://korben.info/ja/game-porting-toolkit-4-windows-games-mac-apple-silicon.html | M4 Pro, M3 Max | About 20 AAA titles (reviewer count per SNIPPET); GTA V | FPS only | Per-layer breakdown, power, thermal | SNIPPET (press) |
| 17 | GPTK 1 mixed results (Linus Tech Tips, Colin Cornaby) | 2023 | https://rosetta.to/u/linustechtips/mac-gaming-sucks-but-that-s-changing-apple-game-porting-toolkit | Apple Silicon | Cyberpunk, Hollow Knight, Elden Ring | FPS | Per-layer | SNIPPET |
| 18 | Prism/WoA: AVX2 emulation slower than SSE (RemObjects blog) | 2026 | https://blogs.remobjects.com/2026/02/17/nerdsniped-windows-arm-emulation-performance/ | Windows ARM, Parallels on M2 | 21 math ops | Instruction-throughput ratio | Games, power | SNIPPET |
| 19 | Prism instruction-count claim (Geekbench 7 analysis, secondary) | 2025-26 | https://zeli.app/story/49651107 | Windows ARM | Geekbench | About 2x aarch64 instructions under translation | Games | SNIPPET (secondary) |
| 20 | Snapdragon X WoW emulation benchmark (feedbagel) | 2025-26 | https://feedbagel.com/post/benchmark-analysis-world-of-warcraft-performance-on-snapdragon-x-elite-native-ar | Snapdragon X Elite | WoW Retail | Native vs x86 FPS (30-35 vs 50-55 at 1080p medium, SNIPPET) | Per-layer, power | SNIPPET (blog) |
| 21 | LTT Labs, "ARM On Windows is Sparking a Fight It Might Win" | 2026-07 | https://www.lttlabs.com/articles/2026/07/01/arm-on-windows-is-sparking-a-fight-it-might-win | Windows ARM | Cyberpunk, SotTR etc. | FPS with native builds where possible (SNIPPET) | Per-layer breakdown | SNIPPET |
| 22 | XDA, 22 games 2006-2015 on RTX Spark ARM | 2026 | https://www.xda-developers.com/tested-two-decades-of-windows-gaming-history-on-arm-rtx-spark-nvidia/ | Arm + RTX Spark | 22 games | Pass/fail and qualitative loss | Profiling | SNIPPET |
| 23 | DXVK vs D3D overhead, forum and developer threads (WineHQ wine-bugs; NVIDIA forum up to ~30% DX12 claim) | 2019-2025 | https://list.winehq.org/archives/list/wine-bugs@list.winehq.org/message/AVRGWQ2QXTE3MHL6774YAGRZ6VNRPJC7 | x86 | Varied | Anecdotal | Controlled per-layer | SNIPPET |
| 24 | XDC 2021, "A new CPU performance scaling proposal for tuning VKD3D-Proton" | 2021 | https://app.media.ccc.de/v/xdc2021-17-a_new_cpu_performance_scaling_proposal_for_tuning_vkd3d_proton | x86 AMD | Horizon Zero Dawn | CPU frequency scaling | Per-layer overhead breakdown | SNIPPET |
| 25 | DXVK 2.7 CPU overhead reduction (PCGH) and DXVK 3.0 (GamingOnLinux) | 2025-26 | https://www.pcgameshardware.de/Linux-Software-26761/News/DXVK-2-7-macht-Linux-Gaming-besser-1476558/ | x86 Linux | FF14, GoW, Watch Dogs 2 | Release-note level | Methodology | SNIPPET |
| 26 | Shader stutter: SCSKiller developer benchmarks (RTX 5090, FF7 Rebirth) | 2025-26 | https://xenospectrum.com/en/scskiller-shader-stutter-precompile-limits/ | PC x86 | FF7 Rebirth | Stalls of 20 ms or more, 19 to 0 after precompile (developer's own tool) | ARM, translation | SNIPPET |
| 27 | Steam Deck and ROG Ally throttling, Gamers Nexus OLED review | 2023-24 | https://gamersnexus.net/handheld-pcs/valve-goes-hard-steam-deck-oled-review-benchmarks-vs-asus-rog-ally-z1-extreme-deck-lcd | x86 handhelds | Multiple | Frame-time pacing, thermals, clock drop after 1-2 min | Translation | SNIPPET |
| 28 | Steam Deck undervolt test (HotHardware) | 2023-24 | https://hothardware.com/reviews/steam-deck-undervolting-tested-a-little-extra-battery-life-and-performance | Steam Deck | Hitman 3, Witcher 3 | 99th-percentile frame time; battery life | Translation | SNIPPET |
| 29 | Notebookcheck Steam Deck OLED vs Switch 2 | 2025 | https://www.notebookcheck.net/Steam-Deck-OLED-leads-at-24-W-but-Switch-2-delivers-2-5x-more-FPS-at-8-6-W-TDP-in-the-latest-detailed-comparison.1052877.0.html | Handhelds | Unnamed | Power from battery depletion; FPS hand-counted from video | Translation | SNIPPET (small-sample, method weak) |
| 30 | Yuzu on Android (Snapdragon, Turnip) thermal claim | 2023 | https://www.xda-developers.com/yuzu-emulator-android-released/ | Android Snapdragon | Switch titles | None measured; team estimate of 30-50% throttling loss | Measured power | SNIPPET (secondary) |
| 31 | Winlator / GameNative / GameHub 720p comparison | 2026 | https://tech-insider.org/winlator-vs-gamenative-vs-gamehub-2026/ | Snapdragon 8 Elite | Cyberpunk, others | Table did not render | Any per-layer data | SNIPPET (editorial) |
| 32 | Qualcomm X Elite game testing claims (1,200 titles, "GPU bound") | 2024 | https://www.pcgamer.com/hardware/processors/qualcomm-says-its-tested-1200-x86-windows-games-on-its-new-x-elite-arm-chip-but-wont-say-how-well-they-actually-run | Snapdragon X Elite | Claimed 1,200 games | Vendor claim | Any data | SNIPPET |

Also seen, not relevant enough to table: SPEC CPU2026 characterization arXiv 2608.27710 (no translation content seen); arXiv 2605.08419 (static whole-binary translation, not games); IEEE/Tulika DAC 2014 entry in row 6.

## 2. Verdict

**(1) Does a peer-reviewed per-layer breakdown of translated PC games on ARM already exist?**
Not found in what I could check. Closest evidence: the ACM paper "ARMing x86 Games" (row 1) is explicitly about accelerating binary translation for games on ARM, and its SNIPPET says it targets EFLAGS overhead with gains "up to 18%". The EuroSys 2026 Box64/FEX-style paper (row 2) reports CPU microbenchmark figures (median 67% of native), not game-level layer splits. I could not read the full text of either, so I cannot rule out that row 1 contains a CPU-side breakdown of game code. That is the single most important thing to check before any novelty claim.

**(2) Coverage of the proposed study.**
- Covered in part: CPU translation overhead for games (row 1, row 2); mobile 3D game power and GPU stage bottlenecks (rows 5, 6, 12, 13, all 2012-2020 era, pre-Vulkan, no translation); PC game GPU trace characterization (rows 7, 8, 9, 10, 11); Apple GPTK and Windows-on-ARM FPS comparisons (rows 14-22, press or blog only); handheld throttling and frame pacing on native x86 (rows 27-29, press only); shader stutter (row 26, tool-developer data, x86 only).
- Uncovered, as far as found: a controlled, multi-layer breakdown of one translated game run (translated game code / translator / Wine / graphics translation) with GPU time and bandwidth; a combined stutter-plus-translation analysis; long-session power and thermal on Apple Silicon, Snapdragon and Prism with a native-x86 baseline. Note that Wine/DXVK overhead on native x86 has only anecdotal evidence (row 23).

**(3) Methodology worth adopting (from the closest studies, where stated).**
- Row 5 disabled pipeline stages at source level to attribute cost: a useful attribution technique, although its details were not readable here.
- Row 11 profiled frames on a host GPU and then predicted simulator behaviour, which supports a trace-replay design.
- Row 8 chose representative frame subsets, which is relevant to running long sessions cheaply.
- Row 26's tool counts stalls above a fixed threshold (20 ms) on cold versus warm caches. The same threshold idea applies to measuring stutter.
- Row 22 and row 28 used frame-time percentiles (99th) and battery-depletion power, both weak. Pitfalls named in sources: FPS-only comparisons, hand-counted FPS from video (row 29), and unreported driver versions (row 31).
- Row 2 and row 1 report median and ratio figures against a named native baseline; the new study should do the same.
- Pitfall noted in row 24: CPU frequency scaling confounds measurements, so pin governors.

**(4) Venues that have accepted comparable work recently.**
- EuroSys 2026: row 2 (x86-64 emulation on RISC-V).
- ACM DOI series 3711875 (venue not confirmed): row 1 (ARM game binary translation).
- IISWC: 2006 (row 7), 2015 (row 8), 2020 (row 12, mobile games energy). Still the main home for workload characterization of games.
- DAC 2014 (row 6), IEEE Computer 2013 (row 5): mobile game power.
- ASPLOS, ISCA, MICRO, PACT, HPCA 2025-26: not checked in this search.

**(5) Honest novelty estimate: incremental to substantial, leaning substantial for the combined framing, but not "nobody has done it".**
Reasons:
- The claim "nobody has published this" is at real risk from row 1 and row 2, which are recent and close in topic. Read both in full first.
- Individual layers are well covered: translator overhead (rows 1, 2), mobile game power and GPU bottlenecks (rows 5, 6), PC game GPU trace characterization (rows 7-11), GPTK and WoA FPS (press). The genuinely open gap appears to be the joint, measured, multi-layer, long-session characterization on ARM with a native-x86 power-matched baseline. Evidence found for this gap is an absence of hits, not a positive review, so it should be treated as a hypothesis until a second search pass (ASPLOS, ISCA, MICRO, IISWC 2024-26 proceedings directly) is done.
- Press-only data (rows 14-22, 27-29) confirms that the question is live and unmeasured in a controlled way. That supports the motivation but does not count as prior art.

## 3. Limits of this search
- Not opened: ACM row 1 (403); row 6, 7 (in part), 10, 11 PDFs (undecodable); SNIP IISWC 2020 (no URL); Mitra and Chiueh; Intel IISWC 2015; EuroSys 2026 full text.
- Not checked: IEEE Xplore and ACM DL search for IISWC/MICRO/ASPLOS 2021-26; FEX/Box64 developer blogs in depth; Asahi Linux gaming posts; Mesa trace CI; apitrace/gfxreconstruct public trace repositories; 3DMark internals; Digital Foundry GPTK analysis (the search returned nothing usable).
- Every number above that comes from a SNIPPET (press, blog, search summary) is unverified against the original source.
