import json,sys,struct
from pathlib import Path
out=Path(sys.argv[1]); d=json.loads((out/'manifest.json').read_text())
assert d['status']=='RENDERED_NOT_VISUALLY_ACCEPTED'
assert d['triangles_total']>0 and d['mesh_objects']
assert d['visual_acceptance']=='PENDING_HUMAN_REVIEW'
assert d['is_character']==(d['mode']=='character')
assert len(d['images'])==(12 if d['is_character'] else 4)
for n in d['images']:
    with (out/n).open('rb') as h: header=h.read(24)
    assert header[:8]==b'\x89PNG\r\n\x1a\n' and min(struct.unpack('>II',header[16:24]))>=384,n
assert (out/'studio_review.blend').read_bytes()[:7]==b'BLENDER'
assert (out/'normalized_unrigged.glb').read_bytes()[:4]==b'glTF'
print('Technical output checks passed; visual quality NOT accepted.')
