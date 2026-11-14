# Making heavy rendering cheap on mobile: learned upscaling, frame generation, power and thermal

Reading notes, slice 03. Compiled 2026-11-15.
PDFs: `/Users/lagmator22/sigil/research/papers/03_mobile_rendering_power/`

## Conventions and caveats

- Page numbers are PDF page indices, not printed page numbers.
- Numbers from tables were read off rendered page images. Treat them as transcription-checked-by-eye and re-verify before citing in a paper. Numbers stated in running text or abstracts are marked as such.
- Items marked SNIPPET come from a search-result snippet or a secondary source, not from the document itself.
- Items marked FETCH come from a web page fetched through a summarizing tool. Quoted wording is as the tool returned it, not checked against the page text.
- "Demonstrates" means something the paper measured or shows in its own experiments. "Claims" means an assertion the paper makes without showing it in the material I read.

## Coverage summary

- 12 PDFs downloaded with curl, each verified with `file`, and read. Pages read are listed per entry.
- Not obtained: ExtraSS (SA 2023), ExtraNet (TOG 2021), zTT (MobiSys 2021), Co-Cap (dissertation), Xiao et al. neural supersampling (TOG 2020). Reasons are in the "Not obtained" section at the end.

---

## 1. Yang et al., Mob-FGSR (SIGGRAPH 2024)

**Citation.** Sipeng Yang, Qingchuan Zhu, Junhao Zhuge, Qiang Qiu, Chen Li, Yuzhong Yan, Huihui Xu, Ling-Qi Yan, Xiaogang Jin. "Mob-FGSR: Frame Generation and Super Resolution for Mobile Real-time Rendering." SIGGRAPH Conference Papers '24, ACM, 2024. DOI 10.1145/3641519.3657424 (PDF p.1).
URL: https://mob-fgsr.github.io (project and Android demo). PDF: https://sites.cs.ucsb.edu/~lingqi/publications/paper_sig24mobfgsr.pdf
**Local file:** `2024_Yang_MobFGSR.pdf`. Read pp.1-11 (all main text, Tables 2-4, Figures 1-9).

**Problem and key idea.** High-end frame generation and SR assume optical flow hardware or G-buffers from deferred shading, which phones lack. The method takes only colour, depth and motion vectors from two rendered frames at times 0 and 1 (PDF p.3: "Our chosen inputs consist of typical forward rendering outputs: color image I, depth map D, and MVs M"). It splats the MVs under a quadratic (uniform-acceleration) motion model to get pixel motion at an arbitrary time alpha (Fig. 3). Holes are filled with a 3x3 test inspired by FSR 2. Warped frames are blended with depth and brightness thresholds (Eq. 1). A learned lookup table (32x32x16) supplies resampling weights so the warp avoids bicubic cost (p.5). Modes: interpolation, extrapolation, and SR-combined variants. The authors say their "runtime models are devoid of neural networks" (p.2).

**Evaluation setup.**
- Frame generation: four Unity scenes (Street View, Meadows, Hilly Area, Dragon Park) (p.7). Reference: 9x SSAA ground truth (p.5).
- Comparison scenes: two UE5 deferred-shading scenes, Bunker and Western Town, with ExtraNet, TSR, FSR 2 and DLSS 2 as baselines (p.7, Table 3).
- Runtime: Snapdragon 8 Gen 3 (abstract, p.1; Table 4, p.8).
- Baselines in Table 2: 3DWarp, BSR, AFME (Qualcomm Adreno Frame Motion Engine, footnote p.7), NSR, MNSS, FSR 1 (SR).

**Headline numbers.**
- Abstract (p.1): FG at 720p in 2.2 ms, FG and SR at 1080p in 2.3 ms on Snapdragon 8 Gen 3.
- Table 4 (p.8): FG 720p total Ours-I 2.21 ms, Ours-E 1.92 ms. 3DWarp 24.16 ms, BSR 3.11 ms, AFME under 1 ms, MNSS 12.84 ms (SR at 1080p). Table header says FG and SR "1080P"; the running text (p.8) says "from 540P to 1080P". The two disagree and need checking.
- Table 2 (Unity, PSNR, table image): Ours-I 27.57 / 31.78 / 32.47 / 32.77 across the four scenes, against 3DWarp 22.70 / 26.62 / 29.21 / 29.19 and BSR 21.91 / 26.07 / 27.14 / 27.90. The text (p.7) reports a minimum gain of 0.049 in mean SSIM and 4.22 dB in mean PSNR over the lightweight baselines.
- Versus ExtraNet on UE (Table 3, p.7): the text says Ours-I and Ours-E "lag behind ExtraNet", which it attributes to the motion vectors not matching ExtraNet's exact MVs and base colour. The paper says ExtraNet takes the generated frame's MVs and base colour directly from the engine, which is why it has an advantage here.

**What it demonstrates vs claims.**
- Demonstrates: runtime of its kernels on one phone SoC; offline quality versus reference renders on its own scenes.
- Claims (not shown in material I read): suitability for real mobile games; no end-to-end game integration was shown. I did not find on-device energy, thermal or sustained-frame-time measurements.

