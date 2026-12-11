"""V2.03: visible R14 art donor modules on independent V2 body, native Blender.
Cutouts are not complete physical separation or new head sculpt."""
import bpy,numpy as np,math,json,sys
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
from mathutils.geometry import barycentric_transform
args=sys.argv[sys.argv.index('--')+1:];out=Path(args[0]);donorfile=args[1];out.mkdir(parents=True,exist_ok=True)
s=bpy.context.scene;r=bpy.data.objects['CHIBI01_R17_Rigify'];body=bpy.data.objects['V2_Body_Suit'];proxy=bpy.data.objects['V2_Head_PROXY_not_art'];corset=bpy.data.objects['V202_Corset']
saved=r.animation_data.action;r.animation_data.action=None;r.data.pose_position='REST';s.frame_set(1);bpy.context.view_layer.update()
body_original=np.array([v.co[:] for v in body.data.vertices])
names=['Skin and face','Pearl lavender hair','Violet silk','Dark armor','Antique gold','Amethyst ornament']
with bpy.data.libraries.load(donorfile,link=False) as (src,dst):dst.objects=names
srcs=dst.objects;mats=[o.data.materials[0] for o in srcs]
col=bpy.data.collections.new('V203 | independent visible art surfaces');s.collection.children.link(col)
parts={k:{'verts':[],'faces':[],'uv':[],'mi':[]} for k in ['Face','Hair cap','Hair tails','Crown','Shoulder L','Shoulder R','Skirt outer L','Skirt outer R','Skirt rear','Boot L','Boot R']}
def classify(x,y,z,mi):
 if z>.207 or (z>.147 and abs(x)<.15 and y<-.06):
  if z>.755 and mi in (3,4,5):return 'Crown'
  if mi==0 and z<.62 and y<.08 and abs(x)<.32:return 'Face'
  if z<.32 and y>.10:return 'Hair tails'
  return 'Hair cap'
 if z>-.29 and y>.145 and (abs(x)>.19 or y>.245) and mi in (1,2):return 'Hair tails'
 if z>.015 and abs(x)>.26 and mi==1:return 'Hair tails'
 if -.025<z<=.16 and .115<abs(x)<.37 and -.25<y<.105 and mi in (3,4,5):return 'Shoulder L' if x>0 else 'Shoulder R'
 # Boots occupy the leg core; leave the surrounding skirt surfaces independent.
 if z<-.57 and .022<abs(x)<.225 and -.205<y<.13 and mi!=0:return 'Boot L' if x>0 else 'Boot R'
 if -.984<z<-.23 and mi in (1,2,3,4,5):
  if z>-.35 and abs(x)>.36:return None
  if z<-.54 and abs(x)<.18 and -.18<y<.12:return None
  if z<-.42 and mi in (3,4,5) and abs(x)<.22 and -.18<y<.12:return None
  if y>.105:return 'Skirt rear'
  return 'Skirt outer L' if x>0 else 'Skirt outer R'
 return None
mapping={}
for mi,o in enumerate(srcs):
 v=np.array([o.matrix_world@vv.co for vv in o.data.vertices]);uv=o.data.uv_layers.active.data
 for p in o.data.polygons:
  ids=list(p.vertices);part=classify(*v[ids].mean(0),mi)
  if part is None:continue
  d=parts[part];idx=[]
  for vi in ids:
   key=(part,mi,vi)
   if key not in mapping:mapping[key]=len(d['verts']);d['verts'].append(v[vi].copy())
   idx.append(mapping[key])
  d['faces'].append(idx);d['uv'].append([tuple(uv[i].uv) for i in p.loop_indices]);d['mi'].append(mi)
def smooth(x,a,b):q=max(0,min(1,(x-a)/(b-a)));return q*q*(3-2*q)
headparts=('Face','Hair cap','Hair tails','Crown')
kd=KDTree(len(body.data.vertices));bn={g.index:g.name for g in body.vertex_groups}
for vv in body.data.vertices:kd.insert(vv.co,vv.index)
kd.balance()
def bootweights(p,side):
 acc={}
 for co,i,d in kd.find_n(Vector(p),6):
  for g in body.data.vertices[i].groups:
   n=bn[g.group]
   if n.startswith(('DEF-shin','DEF-foot','DEF-toe','DEF-thigh')) and ('.'+side) in n:acc[n]=acc.get(n,0)+g.weight/max(d,.004)**2
 if not acc:return [('DEF-foot.'+side,1.)]
 ww=sorted(acc.items(),key=lambda x:-x[1])[:4];tt=sum(v for n,v in ww);return [(n,v/tt) for n,v in ww]

