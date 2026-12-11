"""Native Rigify binding and CMU T-pose-calibrated motion retargeting.
Preserves R16/R14 costume geometry; explicit FK arms and IK legs; no synthetic gait.
"""
import bpy, numpy as np, math, sys, json, hashlib
from pathlib import Path
from mathutils import Vector,Quaternion,Matrix
out=Path(sys.argv[sys.argv.index('--')+1]);s=bpy.context.scene;rig=bpy.data.objects['CHIBI01_R17_Rigify']
D=np.load(out/'bind_input.npz');w=np.load(out/'weights.npz');names=w['names'].tolist();Q=w['weights'];inv=w['inv'];P=w['positions']
obs=[bpy.data.objects[n] for n in D['sizes']];offset=0
for o,num in zip(obs,D['counts']):
 q=Q[inv[offset:offset+num]];offset+=num
 for j,n in enumerate(names):
  vals=q[:,j];u=np.unique(vals)
  if len(u)==1 and u[0]==0:continue
  vg=o.vertex_groups.new(name=n)
  for x in u:
   if x:vg.add(np.flatnonzero(vals==x).tolist(),float(x)/256,'REPLACE')
 o.parent=rig;mod=o.modifiers.new('R17 seam-safe anatomical graph skin','ARMATURE');mod.object=rig;mod.use_deform_preserve_volume=True
# Keep rigify constraint controls and exclude rest metarig from render.
for o in s.objects:
 if o.type=='ARMATURE' and o!=rig:o.hide_render=True;o.hide_set(True)
rig.animation_data_create();s.render.fps=24;s.render.fps_base=1
pb=rig.pose.bones
ctrl=['torso','hips','chest','neck','head']+['SEC-hair','SEC-skirt.L','SEC-skirt.R','SEC-backrobe']
for side in ['L','R']:
 ctrl += [f'{b}.{side}' for b in ['shoulder','upper_arm_fk','forearm_fk','hand_fk','foot_ik','toe_ik','thigh_ik_target']]
 for n in [f'thigh_parent.{side}',f'upper_arm_parent.{side}']:
  pb[n]['IK_Stretch']=0.0
 pb[f'thigh_parent.{side}']['IK_FK']=0.0;pb[f'thigh_parent.{side}']['pole_vector']=True;pb[f'upper_arm_parent.{side}']['IK_FK']=1.0
rig.update_tag();bpy.context.view_layer.update()
rest={n:pb[n].bone.matrix_local.copy() for n in ctrl}
# Store deformation rest matrices to compare limb positions after actual evaluation.
base={n:rig.data.bones[n].matrix_local.copy() for n in names}
ID=Quaternion((1,0,0,0));Z=Vector((0,0,1))
def update():bpy.context.view_layer.update()
def trans(n,p,q=None):
 b=pb[n];q=q if q is not None else b.matrix.to_quaternion();m=q.to_matrix().to_4x4();m.translation=Vector(p);b.matrix=m
 update()
def rotate(n,q):trans(n,pb[n].head,q)
def blend(q,amount):return ID.slerp(q,max(0,min(1,amount)))
def v(x):return Vector(tuple(float(k) for k in x))
def quat(x):return Quaternion(tuple(float(k) for k in x)).normalized()
def axis_dir(a,b):return (b-a).normalized()
def reset():
 for n in ctrl:
  b=pb[n];b.rotation_mode='QUATERNION';b.matrix_basis.identity()
 update()
def angle_q(src,n,t,heading):return heading@quat(src['quat'][t,src['I'][n]])@quat(src['quat'][0,src['I'][n]]).inverted()@heading.inverted()
def point(src,n,t):return v(src['pos'][t,src['I'][n]])
def global_limb(src,n,child,t,target,heading,amount):
 # Source T-pose calibration explicitly maps target A-pose segment to source T-pose.
 # This is not merely copying local Euler channels.
 tr=rest[target].to_quaternion();td=tr@Vector((0,1,0));sd=heading@axis_dir(point(src,n,0),point(src,child,0));cal=td.rotation_difference(sd)
 q=angle_q(src,n,t,heading)@cal@tr
 return tr.slerp(q,amount)
