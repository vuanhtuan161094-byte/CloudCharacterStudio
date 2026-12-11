# V2.03 — Premium Character Foundation (prototype)

Owner requested parallel body refinement, garment art, and independent head/hair tests. Local Blender 4.3.2 CPU, no paid compute, no new concepts, no game integration. Preserve V2.02 body (6654 quads), Rigify and actual CMU source actions. R14 is a visual donor, not a fully separated anatomical mesh. Extracted face, hair cap, long hair and crown surfaces are provisional, not complete closed standalone head/hair reconstruction. Donor skirt and boot cutouts were rejected. Retain fitted V2.02 sleeves and corset; radial transfer of visible donor art covers 38.77% of the corset texture. Shoulder surface cutouts remain provisional.

Five new curved garment pattern surfaces directly follow the existing REF06B isolated artwork contours and UVs. They have independent rig weights, 0.0028 thickness and lining; total 15,294 base triangles. Waist band 672 quad faces. Two fitted boot shells follow the V2 body surface, with copied anatomical weights and a 512px atlas projected from four existing boot views (887 and 1001 faces). These are not fully simulated sewn garments; side silhouette remains too flat. Head/face and shoulder artifacts inherited from donor remain. Do not claim art approval.

Actual measured XY stance-point deviations, normalized Blender units, before and after: Walk .02712991 -> .00574616; Run .03015114 -> .00952564; Sword .01897252 -> .00230443. Mean vertical contact error remains approximately .002; no sampled body sole penetrates floor. This metric is not exact physical contact or complete motion approval. 106 source-action frames measured. Three action copies accepted, original actions retained. Nine sampled dressed poses still contain sleeve/corset and garment/body triangle overlaps. Collision gate FAIL. Five native static render angles, three head close-ups, motion pose sheet and actual sampled-motion review. No production sprite export.

Reproduce from authorized local assets. OUTPUT contains the R17 motion receipt as motion_source.json and uses the existing V2.02 blend, R14 donor blend and approved REF06B original.
blender -b CHIBI01_V202_Parallel.blend --python-exit-code 1 -P v203/build_modules.py -- OUTPUT R14_sprite.blend
python v203/prepare_panels.py OUTPUT REF06B.png
blender -b OUTPUT/CHIBI01_V203_Foundation.blend --python-exit-code 1 -P v203/fit_patterns.py -- OUTPUT
python v203/prepare_boots.py OUTPUT REF06B.png
blender -b OUTPUT/CHIBI01_V203_Patterns.blend --python-exit-code 1 -P v203/fit_boots.py -- OUTPUT
blender -b OUTPUT/CHIBI01_V203_Premium_Foundation.blend --python-exit-code 1 -P v203/contact_fit.py -- OUTPUT
blender -b OUTPUT/CHIBI01_V203_Premium_Foundation.blend --python-exit-code 1 -P v203/review.py -- OUTPUT static
blender -b OUTPUT/CHIBI01_V203_Premium_Foundation.blend --python-exit-code 1 -P v203/review.py -- OUTPUT motion
blender -b OUTPUT/CHIBI01_V203_Premium_Foundation.blend --python-exit-code 1 -P v203/audit.py -- OUTPUT

Final blend SHA256 81c41e2cf714611c90297b5b3b4649b14f7154a91ec46e90dd1bb45e4fbd9d53. Source only committed, not derived models, textures or rendered outputs. Respect source licensing. Zero paid compute.
