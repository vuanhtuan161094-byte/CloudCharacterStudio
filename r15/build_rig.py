"""CHIBI-01 R15: conservative native Blender rig, no costume remesh.
Coordinate system: Blender Z up, -Y forward. R14 pose is the rest pose.
Weight shared UV/material seam positions identically. This is a proxy rig for
sprite rendering, not a retopologized or physically separated character.
"""
import bpy, numpy as np, math, sys, json, hashlib
from pathlib import Path
from mathutils import Vector, Quaternion
OUT=Path(sys.argv[sys.argv.index('--')+1]).resolve();OUT.mkdir(parents=True,exist_ok=True)
s=bpy.context.scene
obs=[o for o in s.objects if o.type=='MESH']; assert len(obs)==6
pos=[]; polys=[]; off=0; skin=[]
for o in obs:
    a=np.empty(len(o.data.vertices)*3,dtype=np.float32);o.data.vertices.foreach_get('co',a);a=a.reshape(-1,3)
    f=np.array([p.vertices[:] for p in o.data.polygons],np.int32)
    pos.append(a);polys.append(f+off);skin.append(np.full(len(a),o.name=='Skin and face'));off+=len(a)
V=np.concatenate(pos);F=np.concatenate(polys);SK=np.concatenate(skin)
_,idx,inv=np.unique(np.rint(V*1e6).astype(np.int64),axis=0,return_index=True,return_inverse=True)
P=V[idx].astype(np.float64);FF=inv[F];n=len(P)
E=np.unique(np.sort(np.concatenate([FF[:,[0,1]],FF[:,[1,2]],FF[:,[2,0]]]),axis=1),axis=0);E=E[E[:,0]!=E[:,1]]
u=np.concatenate([E[:,0],E[:,1]]);v=np.concatenate([E[:,1],E[:,0]]);cnt=np.maximum(1,np.bincount(u,minlength=n))
def smoothstep(x,a,b):
    t=np.clip((x-a)/(b-a),0,1);return t*t*(3-2*t)
def sm(vv):return np.bincount(u,weights=vv[v],minlength=n)/cnt
# Local profile correction in depth only; leave front silhouette and costume coordinates unchanged.
sk=np.bincount(inv,weights=SK.astype(float),minlength=n)/np.maximum(1,np.bincount(inv,minlength=n))
x,y,z=P.T
mask=smoothstep(z,.16,.27)*(1-smoothstep(z,.51,.60))*(1-smoothstep(abs(x-.01),.15,.29))*(1-smoothstep(y,-.24,-.10))*smoothstep(sk,.05,.75)
mask=np.minimum(mask,sm(mask)*1.25)
Y=y.copy()
for _ in range(5):Y+=.34*mask*(sm(Y)-Y)
d=np.clip(Y-y,-.009,.009);P[:,1]+=d
# apply exactly the same displacement to duplicates, rather than snapping original seams.
start=0
for o,a in zip(obs,pos):
    a=a.copy();a[:,1]+=d[inv[start:start+len(a)]];o.data.vertices.foreach_set('co',a.ravel());o.data.update();start+=len(a)
# Armature: body, head, arms, legs and three secondary cloth/hair controls.
arm=bpy.data.armatures.new('CHIBI01 simple sprite skeleton');rig=bpy.data.objects.new('CHIBI01_R15_Rig',arm);s.collection.objects.link(rig)
rig.show_in_front=True;arm.display_type='OCTAHEDRAL';bpy.ops.object.select_all(action='DESELECT');rig.select_set(True);bpy.context.view_layer.objects.active=rig;bpy.ops.object.mode_set(mode='EDIT')
spec=[]
def bone(name,h,t,parent=None,deform=True):
    b=arm.edit_bones.new(name);b.head=h;b.tail=t;b.use_deform=deform
    if parent:b.parent=arm.edit_bones[parent]
    spec.append(name)
