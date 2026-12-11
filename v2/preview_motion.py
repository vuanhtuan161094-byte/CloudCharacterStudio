"""Small native Blender motion proof, not sprite production."""
import bpy,math,sys
from pathlib import Path
from mathutils import Vector
p=Path(sys.argv[sys.argv.index('--')+1]);s=bpy.context.scene;r=bpy.data.objects['CHIBI01_R17_Rigify'];cam=s.camera
s.render.resolution_x=s.render.resolution_y=320;s.render.resolution_percentage=100;s.cycles.samples=8;s.cycles.use_denoising=False;s.render.threads_mode='FIXED';s.render.threads=4;s.render.film_transparent=True;s.render.image_settings.color_mode='RGBA';s.render.use_persistent_data=True;s.view_settings.view_transform='Standard';s.view_settings.look='None';s.view_settings.exposure=.35
for o in s.objects:
 if o.type=='LIGHT':o.data.energy*=1.85
if s.world and s.world.use_nodes:s.world.node_tree.nodes.get('Background').inputs[1].default_value=.8
weapon=bpy.data.collections.get('R17 Sword preview prop');r.data.pose_position='POSE';cam.data.ortho_scale=2.5
for name,clip in [('Walk','02_01'),('Run','02_03'),('Sword','02_08')]:
 a=bpy.data.actions['R17_'+name+'_CMU_'+clip];r.animation_data.action=a
 n=int(a.frame_range[1]);q=p/'motion_preview'/name;q.mkdir(parents=True,exist_ok=True)
 for o in weapon.objects:o.hide_render=name!='Sword'
 for i,fr in enumerate(range(1,n+1,2)):
  s.frame_set(fr);bpy.context.view_layer.update();root=r.pose.bones['torso'].head-r.pose.bones['torso'].bone.head_local;center=Vector((root.x,root.y,-.08));deg=315 if name=='Sword' else 300;t=math.radians(deg);e=math.radians(8);cam.location=center+Vector((5.4*math.sin(t)*math.cos(e),-5.4*math.cos(t)*math.cos(e),5.4*math.sin(e)));cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler();s.render.filepath=str(q/f'{i:03}.png');bpy.ops.render.render(write_still=True)
