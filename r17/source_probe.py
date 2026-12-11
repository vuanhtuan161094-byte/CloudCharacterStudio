import bpy, numpy as np, sys,json
from pathlib import Path
out=Path(sys.argv[sys.argv.index('--')+1]);s=bpy.context.scene
names=['Hips','LeftUpLeg','LeftLeg','LeftFoot','LeftToeBase','RightUpLeg','RightLeg','RightFoot','RightToeBase','LowerBack','Spine','Spine1','Neck','Neck1','Head','LeftShoulder','LeftArm','LeftForeArm','LeftHand','RightShoulder','RightArm','RightForeArm','RightHand']
for file in sorted((out/'mocap').glob('*.bvh')):
 bpy.ops.import_anim.bvh(filepath=str(file),global_scale=.01,frame_start=1,use_fps_scale=False,update_scene_fps=True,axis_forward='-Z',axis_up='Y');r=bpy.context.object;n=round(r.animation_data.action.frame_range[1]);frames=np.arange(1,n+1);P=[];Q=[]
 for f in frames:
  s.frame_set(int(f));P.append([(r.matrix_world@r.pose.bones[k].head)[:] for k in names]);Q.append([(r.matrix_world@r.pose.bones[k].matrix).to_quaternion()[:] for k in names])
 np.savez_compressed(out/'mocap'/(file.stem+'.npz'),pos=np.array(P),quat=np.array(Q),names=np.array(names),fps=s.render.fps)
 print('SOURCE',file.stem,n,flush=True);bpy.data.objects.remove(r,do_unlink=True)