bone('root',(0,0,-1),(0,0,-.79),deform=False)
bone('pelvis',(0,.02,-.34),(0,.01,-.16),'root')
bone('spine',(0,.01,-.16),(0,-.015,.15),'pelvis')
bone('head',(0,-.015,.15),(.01,-.02,.75),'spine')
bone('hair_back',(0,.13,.32),(0,.28,-.26),'head')
for name,sign in [('L',1),('R',-1)]:
    b=lambda x,y,z:(sign*x,y,z)
    bone('upper_arm.'+name,b(.20,-.015,.075),b(.32,-.01,-.075),'spine')
    bone('forearm.'+name,b(.32,-.01,-.075),b(.45,-.06,-.19),'upper_arm.'+name)
    bone('hand.'+name,b(.45,-.06,-.19),b(.53,-.085,-.25),'forearm.'+name)
    bone('thigh.'+name,b(.083,.015,-.34),b(.105,-.04,-.65),'pelvis')
    bone('shin.'+name,b(.105,-.04,-.65),b(.104,.005,-.91),'thigh.'+name)
    bone('foot.'+name,b(.104,.005,-.91),b(.108,-.14,-.976),'shin.'+name)
    bone('skirt.'+name,b(.13,.015,-.32),b(.39,.04,-.87),'pelvis')
bpy.ops.object.mode_set(mode='OBJECT')
# Analytic, conservative blended region weights. Same position => same weights.
# For material-fused cloth, use skirt bones instead of forcing broad hems onto feet.
B=[k for k in spec if k!='root'];W=np.zeros((n,len(B)),dtype=np.float64);I={k:i for i,k in enumerate(B)}
def put(k,w): W[:,I[k]]+=w
x,y,z=P.T;ax=abs(x);head=smoothstep(z,.095,.25)
# Rear locks / side tufts follow head with gentle secondary sway. Broad region faded at neckline.
rear=(1-smoothstep(z,.18,.50))*smoothstep(z,-.37,-.14)*smoothstep(y,.07,.19)*smoothstep(ax+abs(y),.18,.32)
rear=np.minimum(rear,1-head)
put('head',head*(1-.35*rear)+rear*.73);put('hair_back',head*.35*rear+rear*.27)
rem=np.clip(1-head-rear,0,1)
armmask=smoothstep(ax,.185,.335)*smoothstep(z,-.42,-.23)*(1-smoothstep(z,.06,.19))*(1-smoothstep(y,.10,.26))
armmask=np.clip(armmask,0,1);arms=rem*armmask;rem-=arms
low=smoothstep(-z,.20,.41);lower=rem*low;body=rem-lower
put('spine',body*smoothstep(z,-.30,-.02));put('pelvis',body*(1-smoothstep(z,-.30,-.02)))
# broad cloth stays on skirt; near center, leg weighting grows toward boots.
legmask=(1-smoothstep(ax,.145,.26))*(.48+.52*smoothstep(-z,.41,.81))*(1-.35*smoothstep(y,.09,.24))
legmask=np.clip(legmask,0,1)
for name,sgn in [('L',1),('R',-1)]:
    side=smoothstep(x*sgn,-.06,.06)
    aw=arms*side;wfore=smoothstep(ax,.28,.40);whand=smoothstep(ax,.425,.53)
    put('upper_arm.'+name,aw*(1-wfore));put('forearm.'+name,aw*wfore*(1-whand));put('hand.'+name,aw*wfore*whand)
    lw=lower*side*legmask;sw=lower*side*(1-legmask)
    shin=smoothstep(-z,.55,.73);foot=smoothstep(-z,.86,.96)
    put('thigh.'+name,lw*(1-shin));put('shin.'+name,lw*shin*(1-foot));put('foot.'+name,lw*shin*foot);put('skirt.'+name,sw)
# Two adjacency passes soften region boundaries, preserving seams.
for _ in range(2):
    for j in range(len(B)):W[:,j]=.78*W[:,j]+.22*sm(W[:,j])
