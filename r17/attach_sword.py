"""Attach existing R06 standalone weapon as a temporary rigid preview prop. No finger grip rig."""
import bpy,sys,json,math
from pathlib import Path
from mathutils import Vector,Matrix
out=Path(sys.argv[sys.argv.index('--')+1]);r=bpy.data.objects['CHIBI01_R17_Rigify'];s=bpy.context.scene
r.animation_data.action=None
for b in r.pose.bones:
 if b.custom_shape is not None or b.name.startswith('SEC-'):b.matrix_basis.identity()
s.frame_set(1);bpy.context.view_layer.update()
old=set(bpy.data.objects);bpy.ops.import_scene.gltf(filepath=str(out/'sword_preview_source.glb'));objects=[o for o in bpy.data.objects if o not in old];parts=[o for o in objects if o.type=='MESH'];assert parts
# The existing sword was authored with its grip centered at (0,0,0) and blade along -Z.
# Preserve all original sword mesh geometry; parent to a single rigid grip reference.
col=bpy.data.collections.new('R17 Sword preview prop');s.collection.children.link(col)
anchor=bpy.data.objects.new('Sword Grip - preview only',None);col.objects.link(anchor);anchor.empty_display_type='PLAIN_AXES';anchor.empty_display_size=.06
for o in parts:
 mw=o.matrix_world.copy()
 for c in list(o.users_collection):c.objects.unlink(o)
 col.objects.link(o);o.parent=anchor;o.matrix_world=mw
for o in objects:
 if o not in parts:bpy.data.objects.remove(o,do_unlink=True)
# Parent attachment uses rest bone (not the posed frame) to make local grip coordinate consistent.
bone=r.data.bones['DEF-hand.R'];rest=bone.matrix_local.copy();length=bone.length
# Sword points in local -Z at a slight inward angle; grip rests across palm.
# Align -Z to the local -X direction of the hand, away from the palm; use the grip midpoint.
local_rot=Vector((0,0,-1)).rotation_difference(Vector((-.92,.22,.31)).normalized()).to_matrix().to_4x4();local_rot.translation=Vector((0,length*.62,0));local_rot=local_rot@Matrix.Scale(.72,4)
# Use a bone child-of constraint rather than per-frame translation keys; inverse compensates rest world transform.
anchor.matrix_world=rest@local_rot
con=anchor.constraints.new('CHILD_OF');con.name='Rigid weapon grip follows right hand';con.target=r;con.subtarget='DEF-hand.R';con.inverse_matrix=(r.matrix_world@rest).inverted()
for o in parts:o['preview_prop']=True
r.animation_data.action=bpy.data.actions['R17_Walk_CMU_02_01'];s.frame_start=1;s.frame_end=36;s.frame_set(1)
for o in parts:o.hide_render=True;o.hide_set(True)
anchor.hide_set(True)
bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(out/'CHIBI01_R17_Rigify_Mocap.blend'))
receipt=json.loads((out/'motion_receipt.json').read_text());receipt['sword_prop']=True;receipt['sword_prop_note']='Reused independent R06 sword; attached rigidly to DEF-hand.R; no finger gripping. Hidden by default; preview script unhides only for Sword.';(out/'motion_receipt.json').write_text(json.dumps(receipt,indent=2))
print('SWORD PREVIEW',len(parts), 'bone length',length)
