# DE08 — Pixal3D Low VRAM feasibility pilot
Owner selected B; keep DE07 and its running Colab session unchanged. Preserve DE01–DE06, CHIBI-01, main. No paid compute.
 
## Verified upstream
TencentARC/Pixal3D default branch master pinned f7cf38429b0bd264f1995f0f8743a88b1c728b94 (2026-09-01). https://github.com/TencentARC/Pixal3D ; https://huggingface.co/TencentARC/Pixal3D (model card MIT; review third-party dependencies/model terms independently). Mainline implementation uses TRELLIS.2 backbone; multiview entry inference_mv.py and separate pipeline_mv.json weights. Official single-view CLI estimates 10–12 GB GPU peak in low-VRAM mode, resolution 1024. That estimate is not T4 certification. T4 SM75, 15 GB GPU, 12.7 GB host RAM, 112.6 GB disk as shown by owner's free Colab session. TRELLIS.2 upstream verifies A100/H100 with >=24GB, and custom CUDA extensions, NATTEN, sparse attention, BF16 and host offload can block T4 independently of advertised GPU memory. Do not install H-series-only HF demo requirements on T4. Do not run both models simultaneously or spend paid credits.
 
## Completed actual input preflight
Reused exact four approved DE07 PNGs; CRC and SHA-256 verification, alpha, dimensions (1024x1024), and camera rotation/direction checks pass. No new art. Official example orbit 0,90,180,270 degrees; 20-degree FOV, distance 3.119204998, mesh_scale=1. Front, left-facing profile, back, right-facing profile assigned respectively. These are assumed perspective cameras for uncalibrated AI orthographic views, not measured camera poses; side arm pose mismatch remains. Package DE08_Pixal3D_multiview.zip SHA256 049fc834ad078e390548986ff2ffa2c9f38f9ceffd81ff230e5d837d02fd819e supplied in conversation, not committed binary. 
   
## Hosted-first test
Official single-view demo https://huggingface.co/spaces/TencentARC/Pixal3D was Running on Zero when checked; it accepts image, target resolution, seed, camera FOV and Extract GLB. Official alternate server https://huggingface.co/spaces/TencentARC/Pixal3D-Server redirects to remote instances. Hosted GPU availability, queue and free quota are not guaranteed. Use existing front.png, 1024 resolution, seed 42, auto FOV and default advanced settings; extract GLB. A second run at 1536 only after first accepted technically and free quota available. Do not confuse single-view hosted output with actual multiview. Assistant environment failed direct Space API access (DNS unavailable); API requires authenticated HF token/quota, no authenticated browser session or GPU available. No request to share secret tokens. User must initiate hosted browser test and return GLB. 
   
## Optional multiview CLI (ONLY in compatible installed environment)
ATTN_BACKEND=sdpa python inference_mv.py --views_dir DE08_Pixal3D_views --output DE08_candidate.glb --low_vram --resolution 1024 --seed 42 --num_views 4
This is the verified upstream CLI syntax, not a tested T4 installer. Do not claim T4 PASS, do not launch a speculative install in current DE07 session. 
   
## Acceptance
Actual GLB import, check dimensions and materials/texture maps, render six views and face closeup; compare with approved art and DE07 if available. Mesh may be fused and not rig-ready. No generated 3D output yet; status INPUT_PREFLIGHT_PASS / INFERENCE_NOT_RUN.
