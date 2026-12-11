# CHIBI-01 — R06 single-character research
Date: 2026-12-11. Scope: one beautiful usable character; no library or factory.

## Evidence and decision
R05 run 48695829314: technical success, artistic rejection based on actual 18-view render sheet, artifact 16479950233, archive SHA256 bbacda07a0808cf06aa8088d8e8cb6e65d01c83db70199d58e36d131a606eda1. Corrected orientation and tested materials, but face is blurred, hair/robe forms look melted, rear shape is poorly defined. R05 manifest: 72,619 vertices; 144,990 rendered triangles; zero UV layers; no rig. Raw R04 GLB inspected with trimesh process=False: 72,619 vertices, 144,996 triangles, non-watertight, 34 connected components; largest 144,386 triangles (~99.58%). Connectivity does not by itself identify semantic parts; clay and side/back images establish visual failures. Retain as silhouette and proportions reference only. Do not spend further runs polishing the same flawed full-body mesh.

## Source study and applicability
- https://github.com/VAST-AI-Research/TripoSR/blob/main/run.py : --bake-texture and --texture-resolution; source exports UVs using xatlas and separately writes texture.png. Check OBJ/material linkage rather than assuming baked GLB is correct. Texture baking can transfer appearance but cannot repair lost shape. Our free CPU pipeline is proven for vertex-colored extraction only.
- https://github.com/jpcy/xatlas : MIT mesh parameterization library; useful for UV atlas of approved separate parts. Does not solve articulation topology.
- https://github.com/Stability-AI/stable-fast-3d : UV, material prediction, illumination disentanglement and CPU support. Official weights gated on Hugging Face; requires authorized access and license review before testing. No credentials in public repo. Candidate comparison only.
- https://github.com/Tencent-Hunyuan/Hunyuan3D-2 : 2mini and 2mv variants; upstream cites 6 GB shape / 16 GB complete shape and texture. Multi-view geometry candidate with approved matching views; not validated on our standard CPU runner. Check model terms.
- https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1 : upstream cites 10 GB shape, 21 GB texture, 29 GB combined; do not assume free T4 supports complete pipeline.
- https://github.com/xxlong0/Wonder3D : research alternative using cross-view color and normals, not validated here.
- https://github.com/wgsxm/PartCrafter : part-aware compositional mesh generation, research candidate for separating semantic components; not yet run, no promise of character-quality or suitable rig.
- https://github.com/microsoft/TRELLIS.2 : upstream requires at least 24 GB GPU; not a default free T4/CPU route.
- https://studio.blender.org/training/stylized-character-workflow/5d52987f1afa2dafe69820c9/ : retopology proceeds from head/body to hair/clothes, large stylized folds are actual geometry. Free lesson, not an imported asset.
- https://github.com/saturday06/VRM-Addon-for-Blender : reference for MToon shading and export; later stage only; retain engine-compatible material path.
- https://github.com/VAST-AI-Research/UniRig : skeleton and skin-weight prediction; only after geometry acceptance.

## R06 recommended recovery
1. Keep identity, hair palette, robe palette and cloud motif from approved reference. Make neutral standing/A-pose front, side, back consistent sheets; no floating weapon, wind-blown long panels crossing limbs. This is a modeling reference, not a replacement hero concept. Artist/owner approval only if material design changes.
2. Geometry first: isolate head, body, hair cap and flowing locks, sleeve/skirt panels, boots, ornaments, weapon. Compare alternative reconstruction if accessible and use Blender explicit mesh/curve modeling where AI fails. Use R05 as proportion envelope, not final mesh. Preserve hair-over-eye design but model facial geometry behind it. Never treat color segmentation as guaranteed anatomical separation.
3. Inspect clay from front, side and back; reject fusion of body with flowing hair or robe; eyes and face must be readable; no reliance on image projection to conceal silhouette defects. No more decorative CI loops on R05.
4. Only after geometry is acceptable, unwrap UVs, bake colors, selectively reproject the input image using visibility/normal checks and manually/procedurally draw gold trim, cloud motifs and gradients. Unknown back surfaces need coherent design; do not duplicate projected front features across the back. Major folds/edges and jade or armor relief are geometry; tiny details are texture/normal maps.
5. Validate actual render versus concept (close face, side, rear, 360 degree, map-scale) then rig and animate; no automatic artistic pass.
6. Deliver one .blend + .glb and actual render evidence. No other character or game repo changes, no Codex Cloud or paid compute.

Status: research and R05 evidence review complete; R06 geometry rebuild NOT yet executed. No additional CI triggered by this note.