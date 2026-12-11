# V2.02 — Parallel Body & Clothing
Owner selected parallel body and clothing proof; no new concept, paid compute, full costume, production sprites or game integration. Blender 4.3.2 native CPU execution. Preserve V2 body (6656 vertices / 6654 quads), neutral head proxy, Rigify and original R17 CMU actions. Source V2 blend: CHIBI01_V2_Body_Sleeve_Proof.blend, SHA256 2b406a819934a3cb9695bb1a02ee9178999b8f76571f2a5250f6527aba98ee74.

## Actual results
Vertical foot IK fit uses actual evaluated sole surface (267 left / 321 right selected vertices), contact intervals from R17 motion receipt, source actions copied. Walk / Run / Sword 36 / 33 / 37 frames; average contact absolute error in normalized Blender scene units .018176 / .026362 / .028216 -> .002047 / .002042 / .001917. No evaluated body vertex below z=-1 at these 106 sampled frames. No claim of exact horizontal foot locking or continuous subframe contact.

Two independent fitted sleeves each 2624 vertices / 2560 quads and fitted waist corset 2960 vertices / 2880 quads. Native separate open pattern meshes, normalized rig weights, UV, lining, gold binding, three local clearance passes. Sleeve paint uses rectified REF06A outer-panel reference sample, corset design is a simplified authored UV approximation. Rest body unchanged. Not full reference-quality clothing. No cloth physics.

Measured maximum BVH face-pair counts across Walk / Run / Sword: sleeve-body 78 / 42 / 633; corset-body 130 / 71 / 280; garment-to-garment 569 / 431 / 4130. Prior sleeve-body maxima 314 / 186 / 1200, with different garment tessellation; counts are not penetration areas or strict percentage comparisons. Collision gate FAIL. Worst body edge p99 1.232 / 1.312 / 1.367. 17 native Blender review PNGs and 54 actual motion preview PNGs, sampled every two frames at 12 fps. Attempted arm collision adjustment did not complete and was not saved or included. Keep candidate for review, no artistic acceptance.

## Reproduction (authorized local copies)
Set OUTPUT/motion_source.json to the R17 motion_receipt.json. Sleeve crop is the approved REF06A isolated outer sleeve crop used in V2 (215x302 pixels, excluding other modules). 
blender -b CHIBI01_V2_Body_Sleeve_Proof.blend --python-exit-code 1 -P v202/motion_fit.py -- OUTPUT
python v202/paint_modules.py OUTPUT REF06A.png sleeve_source_full.png
blender -b OUTPUT/V202_BodyMotion.blend --python-exit-code 1 -P v202/garment_fit.py -- OUTPUT
blender -b OUTPUT/CHIBI01_V202_Parallel.blend --python-exit-code 1 -P v202/review_v202.py -- OUTPUT review
blender -b OUTPUT/CHIBI01_V202_Parallel.blend --python-exit-code 1 -P v202/review_v202.py -- OUTPUT motion

Actual candidate SHA256 1983da641652f590c3a8f3bbf8942574a179f1375af6bf8cef1972406d3d3d31. Only source scripts in public repository, no derived model/texture/render output. Respect Hunyuan and CMU terms. Zero paid compute.
