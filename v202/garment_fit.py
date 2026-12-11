"""V2.02: native modular fitted corset and asymmetrical sleeve construction.
Fit to independent body by actual rest-surface rays. No body geometry changes.
Garments are separate UV quad surfaces with lining, native rig and local clearance.
"""
import bpy, bmesh, numpy as np, math, sys, json
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
from math import sin, cos, pi
out=Path(sys.argv[sys.argv.index('--')+1]);s=bpy.context.scene;r=bpy.data.objects['CHIBI01_R17_Rigify'];body=bpy.data.objects['V2_Body_Suit'];saved=r.animation_data.action
r.animation_data.action=None;r.data.pose_position='REST';s.frame_set(1);bpy.context.view_layer.update()
for o in list(bpy.data.objects):
    if o.name.startswith(('V2_Sleeve_','V202_Sleeve_','V202_Corset')):bpy.data.objects.remove(o,do_unlink=True)
col=bpy.data.collections.new('V2.02 | independent fitted garment modules');s.collection.children.link(col)
bt=BVHTree.FromObject(body,bpy.context.evaluated_depsgraph_get());bp=np.array([v.co[:] for v in body.data.vertices],float)
kd=KDTree(len(bp));groups={g.index:g.name for g in body.vertex_groups}
for i,v in enumerate(bp):kd.insert(Vector(v),i)
kd.balance()

def mat(name,color,tex=None,rough=.54,metal=0,em=.10):
    m=bpy.data.materials.new(name);m.use_nodes=True;b=m.node_tree.nodes.get('Principled BSDF');b.inputs['Base Color'].default_value=(*color,1);b.inputs['Roughness'].default_value=rough;b.inputs['Metallic'].default_value=metal;b.inputs['Specular IOR Level'].default_value=.25
    if tex:
        n=m.node_tree.nodes.new('ShaderNodeTexImage');n.image=bpy.data.images.load(str(out/tex),check_existing=True);n.extension='REPEAT';m.node_tree.links.new(n.outputs['Color'],b.inputs['Base Color']);m.node_tree.links.new(n.outputs['Color'],b.inputs['Emission Color']);b.inputs['Emission Strength'].default_value=em
    return m
silk=mat('V202 | reference violet silk',(.29,.12,.55),'V202_sleeve_paint.png',.54,0,.15)
corsetmat=mat('V202 | tailored dark violet panels',(.12,.06,.24),'V202_corset_paint.png',.58,0,.12)
gold=mat('V202 | narrow gold binding',(.72,.40,.13),None,.47,.18)
lining=mat('V202 | deep violet lining',(.10,.045,.20),None,.72)

def smooth(t,a,b):t=max(0,min(1,(t-a)/(b-a)));return t*t*(3-2*t)
def normalize_weights(w):
    w=sorted([(n,v) for n,v in w.items() if v>1e-6],key=lambda x:-x[1])[:4];total=sum(v for n,v in w)
    assert total>0
    return [(n,v/total) for n,v in w]
def nearest_torso_weights(p):
    dd={};allowed=('DEF-spine','DEF-pelvis','DEF-breast','DEF-shoulder')
    for co,i,d in kd.find_n(p,5):
        factor=1/max(d,.003)**2
        for g in body.data.vertices[i].groups:
            n=groups[g.group]
            if n.startswith(allowed):dd[n]=dd.get(n,0)+factor*g.weight
    if not dd:dd={'DEF-spine.001':1}
    return normalize_weights(dd)

