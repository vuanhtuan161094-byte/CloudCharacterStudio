"""Measure evaluated rig and mesh; no artistic pass claim."""
import bpy,numpy as np,sys,json,math
from pathlib import Path
out=Path(sys.argv[sys.argv.index('--')+1]);s=bpy.context.scene;r=bpy.data.objects['CHIBI01_R17_Rigify'];data=json.loads((out/'motion_receipt.json').read_text());D=np.load(out/'bind_input.npz');W=np.load(out/'weights.npz');obs=[bpy.data.objects[n] for n in D['sizes']];inv=W['inv'];P=W['positions'];F=inv[D['faces']];_,srcidx=np.unique(inv,return_index=True);E=np.unique(np.sort(np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]),axis=1),axis=0);E=E[E[:,0]!=E[:,1]];L0=np.linalg.norm(P[E[:,0]]-P[E[:,1]],axis=1);good=L0>.004
report={};deform=[b for b in r.pose.bones if b.bone.use_deform]
for name,info in data['actions'].items():
 r.animation_data.action=bpy.data.actions[info['action']];records=[];n=info['frames'];contact_prev={};errs=[]
 for fr in range(1,n+1):
  s.frame_set(fr);bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get();vv=[]
  for o in obs:
   e=o.evaluated_get(dg);m=e.to_mesh();a=np.empty(len(m.vertices)*3,dtype=np.float32);m.vertices.foreach_get('co',a);vv.append(a.reshape(-1,3));e.to_mesh_clear()
  V=np.concatenate(vv);p=V[srcidx];seam=np.linalg.norm(V-p[inv],axis=1).max();l=np.linalg.norm(p[E[:,0]]-p[E[:,1]],axis=1);rat=l[good]/L0[good];sc=np.array([b.matrix.to_scale()[:] for b in deform]);rec={'frame':fr,'max_shared_vertex_gap':float(seam),'edge_ratio_p99':float(np.percentile(rat,99)),'edges_over_double_pct':float((rat>2).mean()*100),'max_deform_scale':float(sc.max()),'min_mesh_z':float(p[:,2].min())}
  records.append(rec)
 report[name]={'frames':n,'max_shared_vertex_gap':max(x['max_shared_vertex_gap'] for x in records),'max_edge_ratio_p99':max(x['edge_ratio_p99'] for x in records),'max_edges_over_double_pct':max(x['edges_over_double_pct'] for x in records),'max_deform_scale':max(x['max_deform_scale'] for x in records),'min_mesh_z':min(x['min_mesh_z'] for x in records),'per_frame':records}
 print('AUDIT',name,{k:v for k,v in report[name].items() if k!='per_frame'},flush=True)
report['driver_count']=len(r.animation_data.drivers);report['drivers_invalid']=sum(not f.driver.is_valid for f in r.animation_data.drivers);(out/'deformation_audit.json').write_text(json.dumps(report,indent=2))