# keep at most 4 influences; quantize to 1/128, sum exactly one.
order=np.argsort(W,axis=1);np.put_along_axis(W,order[:,:-4],0,axis=1);W/=np.maximum(W.sum(1,keepdims=True),1e-12)
Q=np.rint(W*128).astype(np.int16);Q[np.arange(n),np.argmax(W,axis=1)]+=128-Q.sum(1)
assert np.all(Q>=0) and np.all(Q.sum(1)==128)
start=0
for o,a in zip(obs,pos):
    q=Q[inv[start:start+len(a)]];start+=len(a)
    for j,name in enumerate(B):
        vg=o.vertex_groups.new(name=name)
        for w in np.unique(q[:,j]):
            if w: vg.add(np.flatnonzero(q[:,j]==w).tolist(),float(w)/128,'REPLACE')
    mod=o.modifiers.new('R15 conservative skin','ARMATURE');mod.object=rig;mod.use_deform_preserve_volume=True;o.parent=rig
# Keyframed actions: rotations in armature rest-world axes; no external motion data.
rig.animation_data_create();scene=s;scene.render.fps=24
axis={'X':Vector((1,0,0)),'Y':Vector((0,1,0)),'Z':Vector((0,0,1))}
rest={p.name:p.bone.matrix_local.to_quaternion() for p in rig.pose.bones}
def rot(name,angles):
    pb=rig.pose.bones[name];q=Quaternion((1,0,0,0));r=rest[name]
    for ax0,deg in zip(('X','Y','Z'),angles):q=q@Quaternion(r.inverted()@axis[ax0],math.radians(deg))
    pb.rotation_mode='QUATERNION';pb.rotation_quaternion=q

def set_pose(vals,bob=0,shift=0):
    for p in rig.pose.bones: p.rotation_mode='QUATERNION';p.rotation_quaternion=(1,0,0,0);p.location=(0,0,0);p.scale=(1,1,1)
    rig.pose.bones['root'].location=rest['root'].inverted()@Vector((0,shift,bob))
    for k,a in vals.items():rot(k,a)

def gait(t,run=False):
    ph=2*math.pi*t; a=math.sin(ph);c=math.cos(ph);amp=24 if run else 16
    vals={'spine':(-7 if run else -2,2*a,-3*a),'head':(3 if run else 1,-1.5*a,2*a),'hair_back':(3*c,2*a,2*a),'pelvis':(0,1.8*a,2*a)}
    for name,sgn in [('L',1),('R',-1)]:
        q=a*sgn;lift=max(0,-q)
        vals['thigh.'+name]=(amp*q,0,0);vals['shin.'+name]=(-lift*(30 if run else 19),0,0);vals['foot.'+name]=(5*q,0,0)
        vals['upper_arm.'+name]=(-q*(26 if run else 17),sgn*4,0);vals['forearm.'+name]=(-7-lift*8,0,0);vals['skirt.'+name]=(q*(9 if run else 6),sgn*2*abs(a),0)
    return vals,(.025 if run else .012)*(1-math.cos(2*ph))/2,0

def idle(t):
    p=2*math.pi*t;a=math.sin(p);c=math.cos(p)
    return {'spine':(1.4*a,1.1*c,0),'head':(-1*a,.7*c,1.5*a),'hair_back':(1.5*a,1.4*c,0),'skirt.L':(1.8*a,1.4*c,0),'skirt.R':(-1.8*a,-1.4*c,0),'upper_arm.L':(1.2*a,1.5,0),'upper_arm.R':(-1.2*a,-1.5,0)},.006*(1+c)/2,0
# One-handed sweeping strike, and a short open-palm spell gesture; bounded to fused garment.
ATT=[(0,0,0,0,0),(0.22,17,-24,20,-.008),(.46,-46,42,-36,.025),(.68,-12,18,-13,.012),(1,0,0,0,0)]
CAST=[(0,0,0,0,0),(.25,-12,-18,12,.006),(.5,-52,-24,30,.018),(.75,-22,-14,16,.013),(1,0,0,0,0)]
def interp(rows,t):return [float(np.interp(t,[r[0] for r in rows],[r[i] for r in rows])) for i in range(1,len(rows[0]))]
def attack(t):
    p,yaw,tw,b=interp(ATT,t)
    en=math.sin(math.pi*t)
    return {'pelvis':(2*en,0,tw*.32),'spine':(-3*en,0,tw*.42),'head':(0,0,-tw*.32),'upper_arm.R':(p,-8*en-abs(tw)*.35,yaw),'forearm.R':(-10*en-abs(tw)*.55,0,tw*.25),'upper_arm.L':(-p*.25,6*en,-yaw*.2),'forearm.L':(-5*en,0,0),'thigh.R':(p*.35,0,0),'thigh.L':(-p*.22,0,0),'shin.R':(-abs(p)*.35,0,0),'skirt.R':(p*.25,0,tw*.18),'skirt.L':(-p*.15,0,0),'hair_back':(-p*.17,0,-tw*.18)},b,-.022*math.sin(math.pi*t)