def clearance_group(name,clear=.013,cap=.055):
    gn=bpy.data.node_groups.new(name,'GeometryNodeTree');gn.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry');gn.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    nodes=gn.nodes;links=gn.links;gi=nodes.new('NodeGroupInput');go=nodes.new('NodeGroupOutput');oi=nodes.new('GeometryNodeObjectInfo');oi.transform_space='RELATIVE';oi.inputs['Object'].default_value=body
    pos=nodes.new('GeometryNodeInputPosition');nor=nodes.new('GeometryNodeInputNormal')
    pr=nodes.new('GeometryNodeProximity');pr.target_element='FACES';links.new(oi.outputs['Geometry'],pr.inputs['Target']);links.new(pos.outputs['Position'],pr.inputs['Source Position'])
    sn=nodes.new('GeometryNodeSampleNearestSurface');sn.data_type='FLOAT_VECTOR';links.new(oi.outputs['Geometry'],sn.inputs['Mesh']);links.new(nor.outputs['Normal'],sn.inputs['Value']);links.new(pos.outputs['Position'],sn.inputs['Sample Position'])
    def vm(op):n=nodes.new('ShaderNodeVectorMath');n.operation=op;return n
    delta=vm('SUBTRACT');links.new(pos.outputs['Position'],delta.inputs[0]);links.new(pr.outputs['Position'],delta.inputs[1]);norm=vm('NORMALIZE');links.new(sn.outputs['Value'],norm.inputs[0]);dot=vm('DOT_PRODUCT');links.new(delta.outputs['Vector'],dot.inputs[0]);links.new(norm.outputs['Vector'],dot.inputs[1]);sub=nodes.new('ShaderNodeMath');sub.operation='SUBTRACT';sub.inputs[0].default_value=clear;links.new(dot.outputs['Value'],sub.inputs[1]);clamp=nodes.new('ShaderNodeClamp');clamp.inputs['Min'].default_value=0;clamp.inputs['Max'].default_value=cap;links.new(sub.outputs[0],clamp.inputs['Value']);sc=vm('SCALE');links.new(norm.outputs['Vector'],sc.inputs[0]);links.new(clamp.outputs['Result'],sc.inputs['Scale']);setp=nodes.new('GeometryNodeSetPosition');links.new(gi.outputs['Geometry'],setp.inputs['Geometry']);links.new(sc.outputs['Vector'],setp.inputs['Offset']);links.new(setp.outputs['Geometry'],go.inputs['Geometry']);return gn
clearance=clearance_group('V202 | garment against evaluated body')

def build(name,V,F,MI,UV,W,cloth,N,K,outwards):
    me=bpy.data.meshes.new(name);me.from_pydata(V,[],F);me.update();o=bpy.data.objects.new(name,me);col.objects.link(o)
    for m in [cloth,gold,lining]:me.materials.append(m)
    layer=me.uv_layers.new(name='Sewn panel UV')
    for poly,idx in zip(me.polygons,MI):
        poly.material_index=idx;poly.use_smooth=True
        for l in poly.loop_indices:
            i=me.loops[l].vertex_index;u,v=UV[i];layer.data[l].uv=(1.0 if poly.index%K==K-1 and u==0 else u,v)
    # Explicit winding based on a radial vector, not an arbitrary closed-surface normal operation.
    if me.polygons[0].normal.dot(outwards)<0:
        bm=bmesh.new();bm.from_mesh(me);bmesh.ops.reverse_faces(bm,faces=list(bm.faces));bm.to_mesh(me);bm.free();me.update()
    vg={n:o.vertex_groups.new(name=n) for n in sorted({n for row in W for n,w in row})}
    for i,row in enumerate(W):
        for n,w in row:
            if w>1e-6:vg[n].add([i],w,'REPLACE')
    o.parent=r;mod=o.modifiers.new('Anatomical rig skin','ARMATURE');mod.object=r;mod.use_deform_preserve_volume=True
    cs=o.modifiers.new('Local fabric bend correction','CORRECTIVE_SMOOTH');cs.factor=.28;cs.iterations=3;cs.use_pin_boundary=True;cs.rest_source='ORCO'
    for i in range(3):
        mod=o.modifiers.new('Body clearance pass '+str(i+1),'NODES');mod.node_group=clearance
        if i<2:
            sm=o.modifiers.new('Local surface relaxation '+str(i+1),'SMOOTH');sm.factor=.17;sm.iterations=1
    solid=o.modifiers.new('Fabric thickness and lining','SOLIDIFY');solid.thickness=.0025;solid.offset=-1;solid.material_offset=2;solid.material_offset_rim=1;solid.use_even_offset=False
    o['module']='independent pattern mesh';o['acceptance']='PROTOTYPE_NOT_FINAL_ART';return o

