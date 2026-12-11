# V2.04 — Hybrid 2.5D review pilot
Owner selected sprites for map/combat and high-resolution Blender renders for character view. Retain V2.03 body, rig, existing art and three motion-capture actions; no further anatomy, skinning or costume changes. Native Blender 4.3.2 / Cycles CPU, source SHA256 81c41e2cf714611c90297b5b3b4649b14f7154a91ec46e90dd1bb45e4fbd9d53.

## Actual output
- Eight static directional PNGs (256x256 RGBA), orthographic 35.2643897 degree elevation, scale 2.8, fixed projected ground pivot.
- Three existing CMU action excerpts at azimuth 315: 18 Walk, 17 Run, 19 Sword frames, sampled from 24 fps at 12 fps. Source root translation recorded separately in projected pixel coordinates. Not seamless loop approval, no eight-direction animated production atlas.
- Two 1024x1024 transparent static character views, azimuth 000 and 315, elevation 8 degrees. Exactly the same V2.03 model, not new concept images.
- 64 native PNGs verified nonempty alpha and nonclipped bounds; self-contained offline HTML reviewer, GIF assembled from real render frames, review assets ZIP and native Blender copy. Browser test via Chromium set_content verified map/combat/portrait, direction switch, walk playback, 192px resize and zero JS errors. File URL blocked by the execution environment's browser administrator policy; content test succeeded, not an end-user Windows test.

## Decisions and limitations
35.264 degree camera is a pilot assumption, not confirmed existing game camera. Selectable 96/128/192/256px display sizes refer to whole sprite canvas, not character height. Browser tiled background is illustrative only. Combat root displacement compressed by factor .35 for preview; no combat gameplay/VFX. Model still has visible shoulder gaps, face paint artifacts and incomplete costume geometry, especially on enlarged character views. V2.03 collision and artistic acceptance remain incomplete. No production assets approved, no game repo changes, no paid compute.

## Local reproduction
With authorized local V2.03 source, copy render_hybrid.py, preview_template.html, package_preview.py and browser_test.py into OUTPUT. Run:
blender -b CHIBI01_V203_Premium_Foundation.blend --python-exit-code 1 -P OUTPUT/render_hybrid.py -- OUTPUT all
The packaging script expects the two optional visual contact sheets (V204_directions.jpg, V204_motion_contact.jpg) prepared from the native PNGs; omit those two filenames from the ZIP list if not making them. Run python OUTPUT/package_preview.py. Browser test uses Playwright and /usr/bin/chromium. Native renders and Hunyuan-derived models/textures/sprites are NOT committed to public repo. Respect source licensing. No game integration.
