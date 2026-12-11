"""Construct independent curved garment pieces from actual REF06B contour meshes.
Each is a thin 3D surface with UV, lining and rig weights; not a full sewn simulation."""
import bpy,numpy as np,math,json,sys
from pathlib import Path
from mathutils import Vector
out=Path(sys.argv[sys.argv.index('--')+1]);s=bpy.context.scene;r=bpy.data.objects['CHIBI01_R17_Rigify'];body=bpy.data.objects['V2_Body_Suit'];a=r.animation_data.action
r.animation_data.action=None;r.data.pose_position='REST';s.frame_set(1);bpy.context.view_layer.update()
for o in list(bpy.data.objects):
 if o.name.startswith('V203_Skirt_'):bpy.data.objects.remove(o,do_unlink=True)
col=bpy.data.collections.new('V203 | REF06B fitted fabric patterns');s.collection.children.link(col)
clearance=bpy.data.node_groups.get('V202 | garment against evaluated body')
lining=bpy.data.materials.new('V203 | inner satin');lining.use_nodes=True;bs=lining.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(.17,.065,.32,1);bs.inputs['Roughness'].default_value=.70

def ss(x,a,b):q=max(0,min(1,(x-a)/(b-a)));return q*q*(3-2*q)
def mat(name):
 m=bpy.data.materials.new('V203 | REF06B '+name);m.use_nodes=True;n=m.node_tree.nodes.new('ShaderNodeTexImage');n.image=bpy.data.images.load(str(out/f'panel_{name}.png'),check_existing=True);n.extension='EXTEND';b=m.node_tree.nodes.get('Principled BSDF');m.node_tree.links.new(n.outputs['Color'],b.inputs['Base Color']);m.node_tree.links.new(n.outputs['Color'],b.inputs['Emission Color']);b.inputs['Emission Strength'].default_value=.16;b.inputs['Roughness'].default_value=.64;b.inputs['Specular IOR Level'].default_value=.18;return m
patterns={}
for name in ['outer_left','outer_right','front_left','front_right','rear']:
 d=np.load(out/f'panel_{name}.npz');uv=d['uv'];F=d['faces'];u,v=uv.T
 if name.startswith('outer'):
  side=-1 if name.endswith('left') else 1;q=1-u if side<0 else u
  # Width of the curling edge is preserved, while its attachment is at the hip.
  X=side*(.119+.43*q+.012*np.sin(math.pi*v));Y=.035+.135*q+.105*v+.045*np.sin(math.pi*q)*np.sin(math.pi*v);Z=-.28-.53*v-.19*q**1.35
 elif name.startswith('front'):
  side=-1 if name.endswith('left') else 1;q=1-u if side<0 else u
  X=side*(.027+.205*q+.015*v);Y=-.146-.047*v+.032*q+.018*np.sin(3*math.pi*q)*np.sin(math.pi*v);Z=-.286-.625*v
 else:
  X=(u-.5)*.82;Y=.128+.145*v+.055*(1-np.abs(2*u-1))+.028*np.sin(4*math.pi*u)*np.sin(math.pi*v);Z=-.286-.637*v
 V=np.column_stack([X,Y,Z]);me=bpy.data.meshes.new('V203 pattern '+name);me.from_pydata(V.tolist(),[],F.tolist());me.update();o=bpy.data.objects.new('V203_Pattern_'+name,me);col.objects.link(o);me.materials.append(mat(name));me.materials.append(lining)
 layer=me.uv_layers.new(name='Actual isolated art UV')
 for p in me.polygons:
  p.use_smooth=True
  for l in p.loop_indices:
   ii=me.loops[l].vertex_index;layer.data[l].uv=(float(uv[ii,0]),float(1-uv[ii,1]))
 # Orient the garment exterior to the desired front/side/back. Normals consistent across triangles.
 import bmesh
 bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));avg=sum((f.normal*f.calc_area() for f in bm.faces),Vector())
 aim=Vector((0,1,0)) if name=='rear' else Vector((0,-1,0))
 if avg.dot(aim)<0:bmesh.ops.reverse_faces(bm,faces=list(bm.faces))
 bm.to_mesh(me);bm.free();me.update()
 W=[]
 for p in V:
  x,y,z=p;free=ss(-z,.30,.67);back=ss(y,.045,.17);lr=ss(x,-.10,.10);W.append([('DEF-spine',1-free),('SEC-backrobe',free*back),('SEC-skirt.L',free*(1-back)*lr),('SEC-skirt.R',free*(1-back)*(1-lr))])
 groups={n:o.vertex_groups.new(name=n) for n in ['DEF-spine','SEC-backrobe','SEC-skirt.L','SEC-skirt.R']}
 for i,row in enumerate(W):
  for n,w in row:
   if w>1e-7:groups[n].add([i],w,'REPLACE')
 o.parent=r;mod=o.modifiers.new('Independent fabric skin','ARMATURE');mod.object=r;mod.use_deform_preserve_volume=True
 cs=o.modifiers.new('Preserve fabric shape','CORRECTIVE_SMOOTH');cs.factor=.25;cs.iterations=2;cs.use_pin_boundary=True
 if clearance:
  for i in range(2):gn=o.modifiers.new('Body clearance '+str(i+1),'NODES');gn.node_group=clearance
 sol=o.modifiers.new('Real thickness / satin lining','SOLIDIFY');sol.thickness=.0028;sol.offset=-1;sol.material_offset=1;sol.material_offset_rim=1
 o['source']='REF06B isolated approved art, curved 3D pattern';o['status']='PROTOTYPE NOT PRODUCTION';patterns[name]={'vertices':len(V),'triangles':len(F),'uv':True,'thickness':.0028,'weight_error':max(abs(sum(g.weight for g in v.groups)-1) for v in me.vertices),'depth_span':float(np.ptp(V[:,1]))}
