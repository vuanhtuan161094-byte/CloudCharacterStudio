"""Fitted boot shells following actual V2 body topology and leg skinning."""
import bpy,math,sys,json,numpy as np
from pathlib import Path
from mathutils import Vector
out=Path(sys.argv[sys.argv.index('--')+1]);s=bpy.context.scene;r=bpy.data.objects['CHIBI01_R17_Rigify'];body=bpy.data.objects['V2_Body_Suit'];a=r.animation_data.action
r.animation_data.action=None;r.data.pose_position='REST';s.frame_set(1);bpy.context.view_layer.update()
for o in list(bpy.data.objects):
 if o.name.startswith('V203_Boot_'):bpy.data.objects.remove(o,do_unlink=True)
col=bpy.data.collections.new('V203 | fitted boots');s.collection.children.link(col)
mat=bpy.data.materials.new('V203 | REF06B boot atlas');mat.use_nodes=True;nt=mat.node_tree;bs=nt.nodes.get('Principled BSDF');tex=nt.nodes.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(out/'V203_boot_atlas.png'));tex.extension='REPEAT';nt.links.new(tex.outputs['Color'],bs.inputs['Base Color']);nt.links.new(tex.outputs['Color'],bs.inputs['Emission Color']);bs.inputs['Emission Strength'].default_value=.20;bs.inputs['Roughness'].default_value=.61;bs.inputs['Specular IOR Level'].default_value=.23
names={g.index:g.name for g in body.vertex_groups};receipt={}
for side,sign in [('L',1),('R',-1)]:
 src=[p for p in body.data.polygons if p.center.z<-.57 and p.center.x*sign>0];ids=sorted({i for p in src for i in p.vertices});ix={i:k for k,i in enumerate(ids)};V=[]
 for i in ids:
  v=body.data.vertices[i];co=v.co.copy();n=v.normal.copy();p=co+n*.011
  if co.z<-.94:p.z=max(co.z,p.z)
  V.append(p)
 F=[[ix[i] for i in p.vertices] for p in src];me=bpy.data.meshes.new('V203 | boot shell '+side);me.from_pydata(V,[],F);me.update();o=bpy.data.objects.new('V203_FittedBoot_'+side,me);col.objects.link(o);me.materials.append(mat);uv=me.uv_layers.new(name='REF06B wrapped views')
 def getuv(p):
  x,y,z=p;cy=np.interp(z,[-1,-.91,-.8,-.65,-.54],[-.065,-.023,-.015,-.040,-.04]);th=math.atan2((x-sign*.104)*sign,-(y-cy));return ((th/(2*math.pi))%1, max(0,min(1,(z+1)/.45)))
 for f in me.polygons:
  f.use_smooth=True;us=[getuv(V[me.loops[i].vertex_index]) for i in f.loop_indices];seam=max(p[0] for p in us)-min(p[0] for p in us)>.5
  for l,(u,v) in zip(f.loop_indices,us):uv.data[l].uv=(u+1 if seam and u<.5 else u,v)
 gs={};
 for j,i in enumerate(ids):
  for g in body.data.vertices[i].groups:
   n=names[g.group]
   if n not in gs:gs[n]=o.vertex_groups.new(name=n)
   gs[n].add([j],g.weight,'REPLACE')
 o.parent=r;m=o.modifiers.new('Transfer anatomical boot weights','ARMATURE');m.object=r;m.use_deform_preserve_volume=True
 o['source']='Independent fitted body shell with four-view REF06B paint; not old fused boot geometry';receipt[side]={'vertices':len(V),'faces':len(F),'source_body_weights':True}
r.data.pose_position='POSE';r.animation_data.action=a;s.frame_set(1);bpy.context.view_layer.update();(out/'boot_fit.json').write_text(json.dumps(receipt,indent=2));bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(out/'CHIBI01_V203_Premium_Foundation.blend'));print(receipt,flush=True)
