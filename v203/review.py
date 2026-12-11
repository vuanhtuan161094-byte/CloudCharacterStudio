import bpy,sys,math,json,numpy as np
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
out=Path(sys.argv[sys.argv.index('--')+1]);mode=sys.argv[-1];s=bpy.context.scene;r=bpy.data.objects['CHIBI01_R17_Rigify'];body=bpy.data.objects['V2_Body_Suit'];cam=s.camera;wp=bpy.data.collections.get('R17 Sword preview prop');P=out/'review';P.mkdir(exist_ok=True)
s.render.resolution_x=s.render.resolution_y=512 if mode=='static' else 320;s.render.resolution_percentage=100;s.cycles.samples=12 if mode=='static' else 6;s.render.film_transparent=True;s.render.image_settings.color_mode='RGBA';s.render.use_persistent_data=True;s.render.threads_mode='FIXED';s.render.threads=4;s.cycles.use_denoising=False;s.view_settings.view_transform='Standard';s.view_settings.look='None';s.view_settings.exposure=0.0
for o in s.objects:
 if o.type=='LIGHT':o.data.energy*=1.20
if s.world and s.world.use_nodes:s.world.node_tree.nodes.get('Background').inputs[1].default_value=.65
def camera(deg,center,scale,elev=6):
 a=math.radians(deg);e=math.radians(elev);cam.data.ortho_scale=scale;cam.location=center+Vector((5.4*math.sin(a)*math.cos(e),-5.4*math.cos(a)*math.cos(e),5.4*math.sin(e)));cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
def render(path,deg,center=Vector((0,0,0)),scale=2.38):
 camera(deg,center,scale);path.parent.mkdir(exist_ok=True,parents=True);s.render.filepath=str(path);bpy.ops.render.render(write_still=True);print('RENDER',path.name,flush=True)
for o in wp.objects:o.hide_render=True
if mode=='static':
 r.animation_data.action=None;r.data.pose_position='REST';s.frame_set(1);bpy.context.view_layer.update()
 for deg in [0,315,90,180,270]:render(P/f'fit_{deg:03}.png',deg)
 for deg in [0,90,270]:render(P/f'head_{deg:03}.png',deg,Vector((0,0,.54)),1.02)
else:
 r.data.pose_position='POSE'
 for name,clip in [('Walk','02_01'),('Run','02_03'),('Sword','02_08')]:
  action=bpy.data.actions.get('V203_'+name+'_CMU_'+clip) or bpy.data.actions['V202_'+name+'_CMU_'+clip];r.animation_data.action=action;n=int(action.frame_range[1])
  for o in wp.objects:o.hide_render=name!='Sword'
  for fr in (range(1,n+1,3) if mode=='motion' else [1,n//2,n]):
   s.frame_set(fr);bpy.context.view_layer.update();root=r.pose.bones['torso'].head-r.pose.bones['torso'].bone.head_local;center=Vector((root.x,root.y,0.0));render(out/'motion'/name/f'{fr:03}.png',315 if name=='Sword' else 300,center,2.60)
