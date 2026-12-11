# DE04 — Advanced Face Reconstruction R&D
Owner selected C. Freeze DE03 commit 37f7d1a9f84013bef13f094d36720713f802558b, CI #5 technical PASS, visual FAIL. No edits to dark_empress, CHIBI-01, main or workflows. This standalone pilot only reconstructs a low-resolution face proxy; not full head, no sculpt integration.

## Research decisions
- DECA https://github.com/yfeng95/DECA and EMOCA are research/non-commercial; MICA https://github.com/Zielon/MICA depends on FLAME 2020 and additional pretrained networks. No deployment or downloads of these restricted models.
- FLAME 2023 Open released Nov 2025 under CC-BY-4.0 with official model terms, unlike academic FLAME 2023. https://flame.is.tue.mpg.de/modellicense.html ; https://flame.is.tue.mpg.de/ . Candidate for later higher-resolution fitting, requires separate authorized download and correspondence calibration. Not used in DE04. Do not assume all FLAME-related code or weights share its license.
- MediaPipe Face Landmarker official docs: https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker/python . SDK pinned to PyPI 0.10.32 (Apache 2.0); canonical mesh pinned to cad7f3ab99ebf175947e40c5252c642612aae927 (468 vertices, 898 triangles, verified blob). Official task bundle version float16/1 downloaded at runtime, SHA recorded. SDK and mesh license attribution required. Bundle terms and production redistribution still require independent verification. No bundled weights or photos. https://github.com/google-ai-edge/mediapipe/tree/cad7f3ab99ebf175947e40c5252c642612aae927 ; https://github.com/google-ai-edge/mediapipe/blob/cad7f3ab99ebf175947e40c5252c642612aae927/LICENSE .
- Approved five-view image manually inspected: 2048x683 displayed, approximate panel cuts 424,834,1244,1664 relative to 2048 width. AI views are not calibrated and need not be geometrically consistent. No source image in public repo.

## Experiment
1. Colab free GPU; MediaPipe CPU landmark detection; actual PyTorch CUDA optimization.
2. Detect each panel separately; require front + both three-quarter views. Profile may fail; flag and skip, never substitute predicted fake observations. Save overlays and raw detections.
3. Optimize shared 468-vertex mesh and individual camera poses/scales/translations with robust 2D loss, canonical visibility weighting, displacement, edge and Laplacian regularization. No reference texture projection.
4. Compare camera-only canonical baseline, frontal-only mesh, multi-view mesh. Hold out right three-quarter image, fit camera only on held-out view, compare against canonical and frontal-only.
5. Output three OBJ proxies, landmark/fitting overlays, surface comparison, geometry/held-out metrics, exact model hash and commit receipt. Numeric fit not artistic PASS.
6. Stop if face detection fails, held-out metrics do not improve or mesh distorts. Do not integrate until visual gate. The proxy is low-resolution and open, not a riggable closed head. FLAME open higher-resolution fit and transfer into MPFB topology are separate later decisions.

## Run
Open DE04_Colab_GPU.ipynb from dark-empress/de01, choose free GPU T4 if available, Run all, upload only the approved five-angle portrait sheet. The notebook downloads a ZIP even if failure occurs. No paid GPU. Availability not guaranteed. Colab has not run yet; no inference or GPU claims. Synthetic solver check is executed at the start of the actual GPU run; no synthetic evidence is a real reference fit.

## DE04.1 — private-input offline CPU route
Owner asked assistant to do all feasible work. The current assistant execution environment has CPU PyTorch but no MediaPipe and cannot fetch model dependencies directly. The 468-point optimization does not require a GPU. Allow CPU, cap torch threads to 2. A branch-only dependency workflow packages the official pinned public software and model downloads with checksum provenance, source script and license. No owner reference images, landmarks, credentials or generated character assets are sent to the public runner. Use the bundle locally with the private input and existing PyTorch. Colab remains an alternate environment. This is dependency preparation, not a completed face fit. No change to DE03 or main.
