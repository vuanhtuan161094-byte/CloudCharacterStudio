# DE04.1 — Actual private-input CPU experiment, 2026-12-11

Source commit: 02dddba215caaa6572772abedaa892697d15f1d0. Dependency workflow: https://github.com/vuanhtuan161094-byte/CloudCharacterStudio/actions/runs/48737121043 (PASS). Public dependency bundle checksum verified. MediaPipe 0.10.32 successfully imported in the assistant's offline CPU environment, PyTorch 2.10.0+cpu. No Colab or paid compute used. Actual approved 2172x724 face sheet processed locally. No source photos, raw landmarks, generated meshes or manual image-point coordinates committed to this public repository.

Automatic detection succeeded on front and both three-quarter panels (478 raw landmarks each; first 468 used). Both full profiles failed automatic detection. Separate local pilot annotated ten approximate visible midsagittal points per profile, low-weighted; these are NOT automatic detections. Fit symmetric mesh displacements using reflection correspondences from canonical vertices, bounded tanh deformation, stronger Laplacian/edge regularization and independent cameras. Compare with same camera-only held-out evaluation. In each held-out trial, excluded the named three-quarter panel from shape fitting; fit camera only for evaluation.

| Candidate | Left holdout RMSE / face height | Right holdout RMSE / face height |
|---|---:|---:|
| Canonical | 2.2176% | 2.2601% |
| Front only | 1.1926% | 1.1936% |
| Original unconstrained multi-view | 1.3377% | 1.3000% |
| Symmetric regularized | 0.7678% | 0.7825% |
| Symmetric + manual profiles | 0.7926% | 0.7886% |

Symmetric candidate is best of tested alternatives on held-out dense landmarks. Original multiview edge strain p95 32.77%; symmetric 19.26%; symmetric + profiles 18.94%. All three have 468 vertices, 898 triangles, finite values and zero triangles below the area threshold. The proxy is open, has no eyeballs or closed scalp, and is not riggable as a complete head. Edge strain, uncertain depth, AI view inconsistency and limited resolution remain material blockers. Numeric landmark error is NOT identity fidelity or visual acceptance. Manual profiles did not improve held-out three-quarter scores relative to symmetry only. Do not transfer directly to Blender or continue uncontrolled sculpt iterations.

Decision: retain DE03 unchanged. DE04 local experiment successful as low-resolution geometry R&D; production face unresolved. Next candidate: higher-resolution FLAME 2023 Open with verified license/weights, corresponding landmarks, symmetry and held-out validation; no claim that access, fitting or aesthetics are already proven. Full local receipt, five OBJ files, review overlays, scripts, checksums and logs are supplied to owner as conversation ZIP; no private artifacts in repo.
