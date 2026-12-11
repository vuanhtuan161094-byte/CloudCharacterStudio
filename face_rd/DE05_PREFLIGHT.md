# DE05 — Advanced head reconstruction: access gate and CPU preflight
2026-12-11. Owner selected C and explicitly permits publishing project concept artwork, code and research results. Do not publish personal credentials or unrelated files. Preserve DE03, CHIBI-01 and main.
 
## Official FLAME model access
The official source https://flame.is.tue.mpg.de/index.html announces FLAME 2023 Open (Nov 2025). The Open Model License https://flame.is.tue.mpg.de/modellicense.html applies only to this edition; it permits sharing and adaptation including commercial use with attribution, license link and modification notice, subject to the published terms. https://flame.is.tue.mpg.de/download.php redirects to sign-in. No verified public redistribution of the needed model was obtained. Do not substitute old academic-only FLAME weights or assume related assets inherit the Open license. User must download the authorized FLAME 2023 Open archive and official corresponding landmark embedding (if distributed separately); no account credential required in chat. No FLAME weights loaded; no FLAME fitting performed. No Blender transfer.
 
## Actual CPU parametric preflight
Source: approved DE04 landmarks (front, both three-quarter views) and MediaPipe canonical face mesh. Used graph Laplacian eigenmodes, reflection symmetry, rank-reduced deformation basis, bounded coefficients, robust weak-perspective fitting with individual cameras. Held-out three-quarter view excluded from shape fitting; evaluation fits camera only. This is a real parametric optimization experiment, NOT FLAME or higher-resolution reconstruction.
 
| Candidate | Left holdout RMSE / face height | Right | Mean | Edge strain p95 (full three-view fit) |
|---|---:|---:|---:|---:|
| Canonical (camera only) | 2.2198% | 2.2614% | 2.2406% | 0% |
| Spectral 12 (19 coefficients) | 1.4114% | 1.3892% | 1.4003% | 16.89% |
| Spectral 24 (38 coefficients) | 1.1790% | 1.1724% | 1.1757% | 27.01% |
| Spectral 48 (74 coefficients) | 0.9159% | 0.9291% | 0.9225% | 32.99% |
| DE04 symmetric direct (prior recorded experiment) | 0.7678% | 0.7825% | 0.7752% | 19.26% |
 
All spectral candidates are finite, 468 vertices and 898 triangles, zero triangles below the degeneracy threshold. Best spectral proxy is worse than previous DE04 symmetric candidate; retain DE04. Do not inflate resolution by subdivision or label proxy as FLAME. Local archive DE05_parametric_preflight.zip contains executed script, log, receipt, three OBJ meshes and basis NPZs; script SHA256 2a1dca493536d47f6811def001e95d4012cc53700901b07bd1e2fa693b20f773. Attribution: Google MediaPipe, Apache-2.0 (canonical mesh pinned cad7f3ab99ebf175947e40c5252c642612aae927); modified geometry. License file in local archive. No external weights included.
 
## Acceptance plan
1. Obtain authentic Open archive and matching landmark data; verify provenance, SHA256, dimensions, mesh and license. Never execute untrusted pickle.
2. Calibrate semantic/barycentric correspondences and coordinate convention; use validated points only. Adapt the tested solver to the actual shape basis. Fit neutral head, compare baseline/front/multiview on both held-out views with the same points/weights. Do not compare a sparse-landmark metric directly with earlier dense metric.
3. Inspect orthographic front/profile renders, contour, eyelids/lips/nose, edge strain, normal consistency. Identity and artistic acceptance are distinct from numerical fit.
4. Only after genuine FLAME review, test transfer to existing MPFB mesh as reversible shape key, preserve body topology/UV/rig, refit eyes and hair, verify neck seam and motion. No integration until evidence.
 
Status: preflight completed; authentic FLAME model access is sole current external dependency. No claim of FLAME inference, high-resolution output, visual acceptance or production readiness.