# R16 rest is A-pose; hand wrist rotation relative to forearm is retained at bounded amount.
def wrist(src,side,t,heading,amount):
 cap='Left' if side=='L' else 'Right';fa='forearm_fk.'+side;ha='hand_fk.'+side
 s0=quat(src['quat'][0,src['I'][cap+'ForeArm']]).inverted()@quat(src['quat'][0,src['I'][cap+'Hand']]);sc=quat(src['quat'][t,src['I'][cap+'ForeArm']]).inverted()@quat(src['quat'][t,src['I'][cap+'Hand']]);dq=sc@s0.inverted()
 # Converted local wrist delta in source forearm rest coordinates to target global frame.
 fs=heading@quat(src['quat'][0,src['I'][cap+'ForeArm']]);fg=fs@dq@fs.inverted();a=pb[fa].matrix.to_quaternion()@rest[fa].to_quaternion().inverted()
 return a@blend(fg,amount)@rest[ha].to_quaternion()
# Rest sole points: only the two central boot islands near the ground.
sole={};restank={}
for side,sg in [('L',1),('R',-1)]:
 ankle=Vector(base['DEF-foot.'+side].translation);restank[side]=ankle
 sel=(P[:,0]*sg>.035)&(P[:,0]*sg<.22)&(P[:,2]<-.92)&(P[:,1]<.10)&(P[:,1]>-.25)
 sole[side]=P[sel]-np.array(ankle);assert len(sole[side])>10