# Add an independent waist sash following the body, bridging new cloth panel roots.
# It is tailored to the V202 corset lower ring, not a disconnected band in space.
V=[];F=[];K=96;N=7
for i in range(N+1):
 t=i/N
 for j in range(K):
  th=2*math.pi*j/K;z=-.276-.055*t-.016*max(0,math.cos(th));x=(.171+.011*math.sin(math.pi*t))*math.sin(th);y=.025-(.147+.012*math.sin(math.pi*t))*math.cos(th);V.append((x,y,z))
for i in range(N):
 for j in range(K):F.append((i*K+j,i*K+(j+1)%K,(i+1)*K+(j+1)%K,(i+1)*K+j))
me=bpy.data.meshes.new('V203 fitted waistband');me.from_pydata(V,[],F);me.update();o=bpy.data.objects.new('V203_Waistband',me);col.objects.link(o)
for mname,c in [('V203 waist deep violet',(.095,.034,.19,1)),('V203 waist narrow gold',(.55,.28,.075,1))]:
 m=bpy.data.materials.new(mname);m.use_nodes=True;bs=m.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=c;bs.inputs['Roughness'].default_value=.52;me.materials.append(m)
for p in me.polygons:p.use_smooth=True;p.material_index=int(p.index//K in (0,N-1))
g=o.vertex_groups.new(name='DEF-spine');g.add(list(range(len(V))),1,'REPLACE');o.parent=r;am=o.modifiers.new('Waist follows pelvis','ARMATURE');am.object=r;am.use_deform_preserve_volume=True;sol=o.modifiers.new('Waist thickness','SOLIDIFY');sol.thickness=.003
# Keep the body, sleeves and independently fitted torso; the new skirt replaces ONLY rejected cutouts.
r.data.pose_position='POSE';r.animation_data.action=a;s.frame_set(1);bpy.context.view_layer.update()
(out/'pattern_fit.json').write_text(json.dumps({'source':'REF06B','patterns':patterns,'waistband_faces':len(F),'removed_donor_skirt':True,'status':'ART_PROOF_PENDING_COLLISIONS'},indent=2));print('PATTERNS',patterns,flush=True)
bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(out/'CHIBI01_V203_Patterns.blend'))
