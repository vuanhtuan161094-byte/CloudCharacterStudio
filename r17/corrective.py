"""Join material-split surfaces into one welded mesh with unchanged triangle/UV data.
Bind Blender native corrective smoothing at rest, preserve original as separate file."""
import bpy, numpy as np, sys,json
from pathlib import Path
out=Path(sys.argv[sys.argv.index('--')+1]);s=bpy.context.scene;rig=bpy.data.objects['CHIBI01_R17_Rigify'];D=np.load(out/'bind_input.npz');W=np.load(out/'weights.npz');obs=[bpy.data.objects[n] for n in D['sizes']];P=W['positions'];F=W['inv'][D['faces']];names=W['names'];Q=W['weights'];assert len(F)==180000
mats=[];UV=[];mi=[];smooth=[];norm=[]
for o in obs:
 me=o.data;mats.append(me.materials[0]);uv=np.empty(len(me.loops)*2,np.float32);me.uv_layers.active.data.foreach_get('uv',uv);UV.append(uv.reshape(-1,2));mi.extend([len(mats)-1]*len(me.polygons));smooth.extend([p.use_smooth for p in me.polygons]);a=np.empty(len(me.loops)*3,np.float32);me.corner_normals.foreach_get('vector',a);norm.append(a.reshape(-1,3))
U=np.concatenate(UV);N=np.concatenate(norm);assert len(U)==len(F)*3
act=rig.animation_data.action;rig.animation_data.action=None;rig.data.pose_position='REST';bpy.context.view_layer.update()
me=bpy.data.meshes.new('R17 unified original surface');me.from_pydata(P.tolist(),[],F.tolist());me.update();assert len(me.polygons)==len(F)
obj=bpy.data.objects.new('CHIBI01_R17_WeldedSurface',me);s.collection.objects.link(obj)
for m in mats:me.materials.append(m)
me.polygons.foreach_set('material_index',mi);me.polygons.foreach_set('use_smooth',smooth)
u=me.uv_layers.new(name='UVMap');u.data.foreach_set('uv',U.ravel());me.normals_split_custom_set(N.tolist());me.update()
for j,n in enumerate(names):
 v=Q[:,j];uniq=np.unique(v)
 if np.all(v==0):continue
 vg=obj.vertex_groups.new(name=str(n))
 for q in uniq:
  if q:vg.add(np.flatnonzero(v==q).tolist(),float(q)/256,'REPLACE')
# Restrict corrective smoothing to the transition surfaces. Rigid crown, face, boots are protected.
x,y,z=P.T;ax=np.abs(x)
def ramp(a,l,h):
 t=np.clip((a-l)/(h-l),0,1);return t*t*(3-2*t)
ent=1-Q.max(1)/256;w=np.clip(.25+1.7*ent,0,1)*(1-ramp(z,.15,.32))*(1-.85*ramp(-z,.83,.97))
q=np.rint(w*64).astype(np.int16);vg=obj.vertex_groups.new(name='Corrective transition mask')
for k in np.unique(q):
 if k:vg.add(np.flatnonzero(q==k).tolist(),float(k)/64,'REPLACE')
mod=obj.modifiers.new('R17 Rigify seam-safe armature','ARMATURE');mod.object=rig;mod.use_deform_preserve_volume=True;obj.parent=rig
cs=obj.modifiers.new('R17 native corrective deformation smooth','CORRECTIVE_SMOOTH');cs.factor=.65;cs.iterations=12;cs.smooth_type='LENGTH_WEIGHTED';cs.rest_source='BIND';cs.vertex_group=vg.name;cs.use_only_smooth=False;cs.use_pin_boundary=True
for o in obs:bpy.data.objects.remove(o,do_unlink=True)
bpy.ops.object.select_all(action='DESELECT');obj.select_set(True);bpy.context.view_layer.objects.active=obj
bpy.context.view_layer.update();bpy.ops.object.correctivesmooth_bind(modifier=cs.name);assert cs.is_bind
# Verify rest-pose evaluated positions, using Blender bound corrective coordinates.
dg=bpy.context.evaluated_depsgraph_get();ev=obj.evaluated_get(dg);em=ev.to_mesh();a=np.empty(len(em.vertices)*3,np.float32);em.vertices.foreach_get('co',a);ev.to_mesh_clear();rest_diff=np.linalg.norm(a.reshape(-1,3)-P,axis=1)
rig.data.pose_position='POSE';rig.animation_data.action=act;s.frame_set(1);bpy.context.view_layer.update()
rig['status']='R17_CORRECTIVE_PREVIEW_NOT_ACCEPTED';bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(out/'CHIBI01_R17_Rigify_Mocap_corrected.blend'))
(out/'corrective_receipt.json').write_text(json.dumps({'vertices':len(P),'triangles':len(F),'materials':len(mats),'uv_loops':len(U),'rest_max_delta':float(rest_diff.max()),'rest_mean_delta':float(rest_diff.mean()),'factor':cs.factor,'iterations':cs.iterations,'bound':cs.is_bind,'rest_geometry_edit':False,'native_corrective_modifier':True},indent=2));print('CORRECTIVE',len(P),len(F),rest_diff.max(),cs.is_bind)
