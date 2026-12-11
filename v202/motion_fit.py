"""V2.02: adapt R17 real motion to the independent REF03 body, in Blender.
Keep source action copies; measure actual sole surface, not only the ankle target.
"""
import bpy,numpy as np,sys,json
from pathlib import Path
from mathutils import Vector
out=Path(sys.argv[sys.argv.index('--')+1]);s=bpy.context.scene;r=bpy.data.objects['CHIBI01_R17_Rigify'];body=bpy.data.objects['V2_Body_Suit'];r.data.pose_position='POSE'
source=json.loads((out/'motion_source.json').read_text());P=np.array([v.co[:] for v in body.data.vertices]);groups={g.index:g.name for g in body.vertex_groups}
mask={}
for side,sign in [('L',1),('R',-1)]:
    ww=np.array([sum(g.weight for g in v.groups if groups[g.group] in ('DEF-foot.'+side,'DEF-toe.'+side)) for v in body.data.vertices]);mask[side]=(P[:,0]*sign>0)&(P[:,2]<-.87)&(ww>.48)
    assert mask[side].sum()>15
print('SOLE_VERTICES', {k:int(v.sum()) for k,v in mask.items()},flush=True)
def evalbody():
    bpy.context.view_layer.update();e=body.evaluated_get(bpy.context.evaluated_depsgraph_get());m=e.to_mesh();a=np.empty(len(m.vertices)*3,np.float32);m.vertices.foreach_get('co',a);e.to_mesh_clear();return a.reshape(-1,3)
def meas(v,contact):
    return {k:{'min_z':float(v[mk,2].min()),'contact':bool(contact[k])} for k,mk in mask.items()}
def move(name,delta):
    b=r.pose.bones[name];m=b.matrix.copy();m.translation+=Vector(delta);b.matrix=m
    bpy.context.view_layer.update()
receipt={}
for name,clip in [('Walk','02_01'),('Run','02_03'),('Sword','02_08')]:
    old=bpy.data.actions['R17_'+name+'_CMU_'+clip];new=old.copy();new.name='V202_'+name+'_CMU_'+clip;new.use_fake_user=True;r.animation_data.action=new
    n=int(old.frame_range[1]);info=source['measurement'][name];records=[];offsets=[]
    for fr in range(1,n+1):
        s.frame_set(fr);contacts={k:info[fr-1]['feet'][k]['contact'] for k in mask};v=evalbody();before=meas(v,contacts);start={k:r.pose.bones['foot_ik.'+k].matrix.copy() for k in mask}
        # Iterative vertical IK fit with actual deformed sole points. Keep original horizontal target and motion.
        for _ in range(4):
            v=evalbody()
            for side,mk in mask.items():
                z=float(v[mk,2].min());goal=-.998
                err=goal-z
                if not contacts[side]:err=max(0,err)
                if abs(err)<.0006:continue
                delta=float(np.clip(err,-.045,.045));move('foot_ik.'+side,(0,0,delta));v=evalbody()
        v=evalbody();after=meas(v,contacts)
        d={k:float((r.pose.bones['foot_ik.'+k].matrix.translation-start[k].translation).z) for k in mask}
        for k in mask:r.pose.bones['foot_ik.'+k].keyframe_insert(data_path='location',frame=fr,group='foot_ik.'+k)
        records.append({'frame':fr,'before':before,'after':after,'delta_z':d})
    for fc in new.fcurves:
        for kp in fc.keyframe_points:kp.interpolation='LINEAR'
    # Reevaluate final curves, including all frames, rather than reporting transient pose states.
    for rec in records:
        s.frame_set(rec['frame']);v=evalbody();rec['after']=meas(v,{k:rec['before'][k]['contact'] for k in mask});rec['min_body_z']=float(v[:,2].min())
    def errors(which):
        contact=[abs(rec[which][k]['min_z']+1) for rec in records for k in mask if rec[which][k]['contact']]
        penetration=[max(0,-1-rec[which][k]['min_z']) for rec in records for k in mask]
        return {'contact_mean_abs':float(np.mean(contact)),'contact_max_abs':max(contact),'worst_penetration':max(penetration),'penetrating_samples_gt_0.005':sum(v>.005 for v in penetration)}
    receipt[name]={'frames':n,'source_action':old.name,'new_action':new.name,'before':errors('before'),'after':errors('after'),'min_body_z':min(x['min_body_z'] for x in records),'max_ik_z_delta':max(abs(x['delta_z'][k]) for x in records for k in mask),'samples':records};print('BODY_FIT',name,receipt[name]['before'],receipt[name]['after'],flush=True)
r.animation_data.action=bpy.data.actions[receipt['Walk']['new_action']];s.frame_set(1);s.frame_start=1;s.frame_end=36
(out/'body_motion_fit.json').write_text(json.dumps(receipt,indent=2));bpy.ops.wm.save_as_mainfile(filepath=str(out/'V202_BodyMotion.blend'))
