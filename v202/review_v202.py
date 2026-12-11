"""Native Blender actual motion, material and collision review for V2.02."""
import bpy,sys,math,json,numpy as np
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
out=Path(sys.argv[sys.argv.index('--')+1]);mode=sys.argv[-1] if len(sys.argv)>sys.argv.index('--')+2 else 'review';s=bpy.context.scene;r=bpy.data.objects['CHIBI01_R17_Rigify'];body=bpy.data.objects['V2_Body_Suit'];head=bpy.data.objects['V2_Head_PROXY_not_art'];gar=[bpy.data.objects[n] for n in ['V202_Sleeve_L','V202_Sleeve_R','V202_Corset']];cam=s.camera;wp=bpy.data.collections.get('R17 Sword preview prop');P=out/'review';P.mkdir(exist_ok=True)
s.render.resolution_x=s.render.resolution_y=512 if mode=='review' else 320;s.render.resolution_percentage=100;s.cycles.samples=12 if mode=='review' else 6;s.render.film_transparent=True;s.render.image_settings.color_mode='RGBA';s.render.use_persistent_data=True;s.render.threads_mode='FIXED';s.render.threads=4;s.cycles.use_denoising=False;s.view_settings.view_transform='Standard';s.view_settings.look='None';s.view_settings.exposure=.35
for o in s.objects:
 if o.type=='LIGHT':o.data.energy*=1.85
if s.world and s.world.use_nodes:s.world.node_tree.nodes.get('Background').inputs[1].default_value=.8

def camera(deg,center=Vector((0,0,-.08)),scale=2.25,elev=5):
 a=math.radians(deg);e=math.radians(elev);cam.data.ortho_scale=scale;cam.location=center+Vector((5.4*math.sin(a)*math.cos(e),-5.4*math.cos(a)*math.cos(e),5.4*math.sin(e)));cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()

def render(path,deg,center=Vector((0,0,-.08)),scale=2.25):
 camera(deg,center,scale);path.parent.mkdir(exist_ok=True,parents=True);s.render.filepath=str(path);bpy.ops.render.render(write_still=True);print('RENDER',path.name,flush=True)

def verts(o,ev=False):
 if ev:e=o.evaluated_get(bpy.context.evaluated_depsgraph_get());me=e.to_mesh()
 else:me=o.data
 a=np.empty(len(me.vertices)*3,np.float32);me.vertices.foreach_get('co',a);a=a.reshape(-1,3)
 if ev:e.to_mesh_clear()
 return a
for o in wp.objects:o.hide_render=True
if mode=='review':
 r.animation_data.action=None;r.data.pose_position='REST';s.frame_set(1);bpy.context.view_layer.update()
 for deg in [0,315,90,180]:render(P/f'fit_{deg:03}.png',deg,Vector((0,0,-.05)),2.25)
 body.hide_render=True;head.hide_render=True;gar[1].hide_render=True;gar[2].hide_render=True;render(P/'sleeve_detail.png',315,Vector((.33,-.03,-.04)),.63)
 gar[0].hide_render=True;gar[2].hide_render=False;render(P/'corset_detail.png',0,Vector((0,0,-.12)),.65);render(P/'corset_back.png',180,Vector((0,0,-.12)),.65)
 for o in gar:o.hide_render=False
 body.hide_render=False;head.hide_render=False
r.data.pose_position='POSE';E=np.array([e.vertices[:] for e in body.data.edges]);base=verts(body);l0=np.linalg.norm(base[E[:,0]]-base[E[:,1]],axis=1);valid=l0>.004;results={}
for name,clip in [('Walk','02_01'),('Run','02_03'),('Sword','02_08')]:
 action=bpy.data.actions['V202_'+name+'_CMU_'+clip];r.animation_data.action=action;n=int(action.frame_range[1]);stats=[]
 for o in wp.objects:o.hide_render=name!='Sword'
 for fr in range(1,n+1) if mode in ('review','audit') else range(1,n+1,2):
  s.frame_set(fr);bpy.context.view_layer.update();v=verts(body,True);root=r.pose.bones['torso'].head-r.pose.bones['torso'].bone.head_local;center=Vector((root.x,root.y,-.08))
  if mode in ('review','audit'):
   dg=bpy.context.evaluated_depsgraph_get();bt=BVHTree.FromObject(body,dg);trees=[BVHTree.FromObject(o,dg) for o in gar];pairs=[len(bt.overlap(t)) for t in trees];ratio=np.linalg.norm(v[E[:,0]]-v[E[:,1]],axis=1)[valid]/l0[valid];cross=[len(trees[0].overlap(trees[2])),len(trees[1].overlap(trees[2])),len(trees[0].overlap(trees[1]))]
   stats.append({'frame':fr,'body_overlap_pairs':pairs,'garment_cross_pairs':cross,'body_p99':float(np.percentile(ratio,99)),'body_edges_over_2x_pct':float(np.mean(ratio>2)*100),'min_body_z':float(v[:,2].min())})
   if mode=='review' and fr in [1,n//2,n,25] and (fr!=25 or name=='Sword'):render(P/f'{name}_{fr:03}.png',315 if name=='Sword' else 300,center,2.5)
  else:render(out/'motion_preview'/name/f'{fr:03}.png',315 if name=='Sword' else 300,center,2.5)
 if mode in ('review','audit'):
  results[name]={'frames':n,'worst_sleeve_body_overlap_pairs':max(sum(k['body_overlap_pairs'][:2]) for k in stats),'worst_corset_body_overlap_pairs':max(k['body_overlap_pairs'][2] for k in stats),'frames_with_sleeve_overlap':sum(any(k['body_overlap_pairs'][:2]) for k in stats),'frames_with_corset_overlap':sum(k['body_overlap_pairs'][2]>0 for k in stats),'worst_garment_cross_pairs':max(sum(k['garment_cross_pairs']) for k in stats),'worst_body_p99':max(k['body_p99'] for k in stats),'worst_body_edges_over_2x_pct':max(k['body_edges_over_2x_pct'] for k in stats),'min_body_z':min(k['min_body_z'] for k in stats),'samples':stats};print('AUDIT',name,{k:v for k,v in results[name].items() if k!='samples'},flush=True)
if mode in ('review','audit'):(out/'motion_garment_audit.json').write_text(json.dumps(results,indent=2))