# motion receipts, source first frame = calibration only
spec=[('Walk','02_01',26,201,.84),('Run','02_03',8,168,.87),('Sword','02_08',715,895,1.0)]
results={};measure={};curves={}
for name,clip,lo,hi,arm_amount in spec:
 arr=np.load(out/'mocap'/(clip+'.npz'));src={k:arr[k] for k in arr.files};src['I']={n:i for i,n in enumerate(src['names'])};idx=src['I'];Psrc=src['pos'];hips=Psrc[:,idx['Hips']]
 # Heading is measured from the calibrated hip axis at clip start, with locomotion path as a secondary reference.
 h0=v(Psrc[lo-1,idx['LeftUpLeg']]-Psrc[lo-1,idx['RightUpLeg']]);h0.z=0;h0.normalize();forward=h0.cross(Z);theta=math.atan2(forward.x,-forward.y);heading=Quaternion(Z,-theta)
 scale=(base['DEF-thigh.L'].translation-base['DEF-foot.L'].translation).length / max(.001,np.linalg.norm(Psrc[0,idx['LeftUpLeg']]-Psrc[0,idx['LeftFoot']]))
 scale=float(np.clip(scale,3.2,4.2));inds=np.arange(lo-1,hi,5,dtype=int);nframes=len(inds);H0=v(hips[lo-1]);resthip=Vector(base['DEF-spine'].translation)
 # Source trajectories and source floor estimate from actual toe positions (calibration excluded).
 ground=float(np.percentile(np.concatenate([Psrc[1:,idx['LeftToeBase'],2],Psrc[1:,idx['RightToeBase'],2]]),8));frames=[]
 for k,t in enumerate(inds):
  root=heading@(point(src,'Hips',t)-H0)*scale
  root.z=(point(src,'Hips',t).z-point(src,'Hips',0).z)*scale
  feet={}
  for side,cap in [('L','Left'),('R','Right')]:
   f=point(src,cap+'Foot',t);to=point(src,cap+'ToeBase',t);h=point(src,cap+'UpLeg',t)
   # Limb proportions: global human root motion + target hip width + scaled foot displacement relative to each source hip.
   local=heading@(f-h)*scale;hiprel=heading@(h-point(src,'Hips',t))*scale
   xoff=base['DEF-thigh.'+side].translation.x-hiprel.x
   p=Vector((root.x+hiprel.x+xoff+local.x,root.y+hiprel.y+local.y+.02,0))
   dq=angle_q(src,cap+'Foot',t,heading);dq=blend(dq,.85)
   # Determine the lowest point of the rotated target boot, not an arbitrary ankle height.
   rot=np.array(dq.to_matrix());rel=sole[side]@rot.T;minz=rel[:,2].min();support=rel[rel[:,2]<=minz+.004].mean(0)
   lift=max(0.,min(to.z,f.z-.008)-ground)*scale
   if lift<.014:lift=0.
   p.z=-1.0+lift-minz
   kprev=max(1,t-2);knext=min(len(Psrc)-1,t+2);sv=np.linalg.norm((Psrc[knext,idx[cap+'ToeBase'],:2]-Psrc[kprev,idx[cap+'ToeBase'],:2])/(max(1,knext-kprev)/120))
   contact=(lift<.020 and sv<(.15 if name=='Run' else .09))
   # Knee pole is derived from the real measured knee plane.
   upper=(heading@(point(src,cap+'Leg',t)-h))*scale
   feet[side]={'p':p,'dq':dq,'support':v(support),'lift':lift,'contact':bool(contact),'knee':upper,'source_speed':float(sv)}
  frames.append({'root':root,'feet':feet,'src':int(t)})
 # Foot-lock correction in world space over detected contact segments. Preserve toe/heel roll.
 contacts={};
 for side in ['L','R']:
  a=0;locked=[]
  while a<nframes:
   if not frames[a]['feet'][side]['contact']:a+=1;continue
   b=a+1
   while b<nframes and frames[b]['feet'][side]['contact']:b+=1
   if b-a>=2:
    pos=[frames[i]['feet'][side]['p']+frames[i]['feet'][side]['support'] for i in range(a,b)];target=sum(pos,Vector())/len(pos)
    for i in range(a,b):
     f=frames[i]['feet'][side];f['p'].x=target.x-f['support'].x;f['p'].y=target.y-f['support'].y;f['p'].z=-1.-f['support'].z
    locked.append([a+1,b])
   a=b
  contacts[side]=locked
 action=bpy.data.actions.new('R17_'+name+'_CMU_'+clip);action.use_fake_user=True;rig.animation_data.action=action
 track=[];samples=[]
 for k,f in enumerate(frames):
  t=f['src'];reset();root=f['root'].copy();dq=angle_q(src,'Hips',t,heading)
  # Correct the pelvis height to stay within non-stretch leg reach.
  maxheight=10.
  for side in ['L','R']:
   hip=base['DEF-thigh.'+side].translation+Vector((root.x,root.y,0));ank=f['feet'][side]['p'];dist=(hip-ank);horizontal=math.hypot(dist.x,dist.y);limit=.559
   maxheight=min(maxheight,ank.z+math.sqrt(max(.04,limit*limit-horizontal*horizontal))-hip.z)
  root.z=min(root.z,maxheight);root.z=max(root.z,-.23)
  # Set body translation/orientation before IK and FK controls.
  trans('torso',rest['torso'].translation+root,blend(dq,.62)@rest['torso'].to_quaternion())
  # Chest and head global orientation follow real source upper-body turn, with chibi-safe amplitude.
  rotate('chest',blend(angle_q(src,'Spine1',t,heading),.60)@rest['chest'].to_quaternion())
  rotate('head',blend(angle_q(src,'Head',t,heading),.70)@rest['head'].to_quaternion())
  for side,cap in [('L','Left'),('R','Right')]:
   rotate('shoulder.'+side,blend(angle_q(src,cap+'Shoulder',t,heading),.42)@rest['shoulder.'+side].to_quaternion())
   ua='upper_arm_fk.'+side;fa='forearm_fk.'+side;ha='hand_fk.'+side
   rotate(ua,global_limb(src,cap+'Arm',cap+'ForeArm',t,ua,heading,arm_amount))
   rotate(fa,global_limb(src,cap+'ForeArm',cap+'Hand',t,fa,heading,arm_amount))
   rotate(ha,wrist(src,side,t,heading,.38))
   foot=f['feet'][side];target=foot['p'];qfoot=foot['dq']@rest['foot_ik.'+side].to_quaternion()
   trans('foot_ik.'+side,target,qfoot)
   hip=pb['DEF-thigh.'+side].head.copy();axis=target-hip;axis.normalize();knee=foot['knee'];plane=knee-axis*knee.dot(axis)
   if plane.length<.025:plane=Vector((0,-1,0))-axis*axis.dot(Vector((0,-1,0)))
   plane.normalize();pole=hip+axis*.24+plane*.60
   trans('thigh_ik_target.'+side,pole,rest['thigh_ik_target.'+side].to_quaternion())
  # Secondary motion is driven by actual root velocity/torso angular change, not a synthesized gait sine.
  prev=frames[max(0,k-1)]['root'];future=frames[min(nframes-1,k+1)]['root'];vel=(future-prev)*12
  for side,sg in [('L',1),('R',-1)]:
   b=pb['SEC-skirt.'+side];b.rotation_quaternion=Quaternion((1,0,0),max(-.18,min(.18,-vel.y*.15)))@Quaternion((0,0,1),max(-.12,min(.12,vel.x*.13*sg)))
  pb['SEC-backrobe'].rotation_quaternion=Quaternion((1,0,0),max(-.20,min(.20,-vel.y*.19)))
  pb['SEC-hair'].rotation_quaternion=Quaternion((1,0,0),max(-.17,min(.17,-vel.y*.13)))
  update()
  fr=k+1
  for n in ctrl:
   b=pb[n];b.keyframe_insert(data_path='rotation_quaternion',frame=fr,group=n);b.keyframe_insert(data_path='location',frame=fr,group=n);b.keyframe_insert(data_path='scale',frame=fr,group=n)
  # Measurements on evaluated Rigify deformation bones, not just targets.
  sample={'frame':fr,'src_frame':t+1,'root':list(root),'feet':{}}
  for side in ['L','R']:
   ankle=pb['DEF-foot.'+side].head.copy();target=f['feet'][side]['p'];actual_q=pb['DEF-foot.'+side].matrix.to_quaternion()@base['DEF-foot.'+side].to_quaternion().inverted();rot=np.array(actual_q.to_matrix());solepos=sole[side]@rot.T+np.array(ankle)
   sample['feet'][side]={'ik_target_error':(ankle-target).length,'sole_min_z':float(solepos[:,2].min()),'target':list(target),'evaluated_ankle':list(ankle),'contact':f['feet'][side]['contact']}
  track.append(sample)
 for fc in action.fcurves:
  for key in fc.keyframe_points:key.interpolation='LINEAR'
 results[name]={'action':action.name,'source':clip+'.bvh','source_range_120fps':[lo,hi],'frames':nframes,'fps':24,'scale':scale,'contact_intervals':contacts,'arm_pose_blend':arm_amount,'source_sha256':hashlib.sha256((out/'mocap'/(clip+'.bvh')).read_bytes()).hexdigest(),'root_motion':'preserved, scaled to leg length'}
 measure[name]=track
 print('RETARGET',name,nframes,'max IK error',max(x['feet'][side]['ik_target_error'] for x in track for side in ['L','R']),flush=True)
