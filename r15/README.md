# R15 — native Blender rig and 2D animation prototype
Source R14 native blend SHA256 fc9e75b700a6b855744a5e7cc4602fffc86d3f777c31594d8255830ccddbfc86. Owner scope: keep model as render source, selective profile correction, simple rig and five actions, render sprites. No new concepts, paid compute, or extra ornament meshes.

Actual local Blender 4.3.2 Cycles CPU execution from verified portable Debian runtime. Six mesh objects, 180000 triangles, 89918 unique geometric positions; 1621 unique front head positions locally depth-smoothed, maximum displacement 0.003751 in 2-unit height; body below z=.16 unchanged in rest shape. UV/materials preserved. 19 bones total (18 deform plus root). Analytic seam-consistent region weights, at most four influences, sums exactly 1. Not physical part separation or game-standard anatomical retopology. Fused hair/cloth limit large movement. Five keyed actions Idle, Walk, Run, Attack, Cast; attack is unarmed, cast is gesture only. No weapon, FX, IK or finger rig. Motion in place, not exact foot locking.

Actual 320 native transparent PNGs at 192x192, five actions x eight directions x eight sampled frames. Five 1536x1536 sheets (columns frames, rows camera azimuth 000/045/090/135/180/225/270/315), fixed scale and approximate ground pivot (96,171). All PNGs valid with nonempty alpha and nonclipped bounds. Attack/Cast share rest endpoint; seven distinct frames in each direction. GIFs are assembled from real Blender frames. Art and deformation approval pending; no runtime integration. Fine render noise and profile AI artifacts remain.

Reproduce on authorized local copies:
blender -b /path/CHIBI01_R14_sprite.blend --python-exit-code 1 -P r15/build_rig.py -- /path/r15
blender -b /path/r15/CHIBI01_R15_rig.blend --python-exit-code 1 -P r15/render_sprites.py -- /path/r15/frames all
python r15/package.py /path/r15

R15 blend SHA256 59fbe38540a858fce1af803d8c1821e7edafad86b56596d4360cfdadf2174d34. Model, textures and sprites are not uploaded to public repo; scripts only. Respect Hunyuan licensing. No game repository changes.
