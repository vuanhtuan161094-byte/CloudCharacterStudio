# R13 — costume lock and selective ornament relief

Owner decision: lock R10 costume geometry. R13 uses R12 as the immutable base (SHA256 b72e5bce9cc450cb8f8e42f4fd418fef235149ec0f25631d894d544fedf89425). All six original mesh definitions, position/index/normal/UV accessors and original binary bytes remain unchanged. New gold relief is reconstructed only over visible reference-colored regions of the existing surface, with depth-continuity checks and closed shell construction. 39 new closed independent meshes, 20,646 additional triangles, 200,646 total triangles, eight material groups. Two crystal candidates rejected for depth discontinuity. This does not constitute full reconstruction of accessories or animation retopology.

Final shader variant retains original base-color image and binary data; removes metallic/roughness texture binding on the six original materials in favor of material-specific scalar values; reduces excessive clearcoat/sheen. It is a candidate, not an artistic acceptance. Actual VTK 9.6.2 PBR renders were generated from the GLBs: R12 two angles and R13 seven angles, identical cameras and lighting. Greenish highlights and visible source-mesh artifacts remain. No Blender execution in this environment. The Blender review script is authored and syntax-checked only.

Reproduce (local, permitted input files):
python r13/project_ornaments.py --r10 /path/r10 --r11 /path/r11 --r12 /path/r12 --premium-script r12/premium.py --out /path/r13
python r13/master.py --base /path/r12/CHIBI01_R12_premium.glb --projection /path/r13/projection.npz --out /path/r13
python r13/material_finish.py /path/r13/CHIBI01_R13_master.glb /path/r13/CHIBI01_R13_Premium.glb
python r13/render_pbr.py --base /path/r12/CHIBI01_R12_premium.glb --model /path/r13/CHIBI01_R13_Premium.glb --out /path/r13/final_render
Optional Blender (not executed): blender -b -P r13/blender_review.py -- --input /path/r13/CHIBI01_R13_Premium.glb --out /path/r13/blender

Final GLB SHA256 a2d0dfc059db79e12a69d8e26e4f2d1ed423bbd8c1a857853042e60a6fdcaad3. No paid compute; no derived Hunyuan model or textures uploaded to public repo; no game repo changes. Respect license conditions.
