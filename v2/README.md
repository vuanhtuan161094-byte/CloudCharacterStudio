# CHIBI-01 V2 — Body First, modular costume, sprite-first
Owner selected Total Character V2. Preserve R10 costume art reference, all eight approved sheets, R14/R17 work as archived experiments, native Blender/Rigify and verified CMU motion data. No new concept images, no paid compute, no character factory, no game repo changes.

## Production gates
1. Body: independent fitted anatomy in a neutral suit, continuous quad topology, anatomical joint fit, body-only heat/skin weights. Verify three real CMU clips and foot contact before costume. Do not accept a neutral mannequin as final character art.
2. Head and hair: reconstruct independent stylized face/skull and hair pieces against REF04/05; validate profiles and rigid/secondary weights. The placeholder head in this proof is NOT final design.
3. Costume: fit separate bodice, sleeves, waistband and skirt panels, boots, shoulder armor, crown and weapon. Use actual sewn/pattern-based thin surfaces for cloth (open boundaries, lining, UV, independent weights); use retained R10 as visual donor/reference and isolated reference reconstruction for complex rigid forms. Reconstruct only parts that can be validated; no full-costume fused mesh as a body. No requirement for high polygon count or photoreal PBR; prioritize readable 2D silhouette, color and motion.
4. Integration: fit, test sleeve/arm and skirt/leg collisions across actual motion, independently animate cloth/hair, verify no major stretching, no visible penetration or sliding feet; correct action-specific collisions or simplify silhouette with owner approval. Do not equate zero invalid drivers with visual success.
5. Sprite: approve front, profiles and three representative motions at target pixel size before any direction atlas production. Then export only required directions/actions, stable camera and pivot.

## Actual V2 feasibility proof
Native Blender 4.3.2 local CPU. Source body is independent REF03 TripoSR reconstruction from R06.1, not the R10/R17 fused model. Removed disconnected fragments, sealed neck, piecewise fitted body to existing R17 bone landmarks, voxel cleanup, native QuadriFlow: 6,656 vertices, 6,654 all-quad faces; zero boundary/nonmanifold edges. This is a provisional body fit; not manual anatomical retopology approval. Neutral ellipsoid head is only a proxy. Reuse R17 Rigify and its actual three CMU-derived actions. Native bone-heat weights, normalized to <=4 influences, all sums exactly 1, zero active SEC-cloth weights on body. 81 valid Rigify drivers.

Two independent open sleeve surfaces, each 2,240 vertices / 2,176 quads before modifiers. Independently weighted armature, corrective smoothing, local Geometry Nodes body-clearance correction, Solidify thickness 0.0035, lining, gold cuff strip and authored simplified cloud pattern inspired by REF06A. Not equivalent to the detailed approved sleeve or full outfit. No cloth physics simulation. The second pass reduces worst BVH face-pair intersections for walk (666 to 314) and run (736 to 186), but increases worst sword overlap (1071 to 1200); intersection pairs do not measure penetration area. Collision gate FAIL; cannot accept as ready. New body-only worst per-frame p99 edge-length ratios 1.217, 1.288, 1.353 (walk/run/sword); proportion of measured edges longer than twice rest length 0%, .0601%, .0526%. These figures are not directly comparable to R17 full fused costume topology. Existing action root/foot positions still need adaptation to the new body (min body z -1.071 vs nominal ground -1). No claim of full body fit, sleeve art or animation acceptance.
Actual native Blender renders: 15 review PNGs; 54 motion preview PNGs sampled at 12 fps from 24 fps CMU-derived actions. No image generation, no production sprite atlas.
Source .blend SHA256: 2b406a819934a3cb9695bb1a02ee9178999b8f76571f2a5250f6527aba98ee74.
Reproduce with authorized local copies:
blender -b R06_candidate.blend --python-exit-code 1 -P v2/prepare_body.py -- OUTPUT
python v2/prepare_sleeve_texture.py REF06A.png OUTPUT
blender -b CHIBI01_R17_Rigify_Mocap_corrected.blend --python-exit-code 1 -P v2/bind_and_garment.py -- OUTPUT
blender -b OUTPUT/CHIBI01_V2_Body_Sleeve_Proof.blend --python-exit-code 1 -P v2/review.py -- OUTPUT
blender -b OUTPUT/CHIBI01_V2_Body_Sleeve_Proof.blend --python-exit-code 1 -P v2/preview_motion.py -- OUTPUT
Source only in public repo. No derived models, textures or rendered animation published. Respect Hunyuan and CMU terms. Zero paid compute.
