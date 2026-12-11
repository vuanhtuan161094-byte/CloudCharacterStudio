"""Native Blender Body First proof; separate garment topology and skinning.
Uses existing Rigify and real CMU actions for a motion/garment feasibility test.
Not an approved final character; head is a neutral rig-fitting proxy."""
import bpy,numpy as np,bmesh,math,sys,json,hashlib
from pathlib import Path
from mathutils import Vector
from math import sin,cos,pi
out=Path(sys.argv[sys.argv.index('--')+1]);s=bpy.context.scene;r=bpy.data.objects['CHIBI01_R17_Rigify'];act=r.animation_data.action
r.animation_data.action=None;r.data.pose_position='REST';s.frame_set(1);bpy.context.view_layer.update()
# Keep native Rigify drivers, controls and source actions. Remove the fused character from this copy.
for o in list(bpy.data.objects):
 if o.name.startswith('CHIBI01_R17_WeldedSurface'):bpy.data.objects.remove(o,do_unlink=True)
with bpy.data.libraries.load(str(out/'V2_body_quad.blend'),link=False) as (src,dst):dst.objects=['V2_Body_Suit']
body=dst.objects[0];s.collection.objects.link(body)
col=bpy.data.collections.new('V2 | independent garment modules');s.collection.children.link(col)
basecol=bpy.data.collections.new('V2 | body first');s.collection.children.link(basecol)
for c in list(body.users_collection):c.objects.unlink(body)
basecol.objects.link(body)
# Bind with Blender bone heat; omit independent secondary fabric bones and head from body heat solve.
secondary=[b for b in r.data.bones if b.name.startswith('SEC-') or b.name=='DEF-spine.006']
for b in secondary:b.use_deform=False
bpy.ops.object.select_all(action='DESELECT');body.hide_set(False);body.select_set(True);r.hide_set(False);r.select_set(True);bpy.context.view_layer.objects.active=r
bpy.ops.object.parent_set(type='ARMATURE_AUTO')
for b in secondary:b.use_deform=True
# Validate and normalize all heat weights to the strongest four deform bones. No cloth weights.
valid={b.name for b in r.data.bones if b.use_deform and not b.name.startswith('SEC-')}
missing=[];sums=[];quant={}
for v in body.data.vertices:
 w=sorted([(g.group,float(g.weight)) for g in v.groups if body.vertex_groups[g.group].name in valid and g.weight>1e-6],key=lambda x:-x[1])[:4]
 if not w:missing.append(v.index);continue
 total=sum(x[1] for x in w);ww=[(k,t/total) for k,t in w];q=[round(t*1024) for k,t in ww];q[0]+=1024-sum(q)
 for (k,_),v0 in zip(ww,q):
  if v0:quant.setdefault((k,v0),[]).append(v.index)
 sums.append(total)
if missing:raise RuntimeError(f'Unbound body vertices: {len(missing)}')
for g in body.vertex_groups:g.remove(list(range(len(body.data.vertices))))
for (k,v),ids in quant.items():body.vertex_groups[k].add(ids,v/1024,'REPLACE')
for m in body.modifiers:
 if m.type=='ARMATURE':m.use_deform_preserve_volume=True
# Independent neutral head proxy for rig evaluation; not the finished face or new art.
def mat(name,color,rough=.6,metal=0):
 m=bpy.data.materials.new(name);m.use_nodes=True;b=m.node_tree.nodes.get('Principled BSDF');b.inputs['Base Color'].default_value=(*color,1);b.inputs['Roughness'].default_value=rough;b.inputs['Metallic'].default_value=metal;return m