def cast(t):
    p,yaw,tw,b=interp(CAST,t);en=math.sin(math.pi*t)
    return {'spine':(-p*.12,0,0),'head':(p*.10,0,0),'upper_arm.L':(p,12*en+tw*.30,-yaw*.35),'upper_arm.R':(p,-12*en-tw*.30,yaw*.35),'forearm.L':(-abs(p)*.52,0,-tw*.30),'forearm.R':(-abs(p)*.52,0,tw*.30),'hand.L':(-abs(p)*.12,0,0),'hand.R':(-abs(p)*.12,0,0),'hair_back':(-p*.18,0,0),'skirt.L':(p*.08,tw*.10,0),'skirt.R':(p*.08,-tw*.10,0)},b,0
ACTIONS=[('Idle',24,8,idle,True),('Walk',24,8,lambda t:gait(t,False),True),('Run',16,8,lambda t:gait(t,True),True),('Attack',20,8,attack,False),('Cast',24,8,cast,False)]
meta={}
for name,duration,frames,fn,loop in ACTIONS:
    action=bpy.data.actions.new(name);action.use_fake_user=True;rig.animation_data.action=action
    # Dense authored keys for loop interpolation. Frames 1..duration+1.
    for k in range(duration+1):
        t=k/duration;vals,bob,shift=fn(t);set_pose(vals,bob,shift)
        for pb in rig.pose.bones:
            pb.keyframe_insert(data_path='rotation_quaternion',frame=k+1,group=pb.name)
        rig.pose.bones['root'].keyframe_insert(data_path='location',frame=k+1,group='root')
    for fc in action.fcurves:
        for kp in fc.keyframe_points:kp.interpolation='LINEAR'
    # Explicit sampled playback frames, duplicate endpoint excluded for loops.
    sample=np.rint(np.linspace(1,duration+1,frames,endpoint=not loop)).astype(int).tolist()
    meta[name]={'duration_frames':duration,'render_frames':sample,'loop':loop,'fps_source':24,'playback_ms':round(duration/24*1000/frames)}
rig.animation_data.action=bpy.data.actions['Idle'];s.frame_start=1;s.frame_end=25;s.frame_set(1)
for o in obs:o.select_set(False)
rig.select_set(True);bpy.context.view_layer.objects.active=rig
s.render.film_transparent=True;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGBA'
s.render.resolution_x=s.render.resolution_y=192;s.render.resolution_percentage=100;s.cycles.samples=6;s.cycles.use_denoising=False;s.render.use_persistent_data=True
s.camera.data.ortho_scale=2.50
bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'CHIBI01_R15_rig.blend'))
receipt={'source':'R14','blender':bpy.app.version_string,'mesh_objects':len(obs),'triangles':len(F),'welded_positions':n,'bones':len(spec),'deform_bones':len(B),'all_weights_normalized':bool(np.all(Q.sum(1)==128)),'seam_weights_shared':True,'profile_vertices_changed':int(np.count_nonzero(abs(d)>1e-7)),'profile_max_depth_delta':float(np.max(abs(d))),'body_geometry_unchanged':bool(np.all(d[(z<.16)]==0)),'actions':meta,'limits':['Approximate region skinning on fused mesh, not anatomical retopology','No finger rig, IK, full part separation or weapon','Profile correction depth only; UV and costume retained']}
(OUT/'rig_manifest.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt,indent=2))
