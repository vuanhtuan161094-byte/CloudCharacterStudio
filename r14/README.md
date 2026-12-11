# R14 — 2D sprite priority, native Blender

Owner requested fixing side angles in Blender and simplifying art for a 2D game, not generating concept images. Rebase onto R12 to discard all 39 R13 raised ornament meshes, preserve R10 costume form, and use side-dominant visibility-weighted reference paint with front-facing protection. No geometry deformation. Replace reflective PBR with restrained matte/emission-assisted materials to preserve painted colors at sprite scale.

Actual execution: Debian Blender 4.3.2, local Cycles CPU, runtime assembled and checksum verified from GitHub Actions run 48718707090. Native .blend saved with packed texture; native GLB exported. 6 mesh objects, 180000 triangles, imported geometry fingerprint unchanged. 4 review PNGs at 640px, 8 static direction PNGs at 256px, transparent background, orthographic elevated camera (12 degrees for sprites). No rig or animation. No new concept image generation, no paid compute. Side paint changes 930967 atlas texels by more than 3 levels; original underlying head and cloth geometric artifacts remain. Visual acceptance pending owner. This is a static sprite prototype, not final animated game assets.

Reproduction using permitted local inputs:
python r14/prepare_side.py --r10 /path/r10 --r11 /path/r11 --r12 /path/r12 --inputs /path/four_views --out /path/r14
blender -b --factory-startup --python-exit-code 1 -P r14/blender_finish.py -- --input /path/r12/CHIBI01_R12_premium.glb --paint /path/r14/R14_baseColor.png --out /path/final
blender -b /path/final/CHIBI01_R14_sprite.blend --python-exit-code 1 -P r14/render_directions.py -- --out /path/final --mode review
blender -b /path/final/CHIBI01_R14_sprite.blend --python-exit-code 1 -P r14/render_directions.py -- --out /path/final --mode sprites

Native Blender output SHA256: fc9e75b700a6b855744a5e7cc4602fffc86d3f777c31594d8255830ccddbfc86
GLB output SHA256: bdab2de2d9a5801bee0983e6fed3b9192e18b784742ba6c0d33b7590de7c0ca4

No Hunyuan-derived model, texture, or sprite output published in the public repository. Scripts only. No game repository changes. Respect license terms.
