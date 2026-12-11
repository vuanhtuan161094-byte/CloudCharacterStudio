"""Actual Blender motion review, track root in camera, not production sprite batch."""
import bpy, sys, math, json, time
from pathlib import Path
from mathutils import Vector
args=sys.argv[sys.argv.index('--')+1:];out=Path(args[0]);mode=args[1] if len(args)>1 else 'test';s=bpy.context.scene;rig=bpy.data.objects['CHIBI01_R17_Rigify'];data=json.loads((out/'motion_receipt.json').read_text());cam=s.camera
s.render.resolution_x=384 if mode=='test' else 320;s.render.resolution_y=s.render.resolution_x;s.render.resolution_percentage=100;s.cycles.samples=8 if mode=='test' else 6;s.cycles.use_denoising=False;s.render.use_persistent_data=True;s.render.threads_mode='FIXED';s.render.threads=4;s.cycles.max_bounces=3;s.cycles.diffuse_bounces=1;s.cycles.glossy_bounces=1;s.cycles.transparent_max_bounces=2;s.render.film_transparent=True;s.render.image_settings.color_mode='RGBA';cam.data.ortho_scale=2.65
for name,info in data['actions'].items():
 rig.animation_data.action=bpy.data.actions[info['action']];n=info['frames'];
 for o in bpy.data.collections.get('R17 Sword preview prop',[]).objects if bpy.data.collections.get('R17 Sword preview prop') else []:
  o.hide_render=(name!='Sword');o.hide_set(name!='Sword')
 frames=sorted(set([1,round(n*.25),round(n*.5),round(n*.75),n])) if mode=='test' else range(1,n+1)
 for fr in frames:
  s.frame_set(fr);bpy.context.view_layer.update();rp=rig.pose.bones['torso'].head;ref=rig.pose.bones['torso'].bone.head_local;dx=rp.x-ref.x;dy=rp.y-ref.y
  deg=315 if name=='Sword' else 300
  a=math.radians(deg);e=math.radians(9);center=Vector((dx,dy,.0));cam.location=center+Vector((5.4*math.sin(a)*math.cos(e),-5.4*math.cos(a)*math.cos(e),5.4*math.sin(e)));cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
  p=out/('corrected_test' if mode=='test' else 'corrected_frames')/name;p.mkdir(parents=True,exist_ok=True);s.render.filepath=str(p/f'{fr:03}.png');tt=time.monotonic();bpy.ops.render.render(write_still=True);print('R17_RENDER',name,fr,round(time.monotonic()-tt,2),flush=True)