headmat=mat('V2 | neutral head proxy',(.50,.46,.49),.82)
bpy.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=32,location=(0,-.015,.535));head=bpy.context.object;head.name='V2_Head_PROXY_not_art';head.scale=(.264,.210,.291);bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);head.data.materials.append(headmat)
for p in head.data.polygons:p.use_smooth=True
for c in list(head.users_collection):c.objects.unlink(head)
basecol.objects.link(head)
# Bone child-of preserves the neutral head position, without blending body and head geometry.
c=head.constraints.new('CHILD_OF');c.target=r;c.subtarget='DEF-spine.006';c.inverse_matrix=(r.matrix_world@r.data.bones[c.subtarget].matrix_local).inverted()
# Lightweight satin fabric, exact cloud motif sampled from REF06A.
cloth=mat('V2 | violet silk - reference motif',(.24,.08,.52),.63)
bs=cloth.node_tree.nodes.get('Principled BSDF');tex=cloth.node_tree.nodes.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(out/'sleeve_baseColor.png'),check_existing=True);tex.extension='REPEAT';cloth.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color']);cloth.node_tree.links.new(tex.outputs['Color'],bs.inputs['Emission Color']);bs.inputs['Emission Strength'].default_value=.16;bs.inputs['Specular IOR Level'].default_value=.23
lining=mat('V2 | dark purple lining',(.092,.032,.18),.72);gold=mat('V2 | restrained gold cloth binding',(.68,.39,.12),.46,.24)
# 2D sewing pattern mapped to a curved 3D open tube. No fake solid ribbon or donor fused geometry.
# Sleeve is its own object with quad rings, open top/cuff, interior solidified after deformation.
N=34;K=64
sleeves=[]
def smoothstep(x,a,b):t=max(0,min(1,(x-a)/(b-a)));return t*t*(3-2*t)
def make_sleeve(side):
 p0=r.data.bones['DEF-upper_arm.'+side].head_local.copy();p1=r.data.bones['DEF-forearm.'+side].head_local.copy();p2=r.data.bones['DEF-hand.'+side].head_local.copy();l1=(p1-p0).length;l2=(p2-p1).length;length=l1+l2
 V=[];F=[];MI=[];weights=[];uv=[]
 # small shoulder gap, sleeve end near wrist, flare asymmetric along projected gravity.
 for i in range(N+1):
  t=i/N;dist=.045+t*(length-.053)
  if dist<=l1:cen=p0.lerp(p1,dist/l1)
  else:cen=p1.lerp(p2,(dist-l1)/l2)
  # Interpolate the arm axis across elbow rather than introduce a visible kink in the fabric.
  w=smoothstep(dist,l1-.055,l1+.055);axis=((p1-p0).normalized()*(1-w)+(p2-p1).normalized()*w).normalized()
  down=Vector((0,0,-1));down=(down-axis*down.dot(axis)).normalized();front=down.cross(axis).normalized()
  if front.y>0:front=-front
  # flare increases toward cuff, with gravity-directed long lower hem and short upper hem.
  f=smoothstep(t,.30,1);r0=.078-.013*sin(pi*t)+.041*f
  for j in range(K):
   th=2*pi*j/K;q=cos(th);p=sin(th)
   dr=.006*sin(3*th+.7*t)*sin(pi*t)+.009*sin(5*th+1.2*t)*f
   radial_down=r0+.045*f*max(0,q)**1.65-.023*f*max(0,-q)
   radial_front=r0*.86+.016*f
   hem=-.014*f*max(0,-q)+.025*f*max(0,q)**2
   v=cen+down*((radial_down+dr)*q)+front*((radial_front+dr)*p)+axis*hem
   V.append(v);uv.append((j/K,1-t))
   # Same limb as body, with gradual elbow blending and no skirt/hand weights.
   bone_names=['DEF-upper_arm.'+side,'DEF-upper_arm.'+side+'.001','DEF-forearm.'+side,'DEF-forearm.'+side+'.001']
   centers=[l1*.25,l1*.75,l1+l2*.25,l1+l2*.75]
   a=0 if dist<=centers[0] else 3 if dist>=centers[-1] else next(k for k in range(3) if centers[k]<=dist<=centers[k+1])
   if a==3 or dist<=centers[0]:ww=[(bone_names[a],1.)]
   else:
    u=smoothstep(dist,centers[a],centers[a+1]);ww=[(bone_names[a],1-u),(bone_names[a+1],u)]
   weights.append(ww)
 for i in range(N):
  for j in range(K):
   F.append((i*K+j,i*K+(j+1)%K,(i+1)*K+(j+1)%K,(i+1)*K+j));MI.append(1 if i==0 or i>=N-2 else 0)
 me=bpy.data.meshes.new('V2 sewn sleeve '+side);me.from_pydata(V,[],F);me.update();o=bpy.data.objects.new('V2_Sleeve_'+side,me);col.objects.link(o)
 for m in (cloth,gold,lining):me.materials.append(m)
 uvmap=me.uv_layers.new(name='Pattern UV')
 for poly,idx in zip(me.polygons,MI):
  poly.material_index=idx;poly.use_smooth=True
  for li in poly.loop_indices:
   k=me.loops[li].vertex_index;u,v=uv[k];uvmap.data[li].uv=(1 if poly.index%K==K-1 and u==0 else u,v)
 # Normalize normals consistently; preserve UV and face materials.
 bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(me);bm.free()
 # Check outward normals using ring radial positions.
 p=me.polygons[0];center=(p0+(p1-p0).normalized()*.015);rad=Vector(p.center)-center
 if p.normal.dot(rad)<0:
  bm=bmesh.new();bm.from_mesh(me);bmesh.ops.reverse_faces(bm,faces=list(bm.faces));bm.to_mesh(me);bm.free()
 groups={n:o.vertex_groups.new(name=n) for n in set(n for row in weights for n,w in row)}
 for i,ww in enumerate(weights):
  for n,v in ww:
   if v>1e-7:groups[n].add([i],v,'REPLACE')
 mod=o.modifiers.new('Sleeve independent armature weights','ARMATURE');mod.object=r;mod.use_deform_preserve_volume=True;o.parent=r
 # Surface-only corrective smoothing, then thickness with separate lining and rim.
 cs=o.modifiers.new('Sleeve seam correction','CORRECTIVE_SMOOTH');cs.factor=.35;cs.iterations=4;cs.use_pin_boundary=True;cs.rest_source='ORCO'
 # Native geometry-nodes outside correction. Keep loose cloth untouched; only push
 # vertices which enter the body or violate the small local surface clearance.
 gn=bpy.data.node_groups.new('V2 cloth body clearance '+side,'GeometryNodeTree')
 gn.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
 gn.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
 nodes=gn.nodes;links=gn.links
 gi=nodes.new('NodeGroupInput');go=nodes.new('NodeGroupOutput');oi=nodes.new('GeometryNodeObjectInfo');oi.transform_space='RELATIVE';oi.inputs['Object'].default_value=body
 pos=nodes.new('GeometryNodeInputPosition');nor=nodes.new('GeometryNodeInputNormal')
 pr=nodes.new('GeometryNodeProximity');pr.target_element='FACES';links.new(oi.outputs['Geometry'],pr.inputs['Target']);links.new(pos.outputs['Position'],pr.inputs['Source Position'])
 sn=nodes.new('GeometryNodeSampleNearestSurface');sn.data_type='FLOAT_VECTOR';links.new(oi.outputs['Geometry'],sn.inputs['Mesh']);links.new(nor.outputs['Normal'],sn.inputs['Value']);links.new(pos.outputs['Position'],sn.inputs['Sample Position'])
 def vm(op):n=nodes.new('ShaderNodeVectorMath');n.operation=op;return n
 delta=vm('SUBTRACT');links.new(pos.outputs['Position'],delta.inputs[0]);links.new(pr.outputs['Position'],delta.inputs[1])
 dot=vm('DOT_PRODUCT');links.new(delta.outputs['Vector'],dot.inputs[0]);links.new(sn.outputs['Value'],dot.inputs[1])
 sub=nodes.new('ShaderNodeMath');sub.operation='SUBTRACT';sub.inputs[0].default_value=.009;links.new(dot.outputs['Value'],sub.inputs[1])
 clamp=nodes.new('ShaderNodeClamp');clamp.inputs['Min'].default_value=0;clamp.inputs['Max'].default_value=.12;links.new(sub.outputs[0],clamp.inputs['Value'])
 sc=vm('SCALE');links.new(sn.outputs['Value'],sc.inputs[0]);links.new(clamp.outputs['Result'],sc.inputs['Scale'])
 setp=nodes.new('GeometryNodeSetPosition');links.new(gi.outputs['Geometry'],setp.inputs['Geometry']);links.new(sc.outputs['Vector'],setp.inputs['Offset']);links.new(setp.outputs['Geometry'],go.inputs['Geometry'])
 gmod=o.modifiers.new('V2 local body clearance (not cloth simulation)','NODES');gmod.node_group=gn
 solid=o.modifiers.new('Real cloth thickness & lining','SOLIDIFY');solid.thickness=.0035;solid.offset=-1;solid.material_offset=2;solid.material_offset_rim=1;solid.use_even_offset=True
 sleeves.append(o);return o