def weights(part,p):
 x,y,z=p
 if part in headparts:
  w=.78*(1-smooth(z,-.14,.22))*smooth(y,.07,.20);return [('DEF-spine.006',1-w),('SEC-hair',w)]
 if part.startswith('Shoulder'):
  side=part[-1];w=smooth(abs(x),.12,.27)*.72;return [('DEF-spine.003',1-w),('DEF-upper_arm.'+side,w)]
 if part.startswith('Boot'):return bootweights(p,part[-1])
 # Shared weights on the adjoining panel boundaries, regardless of object classification.
 w=smooth(-z,.31,.69);back=smooth(y,.055,.17);side=smooth(x,-.08,.08)
 return [('DEF-spine',1-w),('SEC-backrobe',w*back),('SEC-skirt.L',w*(1-back)*side),('SEC-skirt.R',w*(1-back)*(1-side))]
mods=[]
for part,d in parts.items():
 if not d['faces']:continue
 V=np.array(d['verts'],float);orig=V.copy()
 if part in headparts:V[:,0]*=.94;V[:,1]=V[:,1]*.92+.017;V[:,2]=.19+(V[:,2]-.19)*.95+.025
 elif part.startswith('Shoulder'):V[:,0]*=.91;V[:,1]*=.80;V[:,2]+=.025
 elif part.startswith('Boot'):
  side=1 if part.endswith('L') else -1;V[:,0]=side*.104+(V[:,0]-side*.104)*1.10;V[:,1]*=1.06;V[:,2]=-.998+(V[:,2]+1)*.98
 else:
  # A continuous fitted waistband and wider free panels, with a softer taper toward the hem.
  fac=np.interp(V[:,2],[-1,-.53,-.23],[.88,.92,.84]);V[:,0]*=fac;V[:,1]*=.88;V[:,2]=-.28+(V[:,2]+.28)*.94
 me=bpy.data.meshes.new('V203 | '+part);me.from_pydata(V.tolist(),[],d['faces']);me.update();obj=bpy.data.objects.new('V203_'+part.replace(' ','_'),me);col.objects.link(obj)
 for m in mats:me.materials.append(m)
 uvl=me.uv_layers.new(name='R14 original donor UV')
 for p,uv,mi in zip(me.polygons,d['uv'],d['mi']):
  p.material_index=mi;p.use_smooth=True
  for li,xy in zip(p.loop_indices,uv):uvl.data[li].uv=xy
 wt=[weights(part,p) for p in orig];groups={n:obj.vertex_groups.new(name=n) for n in sorted({n for row in wt for n,w in row if w>0})}
 for i,row in enumerate(wt):
  for n,w in row:
   if w>1e-7:groups[n].add([i],w,'REPLACE')
 obj.parent=r;arm=obj.modifiers.new('V203 anatomical attachment','ARMATURE');arm.object=r;arm.use_deform_preserve_volume=True
 obj['status']='VISIBLE DONOR SURFACE PROOF, NOT COMPLETE PHYSICAL SEPARATION';obj['source']='R14 donor, not body';mods.append(obj);print('MODULE',part,len(V),len(d['faces']),flush=True)
proxy.hide_render=True;proxy.hide_viewport=True
m=bpy.data.materials.new('V203 | pale face-matched skin');m.use_nodes=True;b=m.node_tree.nodes.get('Principled BSDF');b.inputs['Base Color'].default_value=(.79,.51,.43,1);b.inputs['Roughness'].default_value=.68;b.inputs['Specular IOR Level'].default_value=.24
body.data.materials.append(m);skin_idx=len(body.data.materials)-1
b=body.data.materials[0].node_tree.nodes.get('Principled BSDF');b.inputs['Base Color'].default_value=(.095,.055,.19,1);b.inputs['Roughness'].default_value=.75
for f in body.data.polygons:
 x,y,z=f.center
 if z>.185 or (abs(x)>.425 and z>-.31):f.material_index=skin_idx
