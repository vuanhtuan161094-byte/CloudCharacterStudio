"""Small motion collision gate; measure selected poses, not entire continuous motion."""
import bpy,json,sys
from pathlib import Path
from mathutils.bvhtree import BVHTree
out=Path(sys.argv[sys.argv.index('--')+1]);s=bpy.context.scene;r=bpy.data.objects['CHIBI01_R17_Rigify'];body=bpy.data.objects['V2_Body_Suit'];r.data.pose_position='POSE'
mods=[o for o in s.objects if o.type=='MESH' and o.name.startswith(('V203_Pattern_','V202_Sleeve_','V202_Corset','V203_Hair_tails','V203_Shoulder_','V203_FittedBoot_'))]
# Fitted boots intentionally closely follow the skin shell; report separately.
res={}
for name,clip in [('Walk','02_01'),('Run','02_03'),('Sword','02_08')]:
 a=bpy.data.actions['V203_'+name+'_CMU_'+clip];r.animation_data.action=a;n=int(a.frame_range[1]);rows=[]
 for fr in [1,n//2,n]:
  s.frame_set(fr);bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get();bt=BVHTree.FromObject(body,dg);trees={o.name:BVHTree.FromObject(o,dg) for o in mods};pairs={k:len(bt.overlap(t)) for k,t in trees.items()};sleeve=[k for k in trees if k.startswith('V202_Sleeve_')];cross=sum(len(trees[k].overlap(trees['V202_Corset'])) for k in sleeve);rows.append({'frame':fr,'body_face_pair_overlap':pairs,'sleeve_corset_pairs':cross})
 res[name]=rows
 print('COLLISION',name,[(x['frame'],sum(v for k,v in x['body_face_pair_overlap'].items() if 'Boot' not in k),x['sleeve_corset_pairs']) for x in rows],flush=True)
(out/'pose_collision_audit.json').write_text(json.dumps(res,indent=2))