**Limitations and open problems (authors' words).**
- p.8, Conclusion: "We ignore shading changes during frame generation due to computational constraints, resulting in low frame rate effects on shadows, reflections, and transparent objects (see Fig. 9)."
- p.8: "Our MVs reconstruction method supports extrapolation to reduce frame generation latency but may introduce ghosting artifacts in disoccluded areas."
- p.8: "We recommend an effective two-frame generation strategy: the first frame utilizes extrapolation for low latency, while the second frame uses interpolation to reduce artifacts."
- p.11, Fig. 9 caption: "We recommend an input frame rate greater than 30 fps."
- p.5-6: the authors describe their disocclusion filling as "a simplified disocclusion filling approach" that "strikes an effective balance between runtime efficiency and image quality."

---

## 2. Wu et al., G-buffer Free Frame Extrapolation, GFFE (arXiv 2024)

**Citation.** Songyin Wu, Deepak Vembar, Anton Sochenov, Selvakumar Panneer, Sungye Kim, Anton Kaplanyan, Ling-Qi Yan. "GFFE: G-buffer Free Frame Extrapolation for Low-latency Real-time Rendering." arXiv:2406.18551 (v1, 23 May 2024), cs.CV. URL: https://arxiv.org/abs/2406.18551 . PDF: https://arxiv.org/pdf/2406.18551 (the PDF's own date line reads "June 2024", Vol 1 No 1).
**Local file:** `2024_Wu_GFFEGBufferFreeExtrapolation.pdf`. Read pp.1-3, 7-12.

**Problem and key idea.** Extrapolation (predicting future frames from past ones) avoids the latency of interpolation, but prior extrapolation methods (ExtraNet, ExtraSS, LMV) need G-buffers of the extrapolated frame, which "are not always available in real-time rendering" (p.3). GFFE uses only the depth and motion vectors of rendered frames (p.3). It estimates motion for dynamic fragments with a heuristic approximation (not a network), collects background in hierarchical layers to fill disocclusions, adapts the rendering window to camera motion, and corrects shading with a small network (SCN) using a focus mask (Sec 4-6). The paper says the frame extrapolation "should be done in the client side, where scene information is not available" (p.3), which is the motivation for going G-buffer free.

**Evaluation setup.**
- Eight Unreal Engine scenes at 1080p/30 fps in, 60 fps out (Table 2, p.7). Four are used for training (Bunker, Park, Future, City) and four are unseen test scenes (Town, Forest, Factory, Infiltrator) (p.7).
- Baselines: UPR-Net and IFR-Net (flow-based interpolation), DMVFN (video prediction), ExtraSS-E (G-buffer-based extrapolation) (p.7).
- Runtime: NVIDIA RTX 4070 Ti Super with Ryzen 9 5900X (p.10). Not a mobile device.
- Metrics: PSNR, SSIM, LPIPS, FovVideoVDP (p.7). The authors argue PSNR and SSIM "are less sensitive" to flicker and temporal distortion (p.7).

**Headline numbers.**
- Table 4 (p.10), 1080p runtime: UPR-Net 43.04 ms, IFR-Net 19.50 ms, DMVFN 20.57 ms, ExtraSS-E 4.18 ms (excludes G-buffer generation), GFFE full 6.62 ms.
- Table 5 (p.10): GFFE breakdown 2.34 ms at 540p, 3.66 ms at 720p, 6.62 ms at 1080p.
- Table 3 (p.10): GFFE average LPIPS 9.67 (lower is better), against ExtraSS-E 15.56 and the interpolation methods 17.2 to 18.0. Average FovVDP 7.65 for GFFE, against 7.55 (UPR) and 7.19 (ExtraSS-E). Average PSNR is comparable to the interpolation methods. These are table-image values and should be re-checked before use.
- The text (p.10) says DMVFN "shows significant lower PSNR and SSIM metrics than other methods." For GFFE, the text claims better perceptual results (LPIPS, FovVDP), not PSNR or SSIM.

**What it demonstrates vs claims.**
- Demonstrates: desktop-GPU runtime and offline quality on its own UE scenes.
- Claims: suitability for client-side use and mobile or cloud gaming (Sec 3.1, p.3). Not measured on any mobile device.

**Limitations and open problems (authors' words, Sec 7.3, p.12).**
- "Uncollected disocclusions. Our background collection module tries to find information from previous frames to fill in the disocclusions. However, it fails when the disocclusion areas have never been shown before and are not the out-of-screen areas."
- "Effects without depth. Our framework relies on depth to calculate correct motions and projection. Some effects, including UI and particles, do not have such information, so our framework does not handle them."
- Sec 7.2 (p.12) notes that the shading correction network "could be removed" for low-end devices. The authors say its integration "is easier and performance is better with some degradation in quality", which implies an unresolved quality-versus-cost trade-off.
- Sec 3.2 (p.3): G-buffers of extrapolated frames are unavailable "even in forward ... and in some cases deferred renderers".

---

## 3. Huang et al., FYE-SR (MobiCom 2024)

**Citation.** Kai Huang, Xiangyu Yin, Tao Gu, Wei Gao. "Perceptual-Centric Image Super-Resolution using Heterogeneous Processors on Mobile Devices." ACM MobiCom '24, Washington DC, Nov 18-22, 2024, DOI 10.1145/3636534.3690698 (PDF p.1).
URL: https://doi.org/10.1145/3636534.3690698 . PDF copy: https://sites.pitt.edu/~weigao/publications/mobicom2024.pdf
**Local file:** `2024_Huang_FYESR.pdf`. Read pp.1-4 and 9-13. Pages 5-8 (system details of the profiler and split-learner implementation) were not read in full.

**Problem and key idea.** NPUs run SR fast but use fixed-point arithmetic, which hurts perceptual quality (Fig. 1, p.2). Existing schemes split the image into patches across processors and cause visible seams (Fig. 1b). FYE-SR splits the network instead. A learned "Model Split Learner" chooses which layers run on the GPU (FP32) and which on the Tensor NPU (INT8), trained end to end on a perceptual-quality loss plus profiled switching costs (Sec 1 and 6).

**Evaluation setup.**
- Devices: Google Pixel 6, 7 and 8 (Sec 8.4, Table 7). Mobile GPU and Tensor NPU.
- Models: EDSR, ESRGAN, ENet-PAT. Datasets: DIV2K, OST300, Flickr2K (Sec 8).
- Task: 4x SR to 720x480 output (Fig. 15). Latency constraint Tobj from 66.6 ms (15 FPS) to 250 ms (4 FPS) (Sec 8.1).
- Baselines: GPU-only, NPU-only, MobiSR, uLayer, CoDL (Sec 8).

**Headline numbers.**
- Abstract (p.1): "improves perceptual image quality by up to 2x, or reducing SR computing latency by up to 5.6x with on-par image quality."
- Sec 8.1 (text): FYE-SR "can always meet the given time constraint and reduce the SR computing latency by 1.8x-5.6x" against the baselines.
- Power (Sec 8.7, Fig. 24): battery drain under 20 percent after one hour of continuous SR in the foreground, screen at 50 percent. Per-frame energy (Table 8) lists FYE-SR at 0.216 J on Pixel 6 against MobiSR at 0.910 J (SDM888), 0.386 J (SDM865), 0.292 J (SDM888), and NAWQ-SR at 0.114 J and 0.073 J. The SoCs differ, so these are not a like-for-like comparison.
- Table 2 (p.4): the Hexagon NPU's FP16 path on Galaxy S24 Ultra is slow: 0.043 s FP16 against 0.005 s INT8.

**What it demonstrates vs claims.**
- Demonstrates: per-model latency and perceptual quality on still-image SR benchmarks, on Pixel phones, with a battery run for a single SR loop.
- Does not demonstrate: any game content, temporal input, frame-rate targets above 15 FPS for real game rendering, or thermal sustained behaviour.

**Limitations and open problems (authors' words).**
- Sec 10 (p.13): "Online adaptation of SR model split. In our current design of FYE-SR, we train the Model Split Learner offline ... it may be necessary to adjust the model split if the SR timing constraint changes online."
- Sec 10 (p.13): "Our evaluations in this paper mainly involve CNN-based SR models, but our design of FYE-SR can be generally applied to other NN model structures."
- Sec 10 (p.13): "Extending to video SR. ... by focusing on temporal fluency across consecutive frames and incorporating video quality metrics ... We will further study such modeling in our future work."
- p.1: "upscale a 240p image to 480p" takes over 180 ms on a Pixel 6 GPU, which the authors use to argue that interactive SR such as gaming is hard.

---

## 4. Berger et al., QuickSRNet (arXiv 2023)

**Citation.** Guillaume Berger, Manik Dhingra, Antoine Mercier, Yashesh Savani, Sunny Panchal, Fatih Porikli. "QuickSRNet: Plain Single-Image Super-Resolution Architecture for Faster Inference on Mobile Platforms." Qualcomm AI Research. arXiv:2303.04336 (v2, 14 May 2023). URL: https://arxiv.org/abs/2303.04336 . PDF: https://arxiv.org/pdf/2303.04336 . The venue is not stated in the pages I read, so I have not named one.
**Local file:** `2023_Berger_QuickSRNet.pdf`. Read pp.1-3 and 5-8. Pages 4 (partly) and the appendix were not read.

**Problem and key idea.** Single-image SR (SISR) networks are too slow for real-time gaming on phones. The authors remove the input-to-output residual connection, which they say costs 35 percent latency with little accuracy loss (Table 1, p.3). They add identity initialization and clipped ReLU (ReLU1) to keep the network robust to 8-bit quantization (Fig. 7). The resulting QuickSRNet family is run at W8A8 on the mobile NPU/Hexagon path.

**Evaluation setup.**
- Accuracy: BSD100, Set5, Set14, Urban100 (Tables 2-3). Single image, no temporal input.
- Latency: average over 100 inputs at 512x512 on a Snapdragon 8 Gen 1 device, Hexagon processor (p.5, Table 3 caption).
- Gaming: a single gaming image set, with bicubic, FSR 1.0 and QuickSRNet-Small (Table 5, p.8). The gaming test set is not described in the pages I read.

**Headline numbers.**
- Abstract (p.1): 1080p output via 2x upscaling in 2.2 ms "on a modern smartphone".
- Table 6 (p.8): QuickSRNet-Small on Snapdragon 8 Gen 1: 0.69 ms (540p), 0.95 ms (720p), 2.24 ms (1080p), 4.25 ms (1440p), 8.15 ms (2160p).
- Table 5 (p.8): 2x PSNR/SSIM on the gaming set: bicubic 28.88 / 0.8683, FSR 1.0 29.01 / 0.8707, QuickSRNet-Small 29.71 / 0.8806.
- Quantization (Table 4): QuickSRNet-Small INT8 loses 0.8 dB without optimizations and 0.27 dB with QAT (values from table image).

**What it demonstrates vs claims.**
- Demonstrates: on-device latency for one Snapdragon device and PSNR on standard SR sets. One gaming image set.
- Claims: suitability for real-time gaming (Sec 5, p.8). It is not tested with temporal inputs, motion vectors, or sustained play.

**Limitations and open problems (authors' words).**
- p.7: "While DL-based super-resolution has already been commercialized on high-end gaming desktops ... these solutions are not supported on mobile platforms yet."
- p.7: "One specificity of gaming content is that synthetically rendered images are significantly more aliased than natural images."
- Sec 5.1 (p.8): "we would like to extend our architecture to the multi-frame case which has become the de facto standard for video gaming (e.g. FSR 2.0, DLSS 2.0, XeSS)." This is listed as future work, so the single-image network has not been evaluated in the multi-frame setting.

---

## 5. Ignatov et al., Real-Time Video Super-Resolution on Smartphones, Mobile AI 2021 challenge report (arXiv 2021)

**Citation.** Andrey Ignatov, Andres Romero, Heewon Kim, Radu Timofte, et al. "Real-Time Video Super-Resolution on Smartphones with Deep Learning, Mobile AI 2021 Challenge: Report." arXiv:2105.08826 (17 May 2021), cs.CV. URL: https://arxiv.org/abs/2105.08826 .
**Local file:** `2021_Ignatov_MobileAIVideoSR.pdf`. Read pp.1-2 and 4-6. Team-by-team details were read only where they bear on runtime and op compatibility.

**Problem and key idea.** A challenge to produce 4x video SR that runs in real time on a phone's GPU. Input is 10 consecutive frames at 180x320 and output is 720p, on the OPPO Find X2 (Snapdragon 865, Adreno 650), with TensorFlow Lite GPU delegate (Sec 2.4, p.4).

**Evaluation setup.** REDS dataset, final test set evaluated by organizers on the same device. Score combines PSNR, SSIM and runtime per 10 frames (p.4). Four teams entered the final phase.

**Headline numbers (Table 1, p.4).**
- Diggers: PSNR 28.33, SSIM 0.8112, GPU 199 ms per 10 frames (CPU 916 ms), model 230 KB, score 8.13.
- ZTE VIP: PSNR 27.85, SSIM 0.7983, GPU 113 ms per 10 frames (CPU 163 ms).
- Rainbow: PSNR 27.99, SSIM 0.8021, GPU 180 ms per 10 frames (CPU 429 ms).
- Noah TerminalVision: PSNR 27.97, SSIM 0.8017; GPU delegate failed to parse the model (CPU 448 ms).
- Bicubic baseline: PSNR 26.50, SSIM 0.7508.
- The abstract says "up to 80 FPS". ZTE VIP's 113 ms per 10 frames works out to roughly 88 FPS. The discrepancy is small, and it is my own arithmetic.

**What it demonstrates vs claims.**
- Demonstrates: GPU-delegate runtimes of four small CNN and RNN models on one phone.
- Important detail: the winning model (Diggers) is a bidirectional recurrent network that uses "previous and future video frames" (p.5). It is non-causal, so it needs future frames and cannot run as a live causal upscaler without added latency.

**Limitations (authors' words, p.5).**
- "the first model might not be compatible with some mobile NPUs [26]" and "the final choice will depend on the set of supported ops ... and the target FPS and runtime values."
- The Noah TerminalVision model "was not compatible with the TFLite GPU delegate due to split operations" and was run on the CPU only (p.4).

**Relevance to games.** Not game content. It is an early phone-side benchmark for real-time SR on GPU delegates, and it shows op-compatibility failures across mobile runtimes.

---

## 6. Dong et al., RenderSR (CVPRW 2022)

**Citation.** Tingxing (Tim) Dong, Hao Yan, Mayank Parasar, Raun Krisch. "RenderSR: A Lightweight Super-Resolution Model for Mobile Gaming Upscaling." CVPRW 2022 (Mobile AI workshop), Samsung Austin Research Center. Open-access PDF: https://openaccess.thecvf.com/content/CVPR2022W/MobileAI/papers/Dong_RenderSR_A_Lightweight_Super-Resolution_Model_for_Mobile_Gaming_Upscaling_CVPRW_2022_paper.pdf
**Local file:** `2022_Dong_RenderSR.pdf`. Read pp.1-9 (full paper; 9 pages).

**Problem and key idea.** A 40k-parameter RGB network for 2x game upscaling, trained on LR/HR pairs captured from real game engines rather than bicubic down-scaling of photos (p.1-2). Optional depth channel (+0.19 dB on Zen Garden, p.4) and a CAS sharpening stage (AMD). The authors say game frames must come from the rendering pipeline because bicubic down-scaling does not match how games render (p.2).

**Evaluation setup.**
- Datasets: Aztec Ruins (Gfxbench) and Zen Garden (UE4 "game-ready" build with anomalies disabled), 800 images for ZG (p.2-3). Each game gets its own trained weights (p.3).
- Desktop: AMD Navi 5500XT, OpenCL, FP32 (Table 5, p.8).
- Mobile: Snapdragon 865 via AI Benchmark, TFLite GPU delegate, NNAPI and CPU, at FP16 and FP32 (Table 3, p.8).

**Headline numbers.**
- Table 1 (p.3): average PSNR on Zen Garden, RSR without sharpen 28.11 dB, bicubic 23.45 dB. Larger models reach 28.3-28.7 dB with 262k to 1369k parameters.
- Table 5 (p.8): 540p to 1080p on Navi 5500XT, 13.88 ms total (layers 3.32, 4.30, 6.20 ms; sharpen 0.05 ms).
- Table 3 (p.8): 2x upscale of 128x128 to 256x256 on Snapdragon 865: TFLite GPU fp16 6.33 ms, NNAPI fp16 10 ms, CPU fp16 22.9 ms.
- The authors extrapolate linearly to "200ms to upscale 540p to 1080p" on mobile GPU (p.8). They call linear scaling "conservative". This is an estimate, not a measurement.
- The performance target (p.8): a native game at 20 FPS with SR headroom of 12.5 ms to reach 40 FPS.

**What it demonstrates vs claims.**
- Demonstrates: image quality on one UE4 scene and one benchmark, and desktop and mobile-GPU micro-timings.
- Claims: that RenderSR "upscales the GPU rendered image on NPU or DSP on the mobile SoC" (abstract). This is not implemented; see the limitations below.

**Limitations (authors' words).**
- p.8: "Developing such an inference engine on NPU or DSP is beyond this paper's scope currently and need specific implementation for each vendor."
- p.8: "due to the time limit, we have not get a chance to successfully quantize our model."
- p.3: "Each game has separate trained weights."
- p.1: "Obtaining LR and HR frame-to-frame mapping from GPU rendering is not easy but subject to various factors like FPS, physical animation, etc."

---

## 7. Pochinda et al., LCS: AI-based Low-Complexity Scaler (arXiv 2025, AMD)

**Citation.** Simon Pochinda, Momen K. Tageldeen, Mark Thompson, Tony Rinaldi, Troy Giorshev, Keith Lee, Jie Zhou, Frederick Walls. "LCS: An AI-based Low-Complexity Scaler for Power-Efficient Super-Resolution of Game Content." arXiv:2507.22873 (30 Jul 2025), cs.CV. AMD. URL: https://arxiv.org/abs/2507.22873 .
**Local file:** `2025_Pochinda_LCSLowComplexityScaler.pdf`. Read all 8 pages (pp.1-4 contain the full body and conclusion).

**Problem and key idea.** Game rendering load grows, and the authors want to offload ML upscaling to a low-power NPU (Introduction, p.1). LCS is a DIPNet-style generator with reparameterized residual blocks (0.74M to 0.21M parameters), trained adversarially, then quantized to INT8 with quantization-aware training (Sec II, p.2).

**Evaluation setup.**
- Training data: GameIR, which is rendered from the CARLA driving simulator in Unreal Engine 4 with native LR and HR pairs at 720p and 1440p (p.2). This is not a commercial game.
- Comparison: AMD FSR 1 and AMD's hardware-based EASF (Edge Adaptive Scaling Function) on five metrics (PSNR, SSIM, NIQE, JOD, LPIPS) (Sec III).
- Runtime: AMD Instinct MI210 GPU, PyTorch, with a 960x720 LR input (Table I caption, p.3). No mobile or NPU timing.

**Headline numbers (Table I, p.3).**
- PSNR: LCS 31.78 dB, LCS quantized 32.03 dB, FSR 1 32.67 dB, EASF 32.38 dB.
- LPIPS (lower is better): LCS 0.152, LCS quantized 0.150, FSR 1 0.199, EASF 0.210.
- NIQE (lower is better): LCS 3.43, FSR 1 5.55, EASF 5.20.
- Runtime: LCS 89.5 ms, reparameterized LCS 30.9 ms on MI210. The quantized model has no runtime entry in the table.

**What it demonstrates vs claims.**
- Demonstrates: offline quality and parameter count on driving-sim frames, and GPU runtime on a datacentre GPU.
- Does not demonstrate: any NPU or mobile runtime, despite the framing. The paper states that the NPU path is future work.

**Limitations and open problems (authors' words).**
- p.4: "The EASF and FSR1 upscalers achieve the highest average scores on common metrics like the PSNR and SSIM."
- p.4: "maximizing the PNSR and SSIM metrics does not necessarily lead to perceptually satisfying images."
- p.4: "a real-time content upscaler like the LCS should eventually be evaluated on the perceptual quality and temporal stability of reconstructed moving images (i.e., video), as this would ultimately be the target use case for such a model."
- p.4: "The efficiency and inference speed of the LCS could be accelerated on an NPU or another low-power device. Such an implementation could help free up GPU and system resources, thus improving game performance."

---

## 8. Yan et al., Optimizing Power Consumption of Mobile Games (HotPower 2015)

**Citation.** Yu Yan, Songtao He, Yunxin Liu, Longbo Huang. "Optimizing Power Consumption of Mobile Games." HotPower '15 (Monterey, CA, Oct 2015). DOI 10.1145/2818613.2818746 (PDF p.1).
URL: https://engineering.purdue.edu/~hotpower/HotPower_2015_paper_6.pdf
**Local file:** `2015_Yan_OptimizingPowerMobileGames.pdf`. Read pp.1-4 (full paper, 4 pages).

**Problem and key idea.** Two power problems in 40 Android games on a Nexus 5. (1) Most games render at a fixed 60 FPS even when the screen is nearly static. (2) Overdraw is high (mean 15.5x, maximum 157.9x, Table 2) because 97.5 percent of games draw back to front. The prototype Dynamic Frame Rate Scaling (DFRS) is an Android system service that intercepts OpenGL ES calls by binary rewriting and skips draw calls to cut frame rate when the game has been idle (no touch input) for about 3 seconds (Sec 3, Fig. 3).

**Evaluation setup.**
- Device: Nexus 5. Power measured with a Monsoon power monitor (Sec 3.2).
- Power: 10 games at 60 FPS versus 30 FPS (Table 3, p.4).
- User study: 20 experienced players, "90% of the subjects could not tell" the difference (p.4).

**Headline numbers.**
- Table 3 (p.4): 60 to 30 FPS saves 16.0 to 55.7 percent, mean 33.3 percent. 3D Chess 3066.3 to 1357.3 mW (55.7 percent).
- Table 1 (p.2): overdraw across example games ranges from 1.25x (Temple Run 2) to 74.55x (Angry Birds Go!).

**What it demonstrates vs claims.**
- Demonstrates: power savings from frame-rate reduction on idle screens for ten games on one 2015 phone.
- Claims: overdraw can be reduced "without requiring any modifications from game apps", but overdraw reduction is only proposed (Sec 3.2, p.4). It is not implemented.

**Why this is relevant.** It is the closest precedent in the set to transparent frame-rate control under an unmodified app. It works at the API level on Android. The authors state: "Our implementation works as a system-level service and is transparent from individual game apps. Thus, it does not require any changes from games" (p.3).

**Limitations (authors' words).**
- p.3: "Despite that we only focus on the game-idle case in this paper ..."
- p.3: approaches based on VSYNC "it is hard to be extended to support flexible control of frame rendering." Their interception approach is intended to allow more flexibility.
- p.5: "making the frame rate adaptive to the content-changing speed of games and conducting more comprehensive evaluations."
- p.4-5: "it is very challenging to do so without knowing the internal logics of games", referring to automatically changing overdraw behaviour.

---

## 9. Bhat, Gumussoy and Ogras, power and thermal analysis of commercial mobile platforms (arXiv 2019)

**Citation.** Ganapati Bhat, Suat Gumussoy, Umit Y. Ogras. "Power and Thermal Analysis of Commercial Mobile Platforms: Experiments and Case Studies." arXiv:1904.09814 (19 Mar 2019), cs.OH. Part of the DATE 2019 special session (p.1-2). URL: https://arxiv.org/abs/1904.09814 . PDF: https://arxiv.org/pdf/1904.09814
**Local file:** `2019_Bhat_ThermalCommercialMobile.pdf`. Read pp.1-6 (full paper).

**Problem and key idea.** Default thermal governors throttle the whole system, not the app that causes the heat. The paper (1) measures this on a commercial phone running popular apps and (2) proposes an application-aware controller that throttles background apps, using a power-temperature stability analysis to predict violations (Sec IV). The controller is evaluated on an Odroid-XU3 board.

**Evaluation setup.**
- Phone: Nexus 6P (Snapdragon 810, Android 7). Power sampled at 1 kHz with a National Instruments DAQ (Sec III-A, p.2).
- Apps: Paper.io, Stickman Hook, Amazon, Google Hangouts, Facebook (Table I).
- Controller: Odroid-XU3 (Exynos 5422), with 3DMark and Nenamark3, and the fan disabled ("we disable the fan on the board since it is not feasible for mobile platforms", p.5).

**Headline numbers.**
- Table I (median FPS, without vs with throttling): Paper.io 35 to 23 (34 percent), Stickman Hook 59 to 40 (32 percent), Amazon 35 to 28 (20 percent), Google Hangouts 42 to 38 (10 percent), Facebook 35 to 24 (31 percent).
- Table II (p.5): 3DMark GT1 97 FPS alone, 86 with a background app under default governor, 93 with the controller. GT2 51, 49 and 51 FPS. Nenamark3 3.5, 3.4 and 3.5 levels.

**What it demonstrates vs claims.**
- Demonstrates: default-governor FPS losses of 10 to 34 percent on one phone for five apps, measured on the actual device. Measured controller results on one board.
- Claims: the controller "is able to effectively migrate the power-hungry app" on a phone-like system. Demonstrated on a dev board with its fan disabled.

**Limitations (authors' text).**
- p.5: the fan was disabled because "it is not feasible for mobile platforms". This is a methodology caveat: it changes the thermal behaviour the study is about.
- Single phone model and a 2016-era SoC. The controller uses 100 ms windows and "a one-second window" to filter peaks (Sec IV-B).

---

## 10. Lin et al., GearDVFS (MobiCom 2023)

**Citation.** Chengdong Lin, Kun Wang, Zhenjiang Li, Yu Pu. "A Workload-Aware DVFS Robust to Concurrent Tasks for Mobile Devices." ACM MobiCom 2023, Madrid, pp.19:1-19:16. DOI 10.1145/3570361.3592524 (PDF p.1).
URL: https://www.cs.cityu.edu.hk/~zhenjili/2023-MobiCom-GearDVFS.pdf . Code: https://github.com/geardvfs/GearDVFS
**Local file:** `2023_Lin_GearDVFS.pdf`. Read pp.1-4 and 9-14. Pages 5-8 (system design, RL formulation and hyperparameters) were not read, so the design section below comes from Sec 1 and Sec 3.1 only.

**Problem and key idea.** Application-specific DVFS governors like zTT are trained for one application. They lose efficiency when other tasks run concurrently (Sec 1, p.1). GearDVFS builds a "meta-state" from hardware utilization metadata and uses a model-free RL governor with a branch-structured Q-network, targeting around 80 percent utilization on CPU and GPU jointly (Sec 1 and 3.1).

**Evaluation setup.**
- Platforms: Jetson NX, Jetson Nano, Odroid-XU3, Raspberry Pi 4B, and a Redmi phone (p.1 and Sec 5).
- Workloads: DNN tasks (YOLO v3, lane detection, object detection, segmentation, depth), self-driving, robot and UAV ground-station scenarios. On the phone: TikTok, PUBG and Zoom (Sec 5.2, p.12).
- Metric: performance per watt (PPW), normalized by QoE (frame rate or latency).

**Headline numbers.**
- Abstract (p.1): "outperforms zTT ... achieving up to 23.9% and 26.9% energy efficiency improvements". This is GearDVFS's gain over zTT in its own experiments.
- Phone (Sec 5.2, p.12, Fig. 20b): GearDVFS improves PPW by 6 to 9 percent over the default governor, and zTT improves it by 4 to 7 percent, across TikTok, PUBG and Zoom.
- Adaptation (p.12, Fig. 19): the text gives two versions that do not agree. One says Gear takes about 500 s, "about 200 seconds fewer than zTT." A later sentence gives about 490 s for Gear and 500 s for zTT. Re-check Fig. 19 before quoting either.
- Overhead (Sec 5.3, p.12): 0.4 MB memory, decisions in under 200 ms, governed about every 100 ms. Training from scratch takes "around 35 minutes (i.e., 2100 seconds)" on an i7-8700K PC.

**What it demonstrates vs claims.**
- Demonstrates: energy-efficiency gains on several embedded and phone workloads, with a single PUBG run as the only game workload on the phone.
- Claims: general, cross-application robustness. Games are a minority of the evaluation.

**Limitations (authors' words, p.12).**
- "Gear can be adjusted to new settings in less time than training from scratch ... but it can still cause unstable QoE performance for a few minutes, and we plan to further improve it in the future."
- p.12: "if Gear needs to be deployed to another type of device, new training will be required as their hardware may have different parameters and capabilities."
- Sec 5 gives no separate limitations section.

---

## 11. Prakash et al., cooperative CPU-GPU thermal management for mobile gaming (DAC 2016)

**Citation.** Alok Prakash, Hussam Amrouch, Muhammad Shafique, Tulika Mitra, Jörg Henkel. "Improving Mobile Gaming Performance through Cooperative CPU-GPU Thermal Management." DAC '16, Austin, June 5-9, 2016. DOI 10.1145/2897937.2898031 (PDF p.1).
URL: https://www.comp.nus.edu.sg/~tulika/DAC16-thermal.pdf
**Local file:** `2016_Prakash_CooperativeThermalGaming.pdf`. Read pp.1-6 (full paper).

**Problem and key idea.** CPU and GPU are thermally coupled on one die. Independent throttling of CPU and GPU cuts FPS and makes temperature oscillate (Fig. 2, p.3). The authors build thermal models for CPU and GPU (Eq. 1-5, p.4) and run a control-theoretic cooperative DVFS controller that keeps the chip near a threshold while allocating utilization targets between CPU and GPU (Sec 5, Fig. 5).

**Evaluation setup.**
- Platform: Arndale development board with Samsung Exynos 5250 (dual Cortex-A15, Mali-T604 GPU), Android 4.2.1, Linux 3.4.5. This is a dev board, not a phone (Sec 3.1, p.2).
- Thermal measurement: infrared thermal camera, with a Peltier device to hold heat-sink temperature (p.2). The authors modify the kernel to disable CPU throttling until 100 C so the coupling can be observed (p.2-3).
- Six Android games: Epic Citadel, Dday, Anomaly, Bikerally, Robocop, Farmville (Fig. 6, Sec 6).
- Baselines: Linux governor, Naive uncoordinated PID, and Ref [15] (Singla et al., DATE 2015).

**Headline numbers.**
- Abstract (p.1): "an average 19% performance improvement and over 90% reduction in temperature variance compared to the original Linux approach."
- Sec 6 (text, p.6): average FPS improvement of 19%, 17% and 23% against Linux, Naive and Ref [15].
- Table 2 (p.6): average and maximum temperature for each game under each controller (table image).

**What it demonstrates vs claims.**
- Demonstrates: FPS and temperature-variance results on a dev board with a modified kernel, six games.
- Claims: generalization to "other applications that stress both the CPU and GPU" (Sec 6, p.6).

**Limitations.** No explicit limitations section. The results depend on the modified kernel and the Peltier-controlled heat sink (p.2-3). The thermal models are fit to one SoC and report "an average error of less than 4.47% and 3% for CPU and GPU" (Sec 4, p.4) on the training games.

---

## 12. Lee et al., MobiSR (MobiCom 2019)

**Citation.** Royson Lee, Stylianos I. Venieris, Łukasz Dudziak, Sourav Bhattacharya, Nicholas D. Lane. "MobiSR: Efficient On-Device Super-Resolution through Heterogeneous Mobile Processors." ACM MobiCom '19, Los Cabos, Mexico. DOI 10.1145/3300061.3345455 (PDF p.1). arXiv:1908.07985. URL: https://arxiv.org/abs/1908.07985
**Local file:** `2019_Lee_MobiSR.pdf`. Read pp.1-2, 8, 12-14 (intro, model-transformation and evaluation setup, Table 1, Fig. 10, conclusion). Scheduler details (pp.9-11) not read in full.

**Problem and key idea.** On-device SR across CPU, GPU and DSP on a phone, using a difficulty estimate per image patch to route each patch to a model-engine pair that meets a user-set quality bound (Sec 1 and Sec 4).

**Evaluation setup.**
- Platform: Snapdragon 845 (SDM845) with the Snapdragon Neural Processing Engine SDK, which targets CPU, GPU and DSP (Sec 4.1, p.8).
- Datasets: DIV2K for training; Set5, Set14, B100 and Urban100 for evaluation at 4x (Table 1, p.8).
- Target: 720p images (p.8).

**Headline numbers.**
- Abstract: an average speedup of 2.13x over "highly-optimized parallel difficulty-unaware mappings" and 4.79x over a single compute engine.
- Table 1 (p.8): the reference model's latency at 720p on CPU, GPU and DSP is 4570.08, 2792.43 and 1220.00 ms respectively (SDM845 with SNPE).

**What it demonstrates vs claims.**
- Demonstrates: speedups on still-image SR benchmarks on one SoC.
- Claims: a path to neural accelerators on newer SoCs (Conclusion, p.14), not measured.

**Limitations (authors' words).**
- p.2: "common realistic applications of SR on mobile, such as zoom, are image-centric, rather than video-focused."
- p.8: "All models that were run on the Hexagon DSP were first quantized offline to INT8."
- p.14: "using MobiSR to take advantage of newer emerging platforms that consist of neural accelerators can be a key enabler for efficient mobile super-resolution."

---

## Not obtained, and why

- **ExtraSS** (Wu, Kim, Zeng, Vembar, Jha, Kaplanyan, Yan; SA 2023; https://sites.cs.ucsb.edu/~lingqi/publications/paper_siga23extrass.pdf). The download did not finish in a valid state. The transfer kept growing past 100 MB with no end-of-file, an 11-page paper should not be that size, and an earlier partial copy rendered pages 2-5 blank. I deleted the file and did not read it. A retry from a valid source is needed before this entry is complete.
- **ExtraNet** (Guo et al., TOG 2021; https://sites.cs.ucsb.edu/~lingqi/publications/paper_extranet.pdf). Same host, same failure. Not downloaded.
- **zTT** (Kim, Bin, Ha, Lee, Chong; MobiSys 2021; DOI 10.1145/3458864.3468161). No open PDF was found. The Unpaywall record and the KAIST page are metadata only. My only description of zTT comes from GearDVFS (read) and from the Lotus paper (arXiv:2410.10847, SNIPPET). The "23.9% less average power" figure for zTT comes from a secondary snippet (SNIPPET). The same 23.9% appears in GearDVFS's abstract as GearDVFS's gain over zTT, so the attribution is uncertain and should be checked against the zTT paper itself.
- **Co-Cap / Park dissertation** (UC Irvine, eScholarship qt8mq1n6sd). The download returned 0 bytes and was deleted.
- **Xiao et al., Neural Supersampling for Real-time Rendering** (TOG 2020, DOI 10.1145/3386569.3392376). Not downloaded; no open-access PDF located in my searches. Its inputs (low-res colour, depth and motion vectors from several frames) are known only from a Meta blog post (SNIPPET).
- **Found but not downloaded (time budget):** LevelUp (cloud-assisted game streaming with phone-side SR, https://www.sysnet.ucsd.edu/sysnet/miscpapers/levelup-sec20.pdf); GameStreamSR (IEEE, 2024, SNIPPET: ten games at 60 FPS); NAWQ-SR (IEEE TMC 2023 preprint, SNIPPET); V-SYNC-aware GPU DVFS governor (ISQED 2025, SNIPPET); Classifier-Guided Temporal Supersampling (Pacific Graphics 2022, https://diglib.eg.org/bitstream/handle/10.1111/cgf14672/v41i7pp237-246.pdf).

## Non-PDF sources consulted

- Apple MetalFX frame interpolation descriptor doc, https://developer.apple.com/documentation/metalfx/mtlfxframeinterpolatordescriptor : fetch returned the title only. Not usable.
- Apple WWDC25 session 211, https://developer.apple.com/videos/play/wwdc2025/211/ : FETCH. Gives inputs (colour, previous colour, depth, motion, UI), "Try to have at minimum 30 frames per second before interpolation", and the caveat "The occlusion area might have artifacts, if not all the parameters are correct." No latency figures. Quotes come from the summarizer.
- Arm ASR generic library learning path, https://learn.arm.com/learning-paths/mobile-graphics-and-gaming/get-started-with-arm-asr/04-generic_library/ : FETCH. States that "Arm ASR only provides a built-in Vulkan backend", that motion vectors must come from "opaque, alpha-tested, and alpha-blended objects", and that a reactive mask is needed for effects without motion. Uses 16-bit shaders. Quotes come from the summarizer.
- Qualcomm Snapdragon GSR GitHub, https://github.com/SnapdragonStudios/snapdragon-gsr : FETCH. SGSR 1 is described as "requiring only a single input texture"; SGSR 2 as "a temporal upscaler aimed at reducing aliasing, flicker, and ghosting". Input formats were not in the fetched text.
- Qualcomm GSR 2 blog, https://www.qualcomm.com/developer/blog/2024/10/introducing-snapdragon-game-super-resolution-2 , and Adreno Neural Fusion blog, https://www.qualcomm.com/developer/blog/2026/09/introducing-adreno-neural-fusion-sdk-for-snapdragon-mobile-platforms : both returned only the title. Not usable.
- Unreal Engine Arm ASR blog: HTTP 403.
- Godot VRS docs (SNIPPET): VRS on Snapdragon 888 and newer, Dimensity 9000 and newer, Mali-G615 and newer; not on Apple or Raspberry Pi GPUs as of January 2023.

---

## 1. Open problems that several papers name and none solves

1. **Transparency, shading change and UI in generated frames.** Mob-FGSR ignores shading changes so shadows, reflections and transparent objects lag (p.8). GFFE cannot handle "UI and particles" with no depth (p.12). Apple's session says composited UI "cannot be done perfectly" when unblended (FETCH). Arm ASR needs a reactive mask for these (FETCH). No paper I read solves this on a phone.
2. **Disocclusions during extrapolation.** Mob-FGSR reports ghosting in disoccluded areas (p.8). GFFE fails on "uncollected disocclusions" (p.12). Both use heuristics and say better filling costs time.
3. **Quality at low input frame rate.** Mob-FGSR recommends an input rate above 30 fps (p.11). Apple recommends at least 30 fps before interpolation (FETCH). Bhat et al. measure FPS dropping to 23 to 28 under throttling (Table I). Nobody shows a frame generator that holds quality when the base rate falls below 30 fps because of heat.
4. **NPU precision and op support.** FYE-SR shows INT8 quality loss on NPUs and FP16 slowness on Hexagon (p.2, p.4). The Mobile AI 2021 model failed to parse on the GPU delegate (p.4). RenderSR was not quantized and its NPU path is "beyond this paper's scope" (p.8). LCS leaves the NPU as future work (p.4). No paper gives a vendor-independent, measured game-frame path.
5. **Real game content with on-device quality and power.** Mob-FGSR evaluates on Unity and UE5 scenes offline. GFFE runs on a desktop GPU. LCS trains on a driving simulator. QuickSRNet has one gaming image. FYE-SR uses no game content. Each names real-game and video evaluation as future work (LCS p.4; FYE-SR p.13; QuickSRNet p.8).
6. **Per-game training.** RenderSR needs separate weights per game (p.3). GearDVFS needs retraining for a new device (p.12). GFFE trains on four scenes (p.7). Nobody has shown a model that generalizes across a catalogue of games without retraining.
7. **Learned governors adapting slowly.** GearDVFS is unstable for "a few minutes" after a change (p.12). zTT and GearDVFS both need training per device. The adaptation cost is not reported for frame-rate or resolution changes.

## 2. Things nobody has measured or built, as far as I can tell from these papers

1. **Transparent upscaling or frame generation under an unmodified, binary-translated PC game on a phone.** This is the central gap for the project. Each upscaler and frame generator I read needs the engine to supply motion vectors, depth, jitter or G-buffers: Mob-FGSR (p.3), GFFE (p.3), Arm ASR (FETCH), Apple (FETCH). HotPower's DFRS is the nearest precedent. It intercepts OpenGL ES on an unmodified Android game to skip frames, but only in the idle state, and it only gates frame rate (p.3). Recovering motion vectors and depth from a translated API stream, or from the frame and depth buffers of an unmodified game, was not addressed in any paper I read.
2. **Thermal-aware choice of render resolution or frame-generation rate.** GearDVFS and zTT adjust CPU and GPU frequency only. Mob-FGSR reports runtimes but no sustained thermal runs. RenderSR's headroom analysis (p.8) is static. No paper I read couples an upscaler's own GPU cost into a thermal governor.
3. **Energy and thermal of frame generation or neural upscaling on a phone during real play.** FYE-SR reports a one-hour battery test for an SR loop (p.12, Fig. 24). Mob-FGSR, GFFE, RenderSR, LCS and QuickSRNet report no power or energy numbers.
4. **Causal temporal SR on an NPU for games.** The Mobile AI 2021 winner uses future frames (p.5). LCS names video evaluation as future work (p.4). No causal, NPU-resident, temporal upscaler measured on game frames appeared in these papers.
5. **Variable-rate or foveated shading combined with an upscaler on mobile.** My searches found only patents and vendor documentation (SNIPPET). No peer-reviewed paper I found measures VRS or foveation together with upscaling or frame generation.
6. **Coordinated CPU, GPU and render-resolution control.** Prakash et al. co-ordinate CPU and GPU frequency only (p.4-6). Nobody coordinates resolution with frequency under a thermal budget.
7. **Frame-rate control driven by motion or content change in real games.** HotPower's DFRS is idle-only and lists content-driven adaptation as future work (p.5).

## 3. Assumptions that look questionable for large PC games on mobile hardware

1. **Engine data is available and correct.** Mob-FGSR assumes forward-rendering MVs, depth and colour (p.3). GFFE notes G-buffers are missing even in some deferred renderers (p.3). Arm ASR requires motion vectors for all opaque, alpha-tested and alpha-blended objects, plus jitter handling (FETCH). Translated PC titles may not satisfy these conventions, and a wrong jitter or MV convention will not be obvious from the output.
2. **The base frame rate is above 30 fps.** Both Mob-FGSR (p.11) and Apple (FETCH) recommend this. Large PC titles on a phone GPU often miss it, and throttling makes it worse (Bhat et al. Table I; Prakash et al. Fig. 2).
3. **The game is GPU-bound.** Upscaling helps only if the GPU is the bottleneck. Prakash et al. show CPU and GPU temperature are strongly coupled (p.2-4). GearDVFS argues that CPU and GPU frequency have to be governed jointly, and that governing them independently performs worse (Sec 2.2, p.3-4).
4. **Per-game tuning is affordable.** RenderSR needs per-game weights (p.3). GFFE trains per scene set (p.7). This does not scale to an arbitrary library of translated titles.
5. **The NPU is available, and INT8 is acceptable.** FYE-SR and LCS assume this. The Hexagon FP16 path is far slower (FYE-SR p.4), and perceptual quality can drop under INT8 (FYE-SR p.2). Neither holds across all games or devices.
6. **Thermal behaviour measured on dev boards with throttling altered.** Bhat et al. disable the fan (p.5). Prakash et al. patch the kernel to delay throttling until 100 C (p.2). Both measure something other than a retail phone under default policy.
7. **Old measurements transfer to current SoCs.** HotPower (Nexus 5, 2015), Bhat (Nexus 6P, 2016-era SoC), and Prakash (Exynos 5250, 2016) are a decade-old hardware generation. The governors and thermal limits have changed a great deal since.
8. **PSNR, SSIM or LPIPS predict game-frame quality.** LCS argues they do not (p.4). GFFE argues PSNR and SSIM are weak for flicker (p.7). The project would need a perceptual or temporal metric validated on game footage, which none of these papers provides.

## Discrepancies found while reading

- Mob-FGSR Table 4 header says FG and SR "1080P"; its text (p.8) says "from 540P to 1080P".
- The 23.9% figure appears both as GearDVFS's gain over zTT (GearDVFS abstract, read) and, in a search snippet, as zTT's own power saving. Only the first is confirmed.
- Mobile AI 2021's abstract ("up to 80 FPS") and Table 1 (ZTE VIP at 113 ms per 10 frames, about 88 FPS) differ slightly.
