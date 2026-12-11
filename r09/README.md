# R09 CHIBI-01 zero-budget surface polish
Local CPU run on R08 painted Hunyuan3D-2mv mesh. No new AI inference, GPU or model files committed. Preserve original R08 for comparison. Actual six-angle triangle rasterizer review; not Blender.
Commands:
python r09/geometry.py --input /path/CHIBI01_R08_color_high.glb --out /path/r09
python r09/paint.py --input /path/r09/geometry.npz --inputs /path/four_views --out /path/r09
python r09/lod.py --paint /path/r09/paint.npz --out /path/r09
python r09/export_linear.py --out /path/r09
python r09/review_lod.py --out /path/r09
Dependencies: vtk 9.6.2, numpy, trimesh, scipy, opencv-python-headless, Pillow, numba.
Actual high: 520550 vertices / 1041264 triangles; closed edge manifold test PASS; Euler -82 retained; 42 near-zero-area faces become zero after bounded windowed sinc smoothing. Volume change approx -0.009%. New paint uses stricter occlusion/edge masks with old color anchors, 61.26% directly observed in the new pass. Low-confidence areas retain previous paint; no claim of new complete texture.
Actual accepted as technical preview only: QEM detail 89918 vertices / 180000 triangles, watertight, Euler -82, volume change -0.0263% relative to R09 high. 85000 target rejected, preserve-topology fallback also rejected. This is decimation, not animation retopology or semantic part separation. No UV/PBR maps, rig, animation, Blender visual approval or commercial clearance. Color change is modest; existing self-contact and fused hair/fabric must be addressed selectively rather than global smoothing.
GLB receipts: high bf1c274af00b1337303af83851cc73b826f8ca6b2b3ef4e2c7caa71c55b3c20e; detail a5b8bf1c91d48150cb4780a523882c36711e22d5ae79a9cee1f8f5ca3ae65b3a.
Hunyuan-derived outputs remain outside public repo; respect applicable license/territory constraints. No changes to game repos.
