"""Native Blender CHIBI-01 Hybrid 2.5D pilot; unchanged V203 model/rig/actions."""
import bpy, sys, math, json, hashlib
from pathlib import Path
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
args=sys.argv[sys.argv.index('--')+1:]; out=Path(args[0]).resolve(); mode=args[1] if len(args)>1 else 'all';out.mkdir(parents=True,exist_ok=True)
s=bpy.context.scene; rig=bpy.data.objects['CHIBI01_R17_Rigify'];cam=s.camera;wp=bpy.data.collections['R17 Sword preview prop'];source=Path(bpy.data.filepath)
s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.use_denoising=False;s.cycles.max_bounces=3;s.cycles.diffuse_bounces=1;s.cycles.glossy_bounces=1;s.render.use_persistent_data=True;s.render.threads_mode='FIXED';s.render.threads=4
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGBA';s.render.film_transparent=True;s.render.resolution_percentage=100
s.view_settings.view_transform='Standard';s.view_settings.look='None';s.view_settings.exposure=0
for o in s.objects:
 if o.type=='LIGHT':o.data.energy*=1.12
if s.world and s.world.use_nodes:s.world.node_tree.nodes.get('Background').inputs[1].default_value=.65
ELEV=math.degrees(math.atan(1/math.sqrt(2))); AZ=315; SCALE=2.80; SIZE=256
records={}; source_actions={'Walk':'V203_Walk_CMU_02_01','Run':'V203_Run_CMU_02_03','Sword':'V203_Sword_CMU_02_08'}
def weapon(visible):
 for o in wp.objects:o.hide_render=not visible

def camera(deg,elev,center,scale,size):
 a,e=math.radians(deg),math.radians(elev);cam.data.type='ORTHO';cam.data.ortho_scale=scale;cam.location=center+Vector((5.4*math.sin(a)*math.cos(e),-5.4*math.cos(a)*math.cos(e),5.4*math.sin(e)));cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler();s.render.resolution_x=s.render.resolution_y=size;bpy.context.view_layer.update()
def draw(path,deg,elev,center,scale,size,samples):
 path.parent.mkdir(exist_ok=True,parents=True);camera(deg,elev,center,scale,size);s.cycles.samples=samples;s.render.filepath=str(path);bpy.ops.render.render(write_still=True);print('V204_RENDER',path.relative_to(out),flush=True)
def ground_pivot(xy):
 p=world_to_camera_view(s,cam,Vector((xy[0],xy[1],-1.0)));return [round(float(p.x*SIZE),4),round(float((1-p.y)*SIZE),4)]
def projected_offset(xy,first):
 p=cam.matrix_world.to_quaternion().inverted()@Vector((xy[0]-first[0],xy[1]-first[1],0));return [round(p.x*SIZE/SCALE,4),round(-p.y*SIZE/SCALE,4)]
if mode in ('all','static'):
 rig.animation_data.action=None;rig.data.pose_position='REST';weapon(False);s.frame_set(1);bpy.context.view_layer.update()
 for az in range(0,360,45):
  draw(out/'directions'/f'{az:03}.png',az,ELEV,Vector((0,0,0)),SCALE,SIZE,8)
  records[str(az)]={'path':f'directions/{az:03}.png','pivot':ground_pivot((0,0))}
 for az in [0,315]:draw(out/'portrait'/f'{az:03}.png',az,8,Vector((0,0,0)),2.32,1024,24)
 (out/'static.json').write_text(json.dumps({'directions':records,'elevation_deg':ELEV,'size':SIZE,'orthographic_scale':SCALE,'portrait_size':1024,'portrait_elevation_deg':8},indent=2))
if mode in ('all','motion'):
 rig.data.pose_position='POSE';actions={}
 for name,action_name in source_actions.items():
  act=bpy.data.actions[action_name];rig.animation_data.action=act;weapon(name=='Sword');n=int(act.frame_range[1]);frames=list(range(1,n+1,2));first=None;items=[]
  for j,f in enumerate(frames):
   s.frame_set(f);bpy.context.view_layer.update();root=rig.pose.bones['torso'].head-rig.pose.bones['torso'].bone.head_local;xy=(float(root.x),float(root.y));first=xy if first is None else first
   path=out/'motion'/name/f'{j:03}.png';draw(path,AZ,ELEV,Vector((xy[0],xy[1],0)),SCALE,SIZE,6)
   items.append({'path':str(path.relative_to(out)),'source_frame':f,'pivot':ground_pivot(xy),'root_offset_px':projected_offset(xy,first)})
  actions[name]={'source_action':action_name,'fps':12,'source_fps':24,'loop_approved':False,'azimuth':AZ,'frames':items}
 (out/'motion.json').write_text(json.dumps(actions,indent=2))
if mode in ('all','motion'):
 weapon(False);rig.data.pose_position='REST';rig.animation_data.action=None;s.frame_set(1);camera(AZ,ELEV,Vector((0,0,0)),SCALE,SIZE);bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(out/'CHIBI01_V204_Hybrid_Source.blend'))
 (out/'source.json').write_text(json.dumps({'source':source.name,'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'blender':bpy.app.version_string,'scope':'native render presentation only; no mesh, weights or action edits','elevation_deg':ELEV,'sprite_size':SIZE,'camera_azimuth_motion':AZ,'source_actions':source_actions},indent=2))
