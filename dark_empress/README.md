# DARK EMPRESS-01 — DE01–DE02 first human prototype
One premium adult fictional Korean stylized-realism character, not a character factory. Keep CHIBI-01 unchanged and do not merge main. Owner preset is locked in preset.json; numeric morph mapping is an initial hypothesis, not approved geometry. DE-REF01 face, DE-REF02 body, DE-REF03 4 views and DE-REF04 face sheet were reviewed in chat. Images are not uploaded to the public repository. Front/back and side poses differ; do not treat AI images as calibrated orthographic scans.

## Method
Use Blender 4.5 LTS from the existing checksum-verified installer and MPFB 2.0.18 source at d0a32e57a7f915cb2f2b95410e2117648c7bbb7e. The pinned macro.json confirms female = 0; the example sample's gender setting is inconsistent. Use actual named targets and a fitted standard game rig; separate hair, eyes, brows, lashes and opaque sportswear using CC0 MakeHuman system assets. These assets are temporary placeholders, not the final Korean face/hair/costume. Do not use a fused image-to-3D mesh. Do not redistribute owner reference art. No paid compute, no game repo changes, no Codex Cloud.

## Evidence
Branch-only public standard GitHub Actions CPU workflow; 35-minute cap, read-only token, no secrets. Build saves a genuine editable BLEND, a separate GLB staged via MPFB export service, 4 orthographic body renders, 2 close face renders, and rig/skin export validation (pose testing is deferred). Technical assertions do not prove beauty or lack of clothing clipping. No automatic visual PASS. If a download or MPFB call fails, stop and inspect logs; no simulated result.

## Sources and licensing
- https://github.com/makehumancommunity/mpfb2/tree/d0a32e57a7f915cb2f2b95410e2117648c7bbb7e
- https://github.com/makehumancommunity/mpfb2/blob/v2.0.18/LICENSE.ASSETS.md (CC0)
- https://github.com/makehumancommunity/mpfb2/blob/v2.0.18/LICENSE.CODE.md (GPL; no vendored code committed)
- https://static.makehumancommunity.org/assets/assetpacks/makehuman_system_assets.html (CC0 system pack)
- https://github.com/makehumancommunity/mpfb2/blob/v2.0.18/script_samples/10_complete_character_export_fbx.py (service usage)
- https://docs.blender.org/manual/en/4.5/advanced/command_line/extension_arguments.html

Status at commit: implementation authored; cloud execution and actual visual review pending. No claim of AAA face fidelity, final textures, facial rig, animation readiness, or final modular outfit.

## DE01.1 — exact CI blocker and Colab fallback
Run 48731217866 / job 149800751872 installed Blender 4.5.16 and MPFB 2.0.18, reached the save stage, then failed because bpy.ops.wm.pack_all is not a Blender operator. Replace only with bpy.ops.file.pack_all; initialize the saved review camera before saving. No morph changes. No rendered result in run #1. The Colab notebook DE01_Colab_CPU.ipynb clones this isolated branch and runs the same CPU script, packages a receipt on success or failure, and records the exact commit. It is an alternative execution environment, not a new AI reconstruction method. No GPU required for MPFB. Colab availability and runtime duration are not guaranteed. Notebook execution not yet verified.

## DE01.2 — download blocker
Run 48731718937 / job 149802385235 failed at the original Blender download with curl exit 22 (HTTP 403); did not reach the corrected pack operator. Switch only Dark Empress installer to the official Blender mirror advertised by https://www.blender.org/download/release/Blender4.5/blender-4.5.16-linux-x64.tar.xz/ . Preserve Blender 4.5.16 and check the official release checksum before extraction. Add stage markers. Do not change morphs, rendering parameters, assets or CHIBI-01. If official mirror is unavailable, stop and use existing DE01 Colab notebook; no repeated CI retry loops. Mirror access on this runner not yet verified.

## DE02 — TOTAL HUMAN ART REBUILD candidate 01
Baseline DE01.2 commit 6b8f0f16f2601df6e6083eda7dcf1001757e2932 / run 48731910882 passed technical validation; actual renders show a generic face, small eyes, pale flat skin, helmet-like placeholder hair, broad waist and a less elevated leg/hip silhouette than the approved DE-REF03–04. Do not claim aesthetic PASS. Owner preset is unchanged; MPFB coefficients revised as hypotheses. DE02 adds 14+ verified built-in target adjustments, game-engine compatible PBR diffuse color correction, UV-native soft blush/eyeshadow/lip/beauty-mark layer anchored to actual mesh joints, dark long01 independent hair asset (not final bun or final hairstyle), updated eye and skin roughness/SSS, one level render smoothing and less flat studio lighting. Sportswear remains a placeholder for coverage and independent fitting. No concept photos projected to mesh. Preserve topology, UV, shape keys, armature, separate assets and source history. Actual review requires all 8 renders, including a side face and rear without hair. Run workflow from isolated branch only; no CHIBI-01 changes, no main merge, no paid compute. No claim of pose/clipping or final artwork acceptance.