# Radial bake of the visible donor torso art onto the new independent corset UV.
vs=[];fs=[];texuv=[];fmat=[]
for mi,o in enumerate(srcs):
 if mi not in (2,3,4,5):continue
 off=len(vs);v=[o.matrix_world@vv.co for vv in o.data.vertices];vs.extend(v);uv=o.data.uv_layers.active.data
 for f in o.data.polygons:
  x,y,z=f.center
  if -.39<z<.15 and abs(x)<.25 and -.27<y<.225 and len(f.vertices)==3:
   fs.append(tuple(i+off for i in f.vertices));texuv.append([tuple(uv[i].uv) for i in f.loop_indices]);fmat.append(mi)
print('TORSO DONOR FACES',len(fs),flush=True);tree=BVHTree.FromPolygons(vs,fs,all_triangles=True)
images={}
for mi in set(fmat):
 im=next((n.image for n in mats[mi].node_tree.nodes if n.type=='TEX_IMAGE' and n.image),None)
 if im:
  a=np.empty(im.size[0]*im.size[1]*4,np.float32);im.pixels.foreach_get(a);images[mi]=a.reshape(im.size[1],im.size[0],4)
old=next(n.image for n in corset.data.materials[0].node_tree.nodes if n.type=='TEX_IMAGE' and n.image);N=512;old.scale(N,N);orig=np.empty(N*N*4,np.float32);old.pixels.foreach_get(orig);img=orig.reshape(N,N,4).copy();confidence=np.zeros((N,N),np.float32)
for j in range(N):
 t=1-(j+.5)/N
 for i in range(N):
  th=2*math.pi*(i+.5)/N;u=math.sin(th);v=-math.cos(th);front=max(0,-v);back=max(0,v);side=abs(u)
  hi=.060+.020*back-.045*front**4-.030*side**3;lo=-.318+.025*side;z=(1-t)*hi+t*lo;zd=.055+(z-.055)*1.10
  di=Vector((u,v,0));hit,n,k,dist=tree.ray_cast(Vector((0,.005,zd)),di,.31)
  if k is None or dist<.035 or fmat[k] not in images:continue
  p0,p1,p2=[vs[q] for q in fs[k]];uv0,uv1,uv2=[Vector((a,b,0)) for a,b in texuv[k]];p=barycentric_transform(hit,p0,p1,p2,uv0,uv1,uv2);tex=images[fmat[k]];hh,ww,_=tex.shape;xx=min(ww-1,max(0,int(p.x*ww)));yy=min(hh-1,max(0,int(p.y*hh)));rgb=tex[yy,xx,:3]
  if not np.isfinite(rgb).all():continue
  w=smooth(t,.035,.09)*(1-smooth(t,.92,.98))*(.70+.30*abs(n.dot(di)));img[j,i,:3]=img[j,i,:3]*(1-w)+rgb*w;confidence[j,i]=w
new=bpy.data.images.new('V203 donor-painted bodice',width=N,height=N,alpha=True);new.pixels.foreach_set(img.ravel());new.filepath_raw=str(out/'V203_bodice_paint.png');new.file_format='PNG';new.save();new.pack()
for n in corset.data.materials[0].node_tree.nodes:
 if n.type=='TEX_IMAGE':n.image=new
for o in srcs:bpy.data.objects.remove(o,do_unlink=True)
assert np.array_equal(body_original,np.array([v.co[:] for v in body.data.vertices]))
r.data.pose_position='POSE';r.animation_data.action=saved;s.frame_set(1);bpy.context.view_layer.update()
receipt={'status':'V203_ART_MODULES_PROOF_NOT_ACCEPTED','body_unchanged':True,'body_faces':len(body.data.polygons),'modules':[{'name':o.name,'vertices':len(o.data.vertices),'faces':len(o.data.polygons)} for o in mods],'corset_texture_size':[N,N],'corset_donor_coverage_pct':float(np.mean(confidence>.25)*100),'rig_drivers':len(r.animation_data.drivers),'head_not_new_sculpt':True,'skirt_boots_visible_cutouts_only':True,'limitations':['Source parts are visible surface cutouts; hidden surfaces not reconstructed','Hair and skirt lower portions require collision testing','Proxy head retained hidden','No new concept image or paid compute']}
(out/'art_receipt.json').write_text(json.dumps(receipt,indent=2));print('RECEIPT',json.dumps(receipt),flush=True)
bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(out/'CHIBI01_V203_Foundation.blend'))
