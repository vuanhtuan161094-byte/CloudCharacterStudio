"""Render Body First proof in native Blender and measure motion deformation."""
import bpy,sys,math,json,numpy as np
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
out=Path(sys.argv[sys.argv.index('--')+1]);s=bpy.context.scene;r=bpy.data.objects['CHIBI01_R17_Rigify'];body=bpy.data.objects['V2_Body_Suit'];head=bpy.data.objects['V2_Head_PROXY_not_art'];sleeves=[bpy.data.objects['V2_Sleeve_'+k] for k in ['L','R']];cam=s.camera
s.render.resolution_x=s.render.resolution_y=512;s.cycles.samples=12;s.render.film_transparent=True;s.render.image_settings.color_mode='RGBA';s.render.use_persistent_data=True
s.render.threads_mode='FIXED';s.render.threads=4;s.cycles.use_denoising=False
s.view_settings.view_transform='Standard';s.view_settings.look='None';s.view_settings.exposure=.35
for o in s.objects:
 if o.type=='LIGHT':o.data.energy*=1.85
if s.world and s.world.use_nodes:s.world.node_tree.nodes.get('Background').inputs[1].default_value=.8
outp=out/'review';outp.mkdir(exist_ok=True)
weapon=bpy.data.collections.get('R17 Sword preview prop')
if weapon:
 for o in weapon.objects:o.hide_render=True

def camera(deg,center=Vector((0,0,-.08)),scale=2.25,elev=5):
 a=math.radians(deg);e=math.radians(elev);cam.data.ortho_scale=scale;cam.location=center+Vector((5.4*math.sin(a)*math.cos(e),-5.4*math.cos(a)*math.cos(e),5.4*math.sin(e)));cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
def render(name,deg,center=Vector((0,0,-.08)),scale=2.25):
 camera(deg,center,scale);s.render.filepath=str(outp/(name+'.png'));bpy.ops.render.render(write_still=True);print('RENDER',name,flush=True)
def arr(o,eval=False):
 if eval:
  e=o.evaluated_get(bpy.context.evaluated_depsgraph_get());me=e.to_mesh()
 else:me=o.data
 a=np.empty(len(me.vertices)*3,np.float32);me.vertices.foreach_get('co',a);a=a.reshape(-1,3)
 if eval:e.to_mesh_clear()
 return a
act=r.animation_data.action;r.animation_data.action=None;r.data.pose_position='REST';s.frame_set(1);bpy.context.view_layer.update()
for o in sleeves:o.hide_render=True
render('body_000',0);render('body_090',90)
for o in sleeves:o.hide_render=False
render('sleeves_000',0);render('sleeves_315',315);render('sleeves_090',90)
body.hide_render=True;head.hide_render=True;sleeves[1].hide_render=True
render('sleeve_detail',315,Vector((.33,-.03,-.04)),.62)
body.hide_render=False;head.hide_render=False;sleeves[1].hide_render=False
# Compare evaluated body edges (body-only, no topology-changing modifiers), including long edges.
E=np.array([e.vertices[:] for e in body.data.edges]);P=arr(body);l0=np.linalg.norm(P[E[:,0]]-P[E[:,1]],axis=1);valid=l0>.004
r.data.pose_position='POSE';motion={}
for name,clip in [('Walk','02_01'),('Run','02_03'),('Sword','02_08')]:
 action=bpy.data.actions['R17_'+name+'_CMU_'+clip];r.animation_data.action=action;n=int(action.frame_range[1]);stats=[]
 if weapon:
  for o in weapon.objects:o.hide_render=name!='Sword'
 for fr in range(1,n+1):
  s.frame_set(fr);bpy.context.view_layer.update();v=arr(body,True);ratio=np.linalg.norm(v[E[:,0]]-v[E[:,1]],axis=1)[valid]/l0[valid]
  # Measure actual intersections of evaluated sleeve surfaces with body; count pairs, not area.
  dg=bpy.context.evaluated_depsgraph_get();bt=BVHTree.FromObject(body,dg);over=[]
  for o in sleeves:
   st=BVHTree.FromObject(o,dg);pairs=bt.overlap(st);over.append(len(pairs))
  stats.append({'frame':fr,'p99_edge_ratio':float(np.percentile(ratio,99)),'edges_over_2x_pct':float(np.mean(ratio>2)*100),'sleeve_body_overlap_pairs':over,'min_body_z':float(v[:,2].min())})
  if fr in [1,n//2,n]:
   root=r.pose.bones['torso'].head-r.pose.bones['torso'].bone.head_local;center=Vector((root.x,root.y,-.08));render(name+'_'+str(fr).zfill(3),315 if name=='Sword' else 300,center,2.5)
 motion[name]={'frames':n,'worst_p99':max(x['p99_edge_ratio'] for x in stats),'worst_over_2x_pct':max(x['edges_over_2x_pct'] for x in stats),'worst_overlap_pairs':max(sum(x['sleeve_body_overlap_pairs']) for x in stats),'frames_with_overlap':sum(any(x['sleeve_body_overlap_pairs']) for x in stats),'min_body_z':min(x['min_body_z'] for x in stats),'samples':stats}
 print('AUDIT',name,{k:v for k,v in motion[name].items() if k!='samples'},flush=True)
(out/'motion_audit.json').write_text(json.dumps(motion,indent=2))
