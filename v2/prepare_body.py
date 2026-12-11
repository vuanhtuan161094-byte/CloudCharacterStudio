"""Body-first proof: recover only the approved gray-suit donor, clean and retopo it.
No old full-costume mesh, face sculpt, new AI or art acceptance."""
import bpy,bmesh,numpy as np,sys,json,math
from pathlib import Path
out=Path(sys.argv[sys.argv.index('--')+1]);out.mkdir(parents=True,exist_ok=True)
obj=next(o for o in bpy.data.objects if o.name.startswith('Base | fresh REF03'))
# Remove all unrelated old character pieces. Work in neutral body geometry only.
for o in list(bpy.data.objects):
 if o!=obj:bpy.data.objects.remove(o,do_unlink=True)
bpy.ops.object.select_all(action='DESELECT');obj.select_set(True);bpy.context.view_layer.objects.active=obj
bm=bmesh.new();bm.from_mesh(obj.data)
# Largest connected component; seal the cut neck, eliminate stray reconstruction fragments.
seen=set();comps=[]
for v in bm.verts:
 if v in seen:continue
 st=[v];seen.add(v);c=[]
 while st:
  v=st.pop();c.append(v)
  for e in v.link_edges:
   w=e.other_vert(v)
   if w not in seen:seen.add(w);st.append(w)
 comps.append(c)
keep=set(max(comps,key=len));bmesh.ops.delete(bm,geom=[v for v in bm.verts if v not in keep],context='VERTS')
bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),dist=.0001,plane_co=(0,0,1.39),plane_no=(0,0,1),clear_outer=True)
bmesh.ops.holes_fill(bm,edges=[e for e in bm.edges if e.is_boundary],sides=0)
bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(obj.data);bm.free()
# Piecewise fit to the verified R17 skeleton. Body fit is provisional, not final proportions.
P=np.array([v.co[:] for v in obj.data.vertices],np.float64);x,y,z=P.T
zc=np.interp(z,[0,.12,.50,.82,.98,1.095,1.28,1.39],[-1,-.902,-.625,-.34,-.18,-.064,.095,.25])
# lower leg centers align with ankle/knee; upper arm with shoulder/wrist.
xl=np.interp(z,[0,.15,.50,.82,1.05,1.28,1.39],[.61,.61,.70,.78,.85,.92,.9])
# y shift aligns center to skeleton without losing body silhouette.
yoff=np.interp(z,[0,.15,.50,.82,1.095,1.28,1.39],[.061,.061,.005,.06,.04,.015,.0])
P=np.column_stack((x*xl,(y*.82+yoff),zc));obj.data.vertices.foreach_set('co',P.astype(np.float32).ravel());obj.data.update()
# Clean continuous surface, then all-quad-dominant retopology with native Blender Quadriflow.
obj.data.remesh_voxel_size=.007;obj.data.use_remesh_preserve_volume=True
bpy.ops.object.voxel_remesh()
mod=obj.modifiers.new('Body cleanup','SMOOTH');mod.factor=.65;mod.iterations=8;bpy.ops.object.modifier_apply(modifier=mod.name)
pre=len(obj.data.polygons)
bpy.ops.object.quadriflow_remesh(use_mesh_symmetry=True,use_preserve_sharp=False,use_preserve_boundary=False,target_faces=7000,seed=17)
if len(obj.data.polygons)<1000:raise RuntimeError('Body remesh failed')
mod=obj.modifiers.new('Retopo surface relaxation','SMOOTH');mod.factor=.3;mod.iterations=2;bpy.ops.object.modifier_apply(modifier=mod.name)
for p in obj.data.polygons:p.use_smooth=True
obj.name='V2_Body_Suit';obj.data.name='V2 body | quad retopology proof';obj.data.materials.clear()
mat=bpy.data.materials.new('V2 neutral training suit');mat.use_nodes=True;bs=mat.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(.32,.30,.38,1);bs.inputs['Roughness'].default_value=.72;obj.data.materials.append(mat)
bm=bmesh.new();bm.from_mesh(obj.data);res={'source':'REF03 independent TripoSR donor R06.1, not full costume','pre_quad_faces':pre,'vertices':len(obj.data.vertices),'faces':len(obj.data.polygons),'quads':sum(len(p.vertices)==4 for p in obj.data.polygons),'boundary_edges':sum(e.is_boundary for e in bm.edges),'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges),'bounds':[list(min(v.co[k] for v in obj.data.vertices) for k in range(3)),list(max(v.co[k] for v in obj.data.vertices) for k in range(3))],'status':'BODY_FIT_PROTOTYPE_NOT_ACCEPTED'};bm.free();(out/'body_receipt.json').write_text(json.dumps(res,indent=2));print('BODY_RESULT',res,flush=True)
bpy.ops.wm.save_as_mainfile(filepath=str(out/'V2_body_quad.blend'))