make_sleeve('L');make_sleeve('R')
# Preserve visual silhouette of body and independent module objects. No costume art approval yet.
s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=16;s.cycles.use_denoising=False;s.cycles.max_bounces=3;s.render.threads_mode='FIXED';s.render.threads=4;s.render.film_transparent=True;s.render.image_settings.color_mode='RGBA';s.render.resolution_x=s.render.resolution_y=640;s.render.resolution_percentage=100;s.render.use_persistent_data=True
cam=s.camera;cam.data.type='ORTHO';cam.data.ortho_scale=2.55
r.data.pose_position='POSE';r.animation_data.action=act;s.frame_set(1);bpy.context.view_layer.update()
# Validate native weight sums and driver preservation.
body_weights=[sum(g.weight for g in v.groups if body.vertex_groups[g.group].name in valid) for v in body.data.vertices]
res={'status':'BODY_AND_SLEEVE_MOTION_PROOF_NOT_ART_ACCEPTED','body':{'verts':len(body.data.vertices),'quads':len(body.data.polygons),'min_weight_sum':min(body_weights),'max_weight_sum':max(body_weights),'cloth_weight_groups':sum(g.name.startswith('SEC-') and any(vv.group==g.index and vv.weight>0 for v in body.data.vertices for vv in v.groups) for g in body.vertex_groups)},'rigify_drivers':len(r.animation_data.drivers),'invalid_drivers':sum(not d.is_valid for d in r.animation_data.drivers),'sleeves':[{'name':o.name,'verts':len(o.data.vertices),'quads':len(o.data.polygons),'modifiers':[m.type for m in o.modifiers],'weight_error_max':max(abs(sum(g.weight for g in v.groups)-1) for v in o.data.vertices)} for o in sleeves],'head':'neutral proxy, final head and hair not done','source_actions':[a.name for a in bpy.data.actions if a.name.startswith('R17_')],'body_source':'R06.1 isolated REF03 body remesh, not final fit','fabric':'native 3D open tubular quad mesh, independent weights, gold border and reference motif, real lining via Solidify'}
(out/'v2_receipt.json').write_text(json.dumps(res,indent=2));print('V2',json.dumps(res),flush=True)
bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(out/'CHIBI01_V2_Body_Sleeve_Proof.blend'))
