"""V203: bounded horizontal contact correction using evaluated sole mesh.
Keep V202 actions unchanged; copy and accept only if measured drift decreases and floor is retained."""
import bpy, numpy as np, json, sys
from pathlib import Path
from mathutils import Vector
out=Path(sys.argv[sys.argv.index('--')+1]);s=bpy.context.scene;r=bpy.data.objects['CHIBI01_R17_Rigify'];body=bpy.data.objects['V2_Body_Suit'];r.data.pose_position='POSE'
source=json.loads((out/'motion_source.json').read_text());P=np.array([v.co[:] for v in body.data.vertices]);gn={g.index:g.name for g in body.vertex_groups};masks={}
for side,sgn in [('L',1),('R',-1)]:
 w=np.array([sum(g.weight for g in v.groups if gn[g.group] in ('DEF-foot.'+side,'DEF-toe.'+side)) for v in body.data.vertices]);masks[side]=(P[:,0]*sgn>0)&(P[:,2]<-.87)&(w>.48)
# Disable evaluation of unrelated clothing during body fitting only, restore all settings on save.
hidden=[]
for o in s.objects:
 if o.type=='MESH' and o!=body and not o.name.startswith('WGT'):
  for m in o.modifiers:
   if m.show_viewport:hidden.append(m);m.show_viewport=False

def evalbody():
 bpy.context.view_layer.update();e=body.evaluated_get(bpy.context.evaluated_depsgraph_get());me=e.to_mesh();a=np.empty(len(me.vertices)*3,np.float32);me.vertices.foreach_get('co',a);e.to_mesh_clear();return a.reshape(-1,3)
def anchor(v,side):
 p=v[masks[side]];i=np.argsort(p[:,2])[:max(4,min(12,len(p)//10))];return np.r_[p[i,:2].mean(0),p[:,2].min()]
def scan(a,n):
 r.animation_data.action=a;res=[]
 for fr in range(1,n+1):s.frame_set(fr);v=evalbody();res.append([anchor(v,side) for side in ('L','R')])
 return np.array(res)
def intervals(c):
 q=np.flatnonzero(np.diff(np.r_[False,c,False]));return list(zip(q[::2],q[1::2]))
def stats(A,C):
 dr=[]
 for i in range(2):
  for l,h in intervals(C[:,i]):
   if h-l>1:dr.extend(np.linalg.norm(A[l:h,i,:2]-np.mean(A[l:h,i,:2],axis=0),axis=1))
 return {'contact_xy_mean_deviation':float(np.mean(dr)) if dr else 0.,'contact_z_mean_abs':float(np.abs(A[:,:,2][C]+1).mean()),'lowest_sole_z':float(A[:,:,2].min())}
def move(side,delta):
 p=r.pose.bones['foot_ik.'+side];m=p.matrix.copy();m.translation+=Vector(delta);p.matrix=m;bpy.context.view_layer.update()
receipts={}
for name,clip in [('Walk','02_01'),('Run','02_03'),('Sword','02_08')]:
 a=bpy.data.actions['V202_'+name+'_CMU_'+clip];n=int(a.frame_range[1]);C=np.array([[source['measurement'][name][j]['feet'][side]['contact'] for side in ('L','R')] for j in range(n)],bool);base=scan(a,n);orig=stats(base,C);delta=np.zeros((n,2,2))
 for i in range(2):
  for l,h in intervals(C[:,i]):
   if h-l<2:continue
   target=np.median(base[l:h,i,:2],axis=0);d=target-base[l:h,i,:2];length=np.linalg.norm(d,axis=1);d*=np.minimum(1,.045/np.maximum(length,1e-9))[:,None];delta[l:h,i]=d
 # Limit abrupt transition at ends of stance and fade in adjacent noncontact frames.
 padded=np.pad(delta,((1,1),(0,0),(0,0)),mode='edge');delta=.16*padded[:-2]+.68*padded[1:-1]+.16*padded[2:]
 new=a.copy();new.name='V203_'+name+'_CMU_'+clip;new.use_fake_user=True;r.animation_data.action=new
 for j in range(n):
  fr=j+1;s.frame_set(fr);bpy.context.view_layer.update()
  for i,side in enumerate(('L','R')):move(side,(*delta[j,i],0.))
  # Keep prior vertical contact target. Re-evaluate after horizontal movement.
  for _ in range(3):
   v=evalbody()
   for i,side in enumerate(('L','R')):
    z=anchor(v,side)[2];dz=-.998-z
    if not C[j,i]:dz=max(0.,dz)
    if abs(dz)>.0006:move(side,(0,0,float(np.clip(dz,-.045,.045))));v=evalbody()
  for side in ('L','R'):r.pose.bones['foot_ik.'+side].keyframe_insert(data_path='location',frame=fr,group='foot_ik.'+side)
 for fc in new.fcurves:
  for kp in fc.keyframe_points:kp.interpolation='LINEAR'
 after=stats(scan(new,n),C);ok=after['contact_xy_mean_deviation']<orig['contact_xy_mean_deviation'] and after['lowest_sole_z']>=min(-1.002,orig['lowest_sole_z']-.001) and after['contact_z_mean_abs']<=orig['contact_z_mean_abs']+.002
 receipts[name]={'frames':n,'source':a.name,'candidate':new.name,'before':orig,'after':after,'accepted':bool(ok),'max_horizontal_target_adjustment':float(np.linalg.norm(delta,axis=2).max()),'metric':'XY deviation of lowest sole samples within mocap stance intervals, not proof of exact physical foot contact'}
 print('CONTACT',name,receipts[name],flush=True)
 if not ok:r.animation_data.action=a;bpy.data.actions.remove(new);receipts[name]['candidate']=a.name
for m in hidden:m.show_viewport=True
r.animation_data.action=bpy.data.actions[receipts['Walk']['candidate']];s.frame_set(1);bpy.context.view_layer.update();(out/'contact_fit.json').write_text(json.dumps(receipts,indent=2));bpy.ops.wm.save_as_mainfile(filepath=str(out/'CHIBI01_V203_Premium_Foundation.blend'))
