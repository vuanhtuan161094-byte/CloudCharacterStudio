"""Keep CHIBI01 rest geometry, remove proxy rig, retain generated Rigify and add secondary controls."""
import bpy, numpy as np, json, sys
from pathlib import Path
from mathutils import Vector
out=Path(sys.argv[sys.argv.index('--')+1]);out.mkdir(exist_ok=True,parents=True)
s=bpy.context.scene
old=bpy.data.objects['CHIBI01_R15_Rig'];rig=bpy.data.objects['CHIBI01_R16_CONTROL_PROBE'];rig.name='CHIBI01_R17_Rigify'
obs=[o for o in s.objects if o.type=='MESH' and o.parent==old]; assert len(obs)==6
for o in obs:
 mw=o.matrix_world.copy();o.parent=None;o.matrix_world=mw
 for mod in list(o.modifiers):
  if mod.type=='ARMATURE':o.modifiers.remove(mod)
 o.vertex_groups.clear()
bpy.data.objects.remove(old,do_unlink=True)
rig.animation_data.action=None;rig.hide_set(False);rig.show_in_front=True
bpy.ops.object.select_all(action='DESELECT');rig.select_set(True);bpy.context.view_layer.objects.active=rig
bpy.ops.object.mode_set(mode='EDIT');eb=rig.data.edit_bones
for name,h,t,p in [('SEC-hair',(0,.15,.37),(0,.28,-.22),'DEF-spine.006'),('SEC-skirt.L',(.12,.035,-.33),(.45,.06,-.85),'DEF-spine'),('SEC-skirt.R',(-.12,.035,-.33),(-.45,.06,-.85),'DEF-spine'),('SEC-backrobe',(0,.12,-.30),(0,.23,-.91),'DEF-spine')]:
 b=eb.new(name);b.head=h;b.tail=t;b.parent=eb[p];b.use_deform=True;b.use_connect=False
bpy.ops.object.mode_set(mode='OBJECT')
for side in ['L','R']:
 rig.pose.bones['thigh_parent.'+side]['IK_Stretch']=0.0
 rig.pose.bones['upper_arm_parent.'+side]['IK_Stretch']=0.0
 rig.pose.bones['upper_arm_parent.'+side]['IK_FK']=1.0
 rig.pose.bones['thigh_parent.'+side]['IK_FK']=0.0
 rig.pose.bones['thigh_parent.'+side]['pole_vector']=True
bpy.context.view_layer.update()
# Exact local vertices, weld UV/material duplicates for graph skinning only.
V=[];F=[];M=[];sizes=[];off=0
for i,o in enumerate(obs):
 a=np.empty(len(o.data.vertices)*3,dtype=np.float32);o.data.vertices.foreach_get('co',a);a=a.reshape(-1,3)
 f=np.array([p.vertices[:] for p in o.data.polygons],np.int32)
 V.append(a);F.append(f+off);M.append(np.full(len(a),i,np.int16));sizes.append((o.name,len(a)));off+=len(a)
V=np.concatenate(V);F=np.concatenate(F);M=np.concatenate(M)
names=[b.name for b in rig.data.bones if b.use_deform]
H=np.array([rig.data.bones[n].head_local[:] for n in names]);T=np.array([rig.data.bones[n].tail_local[:] for n in names])
np.savez_compressed(out/'bind_input.npz',vertices=V,faces=F,material=M,names=np.array(names),head=H,tail=T,sizes=np.array([n for n,c in sizes]),counts=np.array([c for n,c in sizes]))
rig['status']='R17_RIGIFY_SKINNING_IN_PROGRESS';rig['source']='R16 Rigify probe; R14/R15 rest geometry retained; body anatomy estimated from approved REF03 and assembled silhouettes'
s.frame_set(1);bpy.ops.wm.save_as_mainfile(filepath=str(out/'R17_control.blend'))
print('RIG17',len(names),len(V),len(F),sizes)
