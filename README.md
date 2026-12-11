# CloudCharacterStudio — R01/R02

Independent research studio for premium stylized chibi 3D characters. Public source code only: do not commit reference art or generated character assets without clearance. No game repositories, no Codex Cloud, no paid compute.

## Cloud Blender proof
GitHub Actions runs a single CPU probe on changes to the installer/workflow/scripts (and supports manual dispatch). Use the standard public Linux runner only. Time limit: 25 minutes; artifact retention: 3 days. The probe is an abstract curved geometry/material sample, not a character.

In Actions, open Cloud Blender R02 and inspect the artifact: PNGs, BLEND, GLB, manifest. A successful run proves technical operation, not artistic quality.

## Image-to-3D
Open CloudCharacterStudio_R01.ipynb in Google Colab using a free GPU. Upload the approved single-view character concept directly to Colab. The notebook clones this public code, runs the real Blender probe, installs upstream TripoSR, generates a candidate GLB and renders it in Blender. Do not buy compute. Stop on errors or insufficient GPU. Download the candidate review ZIP; keep it private. Single-view reconstruction may invent hidden geometry and fuse parts. No retopology, rig, character toon shader or artistic acceptance is implied.

## Sources
- https://github.com/VAST-AI-Research/TripoSR
- https://download.blender.org/release/Blender4.5/
- https://research.google.com/colaboratory/faq.html

R02 gates: actual headless Blender output; visual review; candidate GLB and 12 actual review renders; subsequent cleanup, toon materials and rigging.