rig.animation_data.action=bpy.data.actions[results['Walk']['action']];s.frame_start=1;s.frame_end=results['Walk']['frames'];s.frame_set(1)
rig['status']='BOUND_MOCAP_PROTOTYPE_NOT_VISUALLY_ACCEPTED';rig['motion_source']='CMU Graphics Lab, BVH conversion by Bruce Hahne, source revision 09a07f54f3bbb58797325f009282d0b2048a2871';rig['rigify']='Native Rigify with FK arms / IK legs; secondary bones added; approximated anatomy under fused garment.'
s.render.film_transparent=True;s.render.image_settings.color_mode='RGBA';s.render.resolution_x=s.render.resolution_y=320;s.render.resolution_percentage=100;s.cycles.samples=8;s.cycles.use_denoising=False;s.render.use_persistent_data=True;s.camera.data.ortho_scale=2.60
bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(out/'CHIBI01_R17_Rigify_Mocap.blend'))
(out/'motion_receipt.json').write_text(json.dumps({'actions':results,'measurement':measure,'source_revision':'09a07f54f3bbb58797325f009282d0b2048a2871','status':'PROTOTYPE_NEEDS_VISUAL_ACCEPTANCE','model_geometry_changed':False,'mocap_data_used':True,'baked_actions':True,'sword_prop':False},indent=2))
