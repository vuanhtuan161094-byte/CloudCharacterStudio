# R17 — Native Rigify and CMU human motion retarget prototype

Scope: CHIBI-01 only; zero paid compute. Retain the R14/R15 rest costume geometry and replace proxy animation, not art. Actual Blender 4.3.2 CPU execution using R16 Rigify control probe (local source). Body joint placement remains an approximation underneath fused costume.

## Provenance
GitHub Actions run 48731326164, artifact 16494193355 downloaded, all contained file checksums verified. CMU Graphics Lab Motion Capture Database, BVH conversion by Bruce Hahne, pinned mirror https://github.com/una-dinosauria/cmu-mocap at 09a07f54f3bbb58797325f009282d0b2048a2871. Data obtained from mocap.cs.cmu.edu; the database was created with funding from NSF EIA-0196217. Use terms permit research/commercial products, not direct resale of motion data. Preserve acknowledgement and use terms.
Actual retargeted excerpts, source 120fps, target 24fps: Walk 02_01 frames 26–201 (36 frames), Run 02_03 frames 8–168 (33 frames), Sword 02_08 frames 715–895 (37 frames). T-pose frame one used for calibration; limb directions mapped to chibi proportions. Root motion preserved and scaled; FK arms, native IK legs, contact-based foot target lock and non-stretch reach correction. Reused independent R06 sword as rigid review prop; no finger grip or weapon VFX.

## Actual implementation
- 39 deform bones including secondary controls; 81 native Rigify drivers retained, zero invalid.
- Anatomical capsule priors with constrained surface-graph skin diffusion over 89,918 welded positions; four influences max, seam weights normalized. 4,681 high-confidence hand/leg/boot anchors have zero skirt/hair weights. Semantic regions remain approximate, not full physical part separation.
- Welded final mesh retains 180,000 triangles, six original materials and 540,000 UV loops. Bound native corrective smooth after armature; rest evaluated max delta 2.39e-7 normalized scene units.
- Evaluated IK ankle tracking maximum errors in three clips: 0.00003694, 0.00008033, 0.00013460 units. These are target-tracking measurements, NOT exact ground-contact/mesh-foot-lock proof.
- Corrective smooth reduced worst per-frame p99 edge-length ratio: Walk 2.759→2.258, Run 3.283→2.544, Sword 5.806→4.594. Edges longer than 0.004 rest units doubled in length at worst frame: 1.489%, 2.051%, 5.025%. Sword sleeve deformation remains a blocker. Mesh floor penetration remains possible (minimum measured z=-1.091 vs floor=-1.0). No claim of finished animation or artistic acceptance.

## Reproduce with permitted local source files
Use native Blender R16 probe, R06 standalone sword (sword_preview_source.glb), and verified CMU inputs in OUTPUT/mocap:
blender -b R16_probe.blend -P r17/prepare_rig.py -- OUTPUT
python r17/skin_graph.py OUTPUT
blender -b -P r17/source_probe.py -- OUTPUT
blender -b OUTPUT/R17_control.blend -P r17/retarget.py -- OUTPUT
blender -b OUTPUT/CHIBI01_R17_Rigify_Mocap.blend -P r17/attach_sword.py -- OUTPUT
blender -b OUTPUT/CHIBI01_R17_Rigify_Mocap.blend -P r17/corrective.py -- OUTPUT
blender -b OUTPUT/CHIBI01_R17_Rigify_Mocap_corrected.blend -P r17/render_corrected.py -- OUTPUT all
blender -b OUTPUT/CHIBI01_R17_Rigify_Mocap_corrected.blend -P r17/audit_corrected.py -- OUTPUT
python r17/package_review.py OUTPUT

No full eight-direction sprite export, no game integration. Source code only in public studio repository. No model, textures, rendered sprites, derived Hunyuan outputs or BVH binaries committed. License limits remain. Visual acceptance pending.
