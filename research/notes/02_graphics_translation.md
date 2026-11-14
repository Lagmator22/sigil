# 02 Graphics API translation, shaders, and desktop-vs-mobile GPU architecture

Date: 2026-11-15. Scope: D3D11/12 translation layers, shader compilation and cross-compilation, tile-based (TBR/TBDR) vs immediate-mode GPUs, mobile driver quality, mobile ray tracing, texture compression and neural texture compression.

Status of sources: 16 PDFs downloaded to `/Users/lagmator22/sigil/research/papers/02_graphics_translation/` and verified with `file`. Every PDF was opened with the Read tool. Reading depth varies and is stated per entry. "Limitations" quotes come only from pages I actually read. Where a claim comes from a search snippet and not from a document I opened, it is marked SNIPPET.

Reading-depth key: **F** = read in depth (intro, method, evaluation, and the limitations or conclusion section). **P** = partial (intro and some results; limitations section not read). **S** = slides or short talk.

---

## A. Papers

### 1. Niketan, Shrivastva, Srivastava, Mishra (CrossGL), 2025, "CrossTL: Hub-Based Translation of GPU Programs and the Preservation of Source-Language Rules"
- URL: https://arxiv.org/abs/2508.21256 (PDF: https://arxiv.org/pdf/2508.21256). arXiv v2 is dated 18 Oct 2026 in its margin.
- Local file: `2025_Niketan_CrossTLHubTranslation.pdf`. Reading depth: **F** (pp. 1-3, 9-10).
- Problem: GPU languages (GLSL, HLSL, MSL, WGSL, SPIR-V, CUDA) share syntax but differ in semantics (signed overflow, division by zero, NaN handling, FP contraction). A hub-based source-to-source translator can silently change meaning. Key idea: record each operation's source-language rule through the hub ("rule carrying", CrossTL-R) and refuse or fail-closed where a target cannot implement it.
- Evaluation: 66 hazard kernels in six languages, run on an Apple GPU and on Mesa CPU drivers, plus 102 held-out random kernels and 2,585 third-party translation units. Baselines: SPIRV-Cross, naga, Tint, Slang. Headline from abstract: carrying the rules removes 32 of 37 divergences on the carried rules; none of 462 held-out executions diverge; on third-party code, established translators "produce valid output more often in 31 of 39 comparisons"; carrying the rules changes validity by at most 0.2 points. An SMT check finds 13 of 131 rule-table entries unsound as recorded.
- Important scope note: this is a **correctness/semantics** paper. Its metrics are divergence and validity. I found no frame-time or performance measurement in the sections I read.
- Limitations and open problems (quotes):
  - p. 9-10: the rule table has "9 x 11 = 99 entries, of which 15 are native, 80 are polyfill entries and 4 refusals". Polyfills are "faithful only to the extent that the emitter's lowering of each polyfill ... is faithful".
  - p. 10 (abstract): "the five that remain are MoltenVK wrap-around failures, three of which a conformant Vulkan driver for the same GPU reproduces in an exploratory run." This means that part of the residual error is in the driver, not the translator.
  - p. 9-10: "Records must be per operation ... CrossTL-R does neither." Scope of the guarantee is limited to the operators in its table, which the authors say covers "18 classes of operations".
- Relevance to the goal: a hub-based approach to translating shaders for MSL/SPIR-V targets, and its correctness-by-table method, could matter for a phone port of D3D shaders. It does not address performance.

### 2. Anglada, de Lucas, Parcerisa, Aragón, González, Marcuello, 2018, "Rendering Elimination: Early Discard of Redundant Tiles in the Graphics Pipeline"
- URL: https://arxiv.org/abs/1807.09449 (PDF: https://arxiv.org/pdf/1807.09449). arXiv v1, 25 Jul 2018. I did not confirm a peer-reviewed venue from the pages I read.
- Local file: `2018_Anglada_RenderingElimination.pdf`. Reading depth: **F** for pp. 1-5 and the mechanism; **P** for the evaluation section (I read only the abstract and the figure that I could see).
- Problem: on tile-based GPUs, much of the energy goes to rendering tiles that are identical to the previous frame. Key idea: compute a CRC32 signature over each tile's inputs (primitives and scene constants) during binning, store the signatures on-chip, and skip the whole raster pipeline for tiles whose signature matches the previous frame.
- Measured evidence (from the paper): Fig. 2 (p. 2) shows the share of tiles that are equal to the previous frame across 50 frames. Most camera-motion games are above 80%, while `mst` and `ter` are much lower. The abstract claims an average 1.74x speedup and 43% energy reduction for the GPU/memory system on "widely used Android applications". I did not verify the simulator or measurement methodology in Section IV.
- Limitations (quotes, p. 5): RE "is disabled" when shaders or textures change, and "RE could also be disabled during one frame periodically to guarantee Frame Buffer refreshing." The authors state that "RE is specifically targeted to an important segment of less sophisticated applications that cover a large fraction of the mobile market."
- Relevance: this is the best published example I found of a mobile driver or hardware technique that exploits frame-to-frame structure to skip tile work. It assumes it can see all inputs of a tile before rasterisation, which a translation layer that reorders state changes could break. It is also not built for games that change many resources per frame, which is what a big PC title often does.