def sleeve(side):
    p0=r.data.bones['DEF-upper_arm.'+side].head_local.copy();p1=r.data.bones['DEF-forearm.'+side].head_local.copy();p2=r.data.bones['DEF-hand.'+side].head_local.copy();l1=(p1-p0).length;l2=(p2-p1).length;length=l1+l2
    N=40;K=64;V=[];F=[];MI=[];UV=[];W=[]
    for i in range(N+1):
        t=i/N;dist=.074+t*(length-.085);f=smooth(t,.40,1)
        if dist<=l1:cen=p0.lerp(p1,dist/l1)
        else:cen=p1.lerp(p2,(dist-l1)/l2)
        w=smooth(dist,l1-.044,l1+.044);axis=((p1-p0).normalized()*(1-w)+(p2-p1).normalized()*w).normalized();down=Vector((0,0,-1));down=(down-axis*down.dot(axis)).normalized();front=down.cross(axis).normalized()
        if front.y>0:front=-front
        # Fit center to the arm section, using only points dominated by that arm.
        pts=bp-np.array(cen);parallel=pts@np.array(axis);distance=np.linalg.norm(pts-parallel[:,None]*np.array(axis),axis=1);near=(abs(parallel)<.021)&(distance<.105)
        if near.sum()>10:
            shift=Vector(np.mean(pts[near]-parallel[near,None]*np.array(axis),axis=0));cen+=shift if shift.length<.021 else shift.normalized()*.021
        if i==0:first=down.copy()
        for j in range(K):
            th=2*pi*j/K;q=cos(th);a=sin(th);direction=(down*q+front*a).normalized()
            hit,normal,face,rad=bt.ray_cast(cen,direction,.145)
            # Tight upper section, controlled flare and elongated scalloped lower hem.
            envelope=.063-.006*sin(pi*t)+.028*f+.016*f*max(0,-q)**2-.012*f*max(0,q)
            if hit is not None and rad<.112:envelope=max(envelope,rad+.014)
            fold=.004*sin(3*th+.5*t)*sin(pi*t)+.006*sin(4*th+.9*t)*f
            hem=f*(-.011+.035*max(0,-q)**2-.018*max(0,q)**2)
            point=cen+direction*(envelope+fold)+axis*hem
            V.append(point);UV.append((j/K,1-t))
            names=['DEF-upper_arm.'+side,'DEF-upper_arm.'+side+'.001','DEF-forearm.'+side,'DEF-forearm.'+side+'.001'];centers=[l1*.25,l1*.75,l1+l2*.25,l1+l2*.75]
            if dist<=centers[0]:row=[(names[0],1)]
            elif dist>=centers[-1]:row=[(names[-1],1)]
            else:
                m=next(k for k in range(3) if centers[k]<=dist<=centers[k+1]);v=smooth(dist,centers[m],centers[m+1]);row=[(names[m],1-v),(names[m+1],v)]
            W.append(row)
    for i in range(N):
        for j in range(K):F.append((i*K+j,i*K+(j+1)%K,(i+1)*K+(j+1)%K,(i+1)*K+j));MI.append(1 if i==0 or i>=N-2 else 0)
    return build('V202_Sleeve_'+side,V,F,MI,UV,W,silk,N,K,first)

def corset():
    N=36;K=80;V=[];F=[];MI=[];UV=[];W=[]
    for i in range(N+1):
        t=i/N
        for j in range(K):
            th=2*pi*j/K;front=max(0,cos(th));back=max(0,-cos(th));side=abs(sin(th))
            low=-.318+.025*side;high=.060+.020*back-.045*front**4-.030*side**3
            z=high*(1-t)+low*t;cy=np.interp(z,[-.35,-.23,-.09,.035,.12],[.015,.008,-.007,-.014,-.015]);cen=Vector((0,float(cy),z));d=Vector((sin(th),-cos(th),0));hit,normal,fi,rad=bt.ray_cast(cen,d,.40)
            if hit is None:raise RuntimeError('No torso cross-section ray '+str((i,j)))
            # Preserve close fit; subtly reinforce upper and lower bindings.
            offset=.012+.003*abs(cos(4*th))*sin(pi*t)+.006*(math.exp(-((t-.83)/.075)**2)+math.exp(-(t/.055)**2));p=cen+d*(rad+offset);V.append(p);UV.append((j/K,1-t));W.append(nearest_torso_weights(hit))
    for i in range(N):
        for j in range(K):F.append((i*K+j,i*K+(j+1)%K,(i+1)*K+(j+1)%K,(i+1)*K+j));MI.append(1 if i==0 or i>=N-1 else 0)
    return build('V202_Corset',V,F,MI,UV,W,corsetmat,N,K,Vector((0,-1,0)))
obs=[sleeve('L'),sleeve('R'),corset()]
r.data.pose_position='POSE';r.animation_data.action=saved;s.frame_set(1);s.frame_start=1;s.frame_end=36;bpy.context.view_layer.update()
res={'status':'V202_MODULES_NOT_ART_ACCEPTED','body_unchanged':True,'modules':[{'name':o.name,'verts':len(o.data.vertices),'quads':len(o.data.polygons),'max_weight_error':max(abs(sum(g.weight for g in v.groups)-1) for v in o.data.vertices),'modifiers':[m.type for m in o.modifiers]} for o in obs]};(out/'garment_receipt.json').write_text(json.dumps(res,indent=2));print('GARMENT',json.dumps(res),flush=True)
bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(out/'CHIBI01_V202_Parallel.blend'))