### 3. Ceballos, Sembrant, Carlson, Black-Schaffer, 2018, "Behind the Scenes: Memory Analysis of Graphical Workloads on Tile-based GPUs"
- URL: https://www.comp.nus.edu.sg/~tcarlson/pdfs/ceballos2018btsmaogwotg.pdf (author-hosted PDF; I did not verify a DOI or venue beyond what the PDF shows).
- Local file: `2018_Ceballos_BehindTheScenesTBR.pdf`. Reading depth: **F** (pp. 1-2, 9-10). Evaluation pages read in part.
- Problem: GPU memory traffic is dominated by data sharing that depends on scheduling and caching, and this is poorly understood. Key idea: a taxonomy of reuse (inter-frame, inter-scene, inter-task) and a limit study that measures bandwidth under "perfect" sharing at each level.
- Evaluation: a common 4-core GPU configuration with 32 kB private caches and a shared last-level cache from 128 kB to 8 MB; benchmarks include Manhattan, Heaven, Valley, Tesseract, OpenArena, TRex, Xonotic, Chrome. Baseline is a Z-scheduler. Headline numbers (abstract): bandwidth can be "reduced by 43% on average" with reuse between tasks and scenes; inter-task alone "15% (up to 31%)"; inter-scene "up to 60% (up to 75%)".
- Caveat (quote, p. 10): "we assume that scenes that are reusing data from previous scenes will hit in the shared cache." These are limit-study upper bounds. They are not measured speedups.
- Limitations (paper's own framing, p. 9): "Modeling perfect inter-scene sharing is analogous to ... wherein we assume ...". The paper is explicit that it is a limit study with "perfect" sharing.
- Relevance: gives the reuse structure that a mobile translation layer would need to preserve. It does not model a D3D11/12 runtime, and its benchmarks are not from the games in question.

### 4. Ortiz, Corbalán-Navarro, Aragón, González, 2022, "MEGsim: A Novel Methodology for Efficient Simulation of Graphics Workloads in GPUs"
- URL: DOI 10.1109/ISPASS55109.2022.00007 (IEEE ISPASS 2022). PDF was taken from https://webs.um.es/jlaragon/papers/ortiz_ISPASS22.pdf (author page).
- Local file: `2022_Ortiz_MEGsim.pdf`. Reading depth: **P** (pp. 1-2 only; I did not read the results section).
- Problem: cycle-accurate simulation of a mobile TBR GPU is very slow. The paper quotes "simulating a 500-frame video sequence ... can take up to one day in a state-of-the-art simulator." Key idea: pick a small set of representative frames by clustering per-frame characteristics (vertex/primitive counts and shader invocations), SimPoint-style.
- Headline numbers (abstract): average speedup of 126x on popular Android games, with relative errors of 0.84% for total cycles, 0.99% for DRAM accesses, 1.2% for L2, 0.86% for tile-cache accesses. Intro (p. 70): random sub-sampling "requires 58.5x more frames to reach the same accuracy."
- Relevance: a methodology for evaluating a translation or mobile-driver change at a fraction of the simulation cost. It is also a warning: it validates against a simulator, not against real hardware.

### 5. Joseph, Aragón, Parcerisa, González, 2023, "Boustrophedonic Frames: Quasi-Optimal L2 Caching for Textures in GPUs"
- URL: DOI 10.1109/PACT58117.2023.00019 (PACT 2023). PDF from https://webs.um.es/jlaragon/papers/joseph_PACT23.pdf.
- Local file: `2023_Joseph_BoustrophedonicFrames.pdf`. Reading depth: **P** (pp. 1-2 and 5-6; the evaluation and limitations sections were not read in full).
- Problem: textures make up a large share of main-memory traffic on mobile GPUs. Key idea: traverse tiles in alternating (boustrophedonic) order each frame. A formal argument shows this makes an LRU cache quasi-optimal for the texture trace, with no hardware overhead.
- Measured evidence (intro, p. 124): 36% of memory accesses are texture accesses; "99% of texture accesses to the L2 are block reuses, 44% of which can be attributed to frame-to-frame coherence." Claimed result: "a 2% speedup and a 9.9% decrease in memory hierarchy energy" (p. 125).
- Caveat: the proof is for a model of the trace as a circular sequence. The authors approximate real traces as circular and measure how close that is. Their own words (p. 125): "a very simple solution is very close to optimal".
- Relevance: a no-cost mobile-specific idea that depends on the tile order. A translation layer that reorders draws or changes tile order would need to keep this property.

### 6. Arnau, Parcerisa, Xekalakis, 2013, "Parallel Frame Rendering: Trading Responsiveness for Energy on a Mobile GPU"
- URL: DOI not checked. Author PDF from https://people.ac.upc.edu/jmanel/papers/pact13.pdf. Venue as printed in the PDF: PACT 2013.
- Local file: `2013_Arnau_ParallelFrameRendering.pdf`. Reading depth: **P** (pp. 1-2 and 3-4; the evaluation section was not read).
- Problem: textures dominate mobile GPU memory bandwidth. Key idea: split the GPU into two clusters that render two consecutive frames at once, so each texture is fetched once for two frames.
- Measured evidence (intro, p. 1-2 of PDF): "62% of the bandwidth to system memory is employed for fetching textures" across commercial Android games; "consecutive frames share 96% of the texture addresses" on average. Claims: "28% memory bandwidth savings", "19% energy savings", "10% speedup" (abstract).
- Limitations (quote, abstract and p. 3): "the input delay latency for PFR compared with traditional systems" increases. The authors estimate input lag rising from "16 ms" to "48 ms" at 60 FPS (Section III-B). They also propose a reactive variant, R-PFR, that disables PFR when the user is giving input.
- Caveat: the baseline is modelled on an ARM Mali 400-MP, and the paper is from 2013 on hardware that is now obsolete. I did not read the methodology section to see whether the numbers come from simulation or hardware.

### 7. Ma, Deng, Dong, Zhong, 2013, "Characterizing the Performance and Power Consumption of 3D Mobile Games" (IEEE Computer)
- URL: DOI not checked. PDF from https://graphics.cs.uh.edu/wp-content/uploads/papers/2012/2013-Computer-MobileGameAnalysis-preprint.pdf (author preprint).
- Local file: `2013_Ma_CharacterizingMobileGames.pdf`. Reading depth: **P** (pp. 1-2 only; results not read).
- Problem: where does time and power go in a mobile 3D game? Method: a five-stage abstract pipeline, with stages selectively disabled to measure each one's contribution, on three phones from roughly 2009-2011 (Motorola Droid / OMAP 3430 and PowerVR SGX 530, HTC EVO / Snapdragon S2 and Adreno 200, Motorola Atrix 4G / Tegra 2 and GeForce ULV). Benchmarks: Quake 3 and XRace.
- Headline (abstract): "the geometry stage is the main bottleneck in 3D mobile games and ... game logic significantly affects power consumption."
- Relevance: an early per-stage breakdown of a mobile game, which is the kind of breakdown the open-problems list calls for. It is dated, uses OpenGL ES 2.0 era games, and does not use D3D.

### 8. He, Foley, Fatahalian, 2016, "A System for Rapid Exploration of Shader Optimization Choices" (Spire)
- URL: DOI 10.1145/2897824.2925923 (SIGGRAPH 2016 / ACM TOG 35(4)). PDF from https://d1qx31qr3h6wln.cloudfront.net/publications/he16_spire.pdf (linked from the NVIDIA Research page).
- Local file: `2016_He_SpireShaderOptimization.pdf`. Reading depth: **P** (pp. 1-2, 9-10).
- Problem: shader optimization choices (frequency reduction, approximation, baking, LOD) are scattered across an engine's pipeline and are hard to explore. Key idea: a rate-based shading language where a shader can overload its terms with alternative definitions, plus a compiler that generates the variant kernels.
- Measured evidence: results on "an Intel i7-5820K CPU and an NVIDIA GeForce GTX980 Ti GPU" (p. 9). Terrain scene frame times: 7.8 ms full quality, 3.4 ms LOD1, 3.1 ms LOD2 (Fig. 5). Barrel and couch LODs are reported in Fig. 7. Instancing with shader LOD: 17 ms vs 33 ms for 10,000 objects (p. 10).
- Limitations (quote, p. 2): "the exploration of low-level intra-kernel optimizations (register allocation, instruction orderings, etc.) is a non-goal of our system." Also, the paper targets engine-specific pipelines and its implementation is "specific to one engine". The design is explicitly for a desktop GPU.
- Relevance: a precedent for automated LOD and variant generation of shaders. It has no mobile measurement and no link to D3D/DXIL input.

### 9. Frolov, Sanzharov, Albert, Raenchuk, Voloboy, 2024, "CrossRT: A cross platform programming technology for hardware-accelerated ray tracing in CG and CV applications"
- URL: https://arxiv.org/abs/2409.12617 (PDF: https://arxiv.org/pdf/2409.12617). Preprint; the PDF header says "Preprints 2024".
- Local file: `2024_Frolov_CrossRT.pdf`. Reading depth: **P** (pp. 1-3, 14-15).
- Problem: ray tracing code is tied to vendor APIs (OptiX, DXR, Vulkan RT). Key idea: write the algorithm once in C++, then translate it to GPU shader code, with a software fallback for hardware without RT.
- Evaluation: parallel BVH construction and traversal, against Embree. Mobile tests on Snapdragon 8 Gen 1 with Adreno 730 (Table 2 construction; p. 15). On the mobile GPU, sponza construction takes 14.9 ms (Ours, GPU) vs 13.9 ms (Embree). The "speed-up" column (0.8-1.8 in that table) does not match the printed times in a way I could reproduce from the table, so I have not used it. Table 3 is labelled as "a mobile system" but lists desktop hardware (Core i7-9700K, RTX 2070). Treat that table as mislabelled.
- Limitations and open problems (quote, p. 2-3): "Vulkan ... development is approximately five times more labor-intensive ... compared to OptiX." The authors also say that "some ray tracing features (such as motion blur) are available in Vulkan only as vendor-specific extensions." For mobile, they note that "current mobile GPUs" lack ray tracing pipelines, so they emulate virtual calls with specialization constants.
- Relevance: the only mobile ray-tracing measurement in this slice. It is about programming, not about translating existing D3D RT code.

### 10. Tomás, Aragón, Parcerisa, González, 2026, "Design of a GPU with Heterogeneous Cores for Graphics" (KHEPRI)
- URL: https://arxiv.org/abs/2601.22862 (PDF: https://arxiv.org/pdf/2601.22862). arXiv v1, 30 Jan 2026.
- Local file: `2026_Tomas_KHEPRIHeterogeneousGPU.pdf`. Reading depth: **P** (pp. 1-6; the results section and limitations were not read).
- Problem: tiles in a frame differ in memory intensity. Key idea: split the TBR GPU into two raster units, one with compute-specialised cores and one with memory-specialised cores, and assign tiles by predicted memory intensity, taken from the previous frame.
- Evaluation: TEAPOT, a cycle-accurate simulator that runs unmodified Android applications (p. 6), with a baseline "to closely resemble a modern ARM Valhall mobile GPU". Abstract: 9.2% average performance gain, 7.3% frame-rate gain, 4.8% energy reduction, "without any hardware overhead" (the authors' claim).
- Assumption, stated by the authors (quote, p. 3): "Although vendors have not disclosed detailed information on the microarchitecture of shader cores in modern low-power TBR GPUs, we assume a plausible design ..."
- Relevance: a current (2026) mobile-TBR architectural idea that uses frame-to-frame coherence, the same source of structure as Rendering Elimination and PFR. Its results depend on a simulator and an assumed shader-core design.

### 11. Fujieda, Harada (AMD), 2024, "Neural Texture Block Compression" (NTBC)
- URL: https://arxiv.org/abs/2407.09543 (PDF: https://arxiv.org/pdf/2407.09543). The file is v2 (23 Oct 2024).
- Local file: `2024_Fujieda_NeuralTextureBlockCompression.pdf`. Reading depth: **F** (pp. 1-8). I did not find a separate limitations section; the discussion is in the results text.
- Problem: BC textures are fixed-rate, so a material with hundreds of 4k textures takes gigabytes. Key idea: a small MLP per material predicts endpoints and weights (or colours) that are then encoded as ordinary BC1/BC4 blocks, so shaders need no change.
- Evaluation: 10 materials from ambientCG and Poly Haven at 4k; AMD Radeon RX 7900 XT on Windows; reference is BC computed with Compressonator. Headline (abstract): "up to about 70% less storage footprint". Concrete: conservative mode 26.74 MB vs 41.6 MB for reference BC (about 40% of the storage, about 15% PSNR loss); aggressive mode 13.37 MB (about 20% PSNR and 10% SSIM loss). Training: "within 10 minutes" (aggressive) and 16 minutes (conservative) for six 4k textures (p. 8). Inference overhead: 25.57 ms (BC1 only) to 49.84 ms (BC1+BC4) in Table 1 (p. 8).
- Limitations (quote, p. 2): "NTBC is meant to reduce the texture footprint on the disk. Network weights are stored in the disk ... Then inference is executed to reconstruct block-compressed texture data which are copied to VRAM." This is a disk-and-load-time saving, not a VRAM saving.
- Inconsistency: the reference BC size is "40 MB" in Fig. 6 and "41.6 MB" in the text (p. 7). I cite both.
- Relevance: directly relevant to 8-16 GB shared memory. Reduces install size and load-time I/O, not runtime residency. Mobile is not evaluated.

### 12. Vaidyanathan, Salvi, Wronski, Akenine-Möller, Ebelin, Lefohn (NVIDIA), 2023, "Random-Access Neural Compression of Material Textures"
- URL: https://arxiv.org/abs/2305.17105 (PDF: https://arxiv.org/pdf/2305.17105). Venue from the PDF: ACM Trans. Graph. 42(4), SIGGRAPH 2023, DOI 10.1145/3592407.
- Local file: `2023_Vaidyanathan_RandomAccessNeuralCompression.pdf`. Reading depth: **F** (pp. 1-2, 11-12, 17-18).
- Problem: materials need many textures and mips, and storage grows faster than detail. Key idea: a per-material neural decoder that jointly encodes all channels and mip levels, decoded with random access on the GPU. The paper compares against BC, ASTC 12x12, AVIF and JPEG XL.
- Evaluation: 20-texture-set evaluation; compression of a 4k 9-channel material in "1-15 minutes on an NVIDIA RTX 4090" (intro, p. 1:2). Claims: "16x more texels at the same storage", and better quality than AVIF or JPEG XL at the same low bitrate, from their Fig. 1 and Fig. 17. Table 5 (p. 1:11): PSNR 36.22 dB at 1 channel (2.19 bpp), 28.71 dB at 9 channels (0.244 BPPC).
- Limitations (quotes, pp. 1:11-1:12): "Our method relies heavily on channel correlation, and can be very sensitive to any alignment errors." "Our method relies on storing all textures within a single compressed material at the same resolution." On decompression: "Our method always decompresses all material channels. ... This can be a limitation" when only part of a material is used. On filtering: "Unrolled filtering is computationally expensive, and stochastic filtering can introduce flickering." On anisotropic filtering: "a software implementation of anisotropic filtering with NTC would be prohibitively expensive for real-time rendering."
- Relevance: the best-documented route to lower texture memory for a game. The authors say decoding adds "a modest timing overhead as compared to simple BCx algorithms (which executes in custom hardware)" (p. 1:12). No mobile hardware is evaluated.

### 13. Weinreich, De Oliveira, Houdard, Nader (Ubisoft La Forge), 2024, "Real-Time Neural Materials using Block-Compressed Features"
- URL: https://arxiv.org/abs/2311.16121 (PDF: https://arxiv.org/pdf/2311.16121). Venue from the PDF: Computer Graphics Forum (Eurographics 2024), DOI 10.1111/cgf.15013.
- Local file: `2024_Weinreich_RealTimeNeuralMaterialsBC.pdf`. Reading depth: **F** for the method and the limitations (pp. 1-2, 10-11). The results section (pp. 6-9) was not read.
- Problem: neural materials need features that fit in GPU memory and a decoder cheap enough to run per pixel. Key idea: store features as BC6-compatible blocks, emulate BC6 decompression during training, then export as ordinary BC6 textures. The decoder is a very small network that runs in a shader.
- Evaluation: a Ukulele material and PBR material sets; PSNR comparisons against BC and NTC variants in Fig. 13-14 (e.g. BCf-1K at 1.77 MB matches a 512-resolution 8-channel config). Training: "our PyTorch implementation of the training pipeline requires about 140 minutes for 200K iteration steps" (p. 11).
- Limitations (quotes, p. 10): "Our reconstructed material can experience layer bleeding and color shift." "Our model may struggle to learn high-frequency details ... a direct consequence of having neural features with only 3 channels and a very small decoder network." Section 6.5 also says "the more the partition shape is aligned with the content of the data ... the better the compression," which makes the partition choice matter.
- Relevance: a neural-material encoding that uses existing BC hardware paths, so it does not need new GPU features. Real-time claims are for "consumer-level hardware" (p. 11). No mobile device is named.

### 14. Hollings (Brenwill Workshop / Khronos), 2023, "MoltenVK: Layering Vulkan over Metal" (Vulkanised 2023 slides)
- URL: https://dev.vulkan.org/user/pages/09.events/vulkanised-2023/vulkanised_2023_moltenvk_application_portability_with_vulkan_on_metal.pdf
- Local file: `2023_Hollings_MoltenVKVulkanised.pdf`. Reading depth: **S** (slides 1-9; the deck extracted to 9 slides).
- Key content: MoltenVK is "a layered implementation of Vulkan on Metal, which adds some unavoidable memory and performance overhead" (slide 6). "Transpiling shaders from SPIR-V to MSL can sometimes introduce shader inefficiencies (vs hand-tuned shader code)" (slide 6). "Performance issues often only show up in particular game contexts, depending on how a game's use of Vulkan maps to Metal" (slide 6). "Functional limits of the underlying Metal API" (slide 5). CTS status: Vulkan 1.2 + extensions "322K pass, 10K fail (3.2%)" (slide 5). Slide 7 quotes a LunarG 2021 developer survey; by eye, roughly 27% of commercial Vulkan developers ship on MacOS via MoltenVK and about 18% on iOS.
- Evidence strength: the deck gives no frame-time measurements. The claims are the maintainer's own.
- Relevance: the Khronos maintainer names the same two sources of overhead (layer cost and shader transpilation) that a D3D-to-Metal path would have. The lack of numbers is itself a finding.

### 15. Piliaiev (Igalia), 2025, "Turnip: Improving performance without compromising correctness" (talk slides)
- URL: https://www.igalia.com/downloads/slides/DanyloPiliaiev-TurnipImprovingPerformanceWithoutCompromisingCorrectness.pdf (dated 2025-10-01 on the title slide).
- Local file: `2025_Piliaiev_TurnipImprovingPerformance.pdf`. Reading depth: **S** (slides 1-7). Slides 8 onward were not read.
- Key content: "Adreno 750 is the main optimization target"; Turnip is "on par with the prop driver on many d3d11 titles" and "correctness is better than prop driver" (slide 2, the author's claims). Hardware has three modes: direct (sysmem), tiled (gmem), and direct/tiled with concurrent binning (slide 3). "A fair number of issues are seen only in one mode" and "CTS conformance submission doesn't care about that, so you can have entirely broken rendering in one mode and be 'conformant'" (slide 3). "Not much testing of the driver in the wild" and "CTS doesn't test big FBs which is important for Tiled rendering" (slide 4). Single-frame traces are "much faster to replay" but "less likely to repro multi-frame issues" (slides 5-6).
- Relevance: the closest thing in this slice to a real driver's direct-vs-tiled decision. The slides confirm that the choice is a correctness and performance issue, but do not describe the cost model. See the Mesa autotune point below.

### 16. Wen, Shen, Wuensche, 2024, "Keep Me Updated: An Empirical Study of Proprietary Vendor Blobs in Android Firmware"
- URL: https://arxiv.org/abs/2410.11075 (PDF: https://arxiv.org/pdf/2410.11075). arXiv, 14 Oct 2024.
- Local file: `2024_Keep_VendorBlobsAndroid.pdf`. Reading depth: **P** (pp. 1-3 of the PDF; the fuzzing results and the Vulkan coverage statement were not read in the body).
- Problem: GPU vendor blobs (Qualcomm Adreno, ARM Mali) run in every process that draws UI and are rarely updated. Method: "GPUBlob-Inspector" crawls 13,901 Android firmware images from 74 vendors (Jan 2018 to Apr 2024), identifies blob versions, and runs a metamorphic shader fuzzer offline on CPU.
- Headline (abstract): "About 82% of firmware releases contain outdated GPU blobs (up to 1,281 days)"; "289 security and behavioral bugs" in the most recent Qualcomm blobs; a WebGL case study. Intro (p. 2): "approximately 82% of firmware images in our dataset contain outdated GPU blobs"; the average GPU blob remains outdated for 273 days. Most blobs are built on "LLVM 2.8", which is more than 15 years old.
- Limitations and scope (quotes, p. 2): the fuzzer targets OpenGL ES. The SNIPPET source says Vulkan is "only partly covered". I did not verify that statement in the body.
- Relevance: quantifies the driver-update problem behind the "mobile driver quality" bottleneck. It is a security study, not a performance study, so it does not answer whether driver bugs cost frame time.

---

## B. Sources found but not downloaded

- **Mesa Turnip autotune (tu_autotune) and related MRs**: https://gitlab.freedesktop.org/mesa/mesa/-/merge_requests/16733 and https://docs.mesa3d.org/drivers/freedreno.html. SNIPPET only. The search snippet says the autotune decision was rewritten to use "the costs of sysmem rendering and gmem rendering" and says the old "magical 500 and 6000.0" constants were removed. It also says a C++ rewrite was reverted in at least one distribution. I did not open the source. The current upstream cost model is not verified.
- **Vulkan Tile-Based Rendering Best Practices**: https://docs.vulkan.org/guide/latest/tile_based_rendering_best_practices.html. SNIPPET only, not fetched. It recommends clear and don't-care load/store ops. Unread.
- **Arm "Deferred shading on mobile" blog**: https://developer.arm.com/community/arm-community-blogs/b/mobile-graphics-and-gaming-blog/posts/deferred-shading-on-mobile. SNIPPET only, not fetched. Quoted in snippet as a G-buffer and lighting bandwidth comparison ("10 BU"). Unverified.
- **gfx-rs "Dota 2 on macOS" analysis (2018)**: https://gfx-rs.github.io/2018/08/10/dota2-macos-performance.html. SNIPPET only. Estimates Vulkan-on-Metal overhead at "roughly 40% as an upper bound" with the caveat that it also includes OS and Metal runtime costs. This is a blog, not a paper; unread.
- **kvark, "gfx overhead" (2017)**: https://kvark.github.io/api/3d/vulkan/2017/08/10/gfx-overhead.html. SNIPPET only. Blog.
- **Spire (repository)**: https://github.com/spire-lang/Spire. Not read.
- **Mirage, multi-level superoptimizer for tensor programs (arXiv 2405.05751)**: https://arxiv.org/abs/2405.05751. Tensor/GPU-kernel superoptimizer; not about shaders. Not downloaded.
- **Prism, symbolic superoptimization of tensor programs (arXiv 2604.15272)**: https://arxiv.org/pdf/2604.15272. Not downloaded, not about shaders.
- **GEVO (arXiv 2004.08140)**: https://ar5iv.labs.arxiv.org/html/2004.08140. Evolutionary GPU code optimisation at LLVM-IR level. Not downloaded.
- **Rendering pipeline KHEPRI-adjacent (arXiv 2512.11200)**: not relevant to shaders; not downloaded.
- **NeuSight (arXiv 2407.13853, ASPLOS 2025)**: https://arxiv.org/abs/2407.13853. ML latency predictor for DL kernels, not shaders. Not downloaded.
- **Basis / ASTC / BCn transcoding papers**: not searched in depth in this pass.
- **Ray tracing on mobile**: SGRT (HPG 2013, Samsung), and a 2019 SciTePress study of BVH on Android (https://www.scitepress.org/Papers/2019/75754/75754.pdf). SNIPPET only, not downloaded.
- **Turnip/Freedreno Igalia slide deck, later pages (slides 8+)** and **Mesa Turnip docs**: not read.

---

## C. Three closing lists

### (a) Open problems that multiple sources name and none solves
1. **Per-operation semantic fidelity under translation.** CrossTL shows that carrying source-language rules through a hub fixes 32 of 37 divergences but leaves "the five that remain" driver-dependent. Piliaiev says conformance "doesn't care" whether one mode renders correctly. Hollings says "Functional limits of the underlying Metal API". Nobody has shown a translator that keeps both fidelity and performance across vendors.
2. **Direct vs tiled render mode selection.** Piliaiev (slides 3-4) says the driver's choice of direct, tiled, or concurrent-binning mode has bugs that appear in one mode only and that CTS does not test large framebuffers, which matter for tiling. The Mesa autotune (SNIPPET) is a heuristic that has been rewritten and reverted. No source I read proposes a learned or measured model for the choice.
3. **Shader transpilation inefficiency.** Hollings (slide 6) says SPIR-V-to-MSL "can sometimes introduce shader inefficiencies (vs hand-tuned shader code)". CrossTL is about correctness, not speed. Spire explicitly excludes intra-kernel optimisation (p. 2). Nobody in this set measures how much a transpiled shader loses on a tiled GPU.
4. **Texture memory on mobile.** Arnau (2013) and Joseph (2023) show texture traffic dominates mobile bandwidth. Vaidyanathan (2023) and Fujieda (2024) reduce texture storage, but both decode on the GPU and both assume a single discrete or desktop GPU. Whether neural decode fits a phone's ALU and bandwidth budget is not measured in any source here.
5. **Reuse and scheduling as the source of savings.** Ceballos (2018) gives an upper bound of 43% from reuse. Arnau (2013) and Joseph (2023) propose specific mechanisms. KHEPRI (2026) proposes a third, with simulated gains of about 9% in performance. None of them is implemented in a driver, and none evaluates against a real game.

### (b) Things that, from what I read, nobody has measured or built
1. **A measured per-stage frame-time breakdown of a D3D11/12 game running through a translation layer on a tile-based mobile GPU.** Ma et al. (2013) do a per-stage breakdown of OpenGL ES games on 2010 phones. Ortiz (2022) gives simulator-based workload characterisation. Nothing I read combines D3D input, a translation layer (DXVK-style, MoltenVK, or Turnip-based Winlator/GameHub), and a current Adreno or Mali measurement.
2. **Automated render-pass restructuring for tilers.** Spire gives shader-level variant generation for a desktop engine, not render-pass restructuring. Rendering Elimination and PFR change the tile pipeline in hardware. I found no paper that rewrites a desktop command stream into a tile-friendly one with a cost model.
3. **Learning applied to driver heuristics such as tile-vs-direct rendering.** KHEPRI uses frame-to-frame prediction for core assignment, which is close, but it is hardware and simulated. The Mesa autotune is a hand-written cost model (SNIPPET). I found no published learned model of the choice in a shipping driver.
4. **Pipeline-state cache behaviour during D3D-to-Vulkan or D3D-to-Metal translation.** Shader stutter is described only in developer articles (SNIPPET from search). I found no academic paper measuring compile latency, cache hit rates, or stutter for a translation layer.
5. **Neural texture decode cost on a mobile ALU budget.** Vaidyanathan and Fujieda measure decode on RTX 4090 and RX 7900 XT. Weinreich measures training time but not mobile decode. No source gives a mobile timing for neural texture decode.
6. **Ray tracing on a phone running converted desktop RT code.** CrossRT measures a C++ implementation translated to GPU shaders on Adreno 730 for BVH build, with mixed results (Table 2), and the table labels are inconsistent. Nobody has measured a converted DXR or Vulkan RT game on a phone.
7. **Mobile driver quality as a performance bottleneck, measured.** Keep et al. (2024) measures outdated vendor blobs (82% of firmware releases contain outdated GPU blobs) and fuzzing bugs, but not frame-time impact. Piliaiev says "Performance is on par with the prop driver on many d3d11 titles", which is the author's own claim without numbers.

### (c) Assumptions that look questionable for large PC/console games on phones
1. **Frame-to-frame coherence will hold.** Arnau (2013), Joseph (2023), Rendering Elimination (2018) and KHEPRI (2026) all rely on it. Rendering Elimination's own Fig. 2 shows that `mst` has almost no equal tiles and `ter` and `csn` about a quarter, by eye from the bar chart. Big games with camera cuts, particles, or streaming resources will break it more often.
2. **Textures are the dominant bandwidth term.** This is true for the 2013 Android games sampled by Arnau. Large PC titles also have heavy geometry, shadows, and post-processing. Ma et al. (2013) found geometry to be the main bottleneck in their games, which points the other way.
3. **Shader-core microarchitecture can be assumed.** KHEPRI states that "vendors have not disclosed detailed information on the microarchitecture of shader cores" and assumes one. Any result built on that assumption should be checked against Adreno or Mali measurements.
4. **Limit-study numbers are achievable gains.** Ceballos (2018) gives "perfect" sharing upper bounds (43%). These are not savings a driver can capture, and they assume an infinite cache for targeted data.
5. **Lossy or approximated decode is acceptable.** NTBC, NTC and neural materials all trade quality (15-20% PSNR in NTBC, layer bleeding in Weinreich). Big titles tuned for precise lighting may not accept this, and no source reports a visual-quality threshold from a game studio.
6. **Driver conformance means correctness across modes.** Piliaiev shows CTS can pass a driver that renders wrongly in one mode. Translation-layer correctness claims that rest on CTS should be checked in each mode.
7. **Simulator results transfer to hardware.** MEGsim (126x speedup, under 1% error) and KHEPRI (TEAPOT) validate against a simulator, not a phone. The Arnau and Rendering Elimination numbers depend on modelled hardware from 2013 and 2018 Mali-like designs.
8. **Single-GPU, single-game results generalise.** Spire, Fujieda, and Vaidyanathan use one desktop GPU each. Ma et al. (2013) and Arnau (2013) use only a few phones, now obsolete.

---

## D. Summary of what was obtained
- 16 PDFs downloaded and verified with `file` as PDF. All 16 were opened with the Read tool. Reading depth: 5 in substantial depth (F: Niketan, Ceballos, Fujieda, Vaidyanathan, Weinreich; Anglada is F for the mechanism and P for evaluation), 8 partial (P: Ortiz, Joseph, Arnau, Ma, He/Spire, Frolov/CrossRT, Tomás/KHEPRI, Wen/Keep), and 2 slide decks (S: Hollings, Piliaiev). Section A still counts 16 entries.
- No DXVK, vkd3d-proton, Wine, Winlator, GameHub, D3DMetal, or Fossilize paper was found as an academic PDF in this pass. Those are documentation and blogs, and the notes above mark them SNIPPET where they appear.
- Not obtained: Mesa Turnip source and cost model, the Vulkan TBR best-practices doc, Arm's deferred-shading blog. They are listed in Section B and were not fetched.
- A note on storage: the user's memory file asks that deep-research reports be saved to ~/Downloads. This task's rules restrict writes to the two named directories, so I did not copy this file there.
