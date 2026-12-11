"""R13: shallow, closed gold relief from observed R12 gold masks. Preserve base GLB bytes."""
import argparse,json,struct,hashlib,math
from pathlib import Path
import numpy as np,cv2,trimesh
from scipy.ndimage import distance_transform_edt,gaussian_filter
from PIL import Image
p=argparse.ArgumentParser();p.add_argument('--base',type=Path,required=True);p.add_argument('--projection',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(exist_ok=True,parents=True)
D=np.load(a.projection);v=D['v'];q=D['q'];depth=D['z'];ids=D['ids'];mask=D['mask'];regions=json.loads(str(D['regions']));colors=D['colors'];prob=D['prob'];s=(q[:,0].max()-q[:,0].min())/(v[:,0].max()-v[:,0].min());xc=float((v[:,0]-q[:,0]/s).mean());yc=float((v[:,1]+q[:,1]/s).mean())
# Original GLB and all existing accessors, materials, nodes and geometry are untouched.
b=a.base.read_bytes();length=struct.unpack_from('<I',b,12)[0];doc=json.loads(b[20:20+length]);bin0=b[28+length:];blob=bytearray(bin0);n0=len(doc['nodes']);old_doc=json.loads(json.dumps(doc));doc['asset']['generator']='CHIBI01 R13 conformal ornament relief; original R12 mesh locked'
def access(x,kind,comp=5126,target=34962):
 x=np.ascontiguousarray(x,dtype='<f4' if comp==5126 else '<u4');blob.extend(b'\0'*((-len(blob))%4));off=len(blob);blob.extend(x.tobytes());bv=len(doc['bufferViews']);doc['bufferViews'].append({'buffer':0,'byteOffset':off,'byteLength':x.nbytes,'target':target});ac={'bufferView':bv,'componentType':comp,'count':len(x),'type':kind}
 if kind=='VEC3':ac.update(min=x.min(0).tolist(),max=x.max(0).tolist())
 ai=len(doc['accessors']);doc['accessors'].append(ac);return ai

def add_material(name,c,metal,rough,coat=0):
 mat={'name':name,'pbrMetallicRoughness':{'baseColorFactor':[*c,1.0],'metallicFactor':metal,'roughnessFactor':rough},'doubleSided':False}
 if coat:mat['extensions']={'KHR_materials_clearcoat':{'clearcoatFactor':coat,'clearcoatRoughnessFactor':.23}}
 doc['materials'].append(mat);return len(doc['materials'])-1

def lin(c):return np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)

def add(name,vs,fs,mi,smooth=True,vertex_color=None):
 m=trimesh.Trimesh(vs,fs,process=False);m.fix_normals();assert m.is_watertight and m.is_winding_consistent and m.volume>0, name
 if smooth:
  vs=m.vertices;fs=m.faces;ns=m.vertex_normals
 else:
  vs=m.vertices[m.faces].reshape(-1,3);fs=np.arange(len(vs),dtype=np.uint32).reshape(-1,3);ns=np.repeat(m.face_normals,3,axis=0)
 attrs={'POSITION':access(vs,'VEC3'),'NORMAL':access(ns,'VEC3')}
 if vertex_color is not None:
  attrs['COLOR_0']=access(vertex_color,'VEC3')
 prim={'attributes':attrs,'indices':access(fs.ravel(),'SCALAR',5125,34963),'material':mi,'mode':4};doc['meshes'].append({'name':name,'primitives':[prim]});doc['nodes'].append({'name':name,'mesh':len(doc['meshes'])-1});doc['scenes'][doc.get('scene',0)]['nodes'].append(len(doc['nodes'])-1)
 return {'name':name,'vertices':len(m.vertices),'faces':len(m.faces),'watertight':bool(m.is_watertight),'volume':float(m.volume)}
# Keep new gold color subdued; existing gold reference colors remain directly under it.
gold=add_material('R13 | warm antique gold relief',lin(np.array([.90,.73,.48])).tolist(),.38,.42,.06)
gemmat=add_material('R13 | faceted violet crystal',lin(np.array([.55,.30,.86])).tolist(),.18,.24,.35)
# Every patch uses only gold pixels surviving the color/geometry mask. No cloth, face or silhouette reconstruction.
recs=[];rejected=[]
for name,(x0,y0,x1,y1) in regions.items():
 m=mask[y0:y1,x0:x1]>0;z=depth[y0:y1,x0:x1];valid=(ids[y0:y1,x0:x1]>=0)&m;m &= valid
 # Work with individual connected patches, protect local depth breaks, and avoid thin slivers.
 num,lab,stats,cent=cv2.connectedComponentsWithStats(m.astype('uint8'),connectivity=4)
 for k in range(1,num):
  if stats[k,cv2.CC_STAT_AREA]<24:continue
  mk=lab==k;H,W=mk.shape;yy,xx=np.where(mk);key=np.full((H,W),-1,np.int32);key[yy,xx]=np.arange(len(yy));fs=[]
  for iy,ix in zip(yy,xx):
   if iy+1>=H or ix+1>=W:continue
   sq=[(iy,ix),(iy,ix+1),(iy+1,ix+1),(iy+1,ix)]
   for inds in [(0,2,1),(0,3,2)]:
    pts=[sq[j] for j in inds]
    if all(mk[t] for t in pts) and np.ptp([z[t] for t in pts])<.017:fs.append([key[t] for t in pts])
  if len(fs)<20:continue
  fs=np.array(fs,np.int32);used,inv=np.unique(fs.ravel(),return_inverse=True);fs=inv.reshape(-1,3);yy=yy[used];xx=xx[used];# orientation top +z
  zz=z[yy,xx].astype(float);dt=distance_transform_edt(mk)[yy,xx];peak=min(0.0052,0.0023+float(dt.max())*.00025);lift=.0012+(peak-.0012)*np.clip(dt/4,0,1)
  top=np.column_stack([(xx+x0)/s+xc,yc-(yy+y0)/s,zz+lift]);bottom=top.copy();bottom[:,2]=zz-.0013
  # Split disconnected face fans at boundary pinch vertices before building closed shells.
  tm=trimesh.Trimesh(top,fs,process=False)
  components=trimesh.graph.connected_components(tm.face_adjacency,nodes=np.arange(len(fs)),min_len=1)
  for idx,fc in enumerate(components):
   if len(fc)<20:continue
   faces0=fs[fc];uu,ii=np.unique(faces0.ravel(),return_inverse=True);faces=ii.reshape(-1,3).copy();tops=top[uu].tolist();bots=bottom[uu].tolist()
   # A single vertex may belong to several edge-disconnected fans; duplicate such vertices.
   nvert=len(tops);incident=[[] for _ in range(nvert)]
   for fi,tri in enumerate(faces):
    for vi in tri:incident[vi].append(fi)
   for vi,inc in enumerate(incident):
    if len(inc)<2:continue
    neigh={fi:set() for fi in inc};edge_faces={}
    for fi in inc:
     for nb in faces[fi]:
      if nb!=vi:edge_faces.setdefault(int(nb),[]).append(fi)
    for fids in edge_faces.values():
     for fi in fids:neigh[fi].update(fids)
    todo=set(inc);fans=[]
    while todo:
     queue=[todo.pop()];fan=[]
     while queue:
      fi=queue.pop();fan.append(fi);adj=neigh[fi]&todo;todo-=adj;queue.extend(adj)
     fans.append(fan)
    for fan in fans[1:]:
     nv=len(tops);tops.append(tops[vi]);bots.append(bots[vi]);fi=np.asarray(fan);ff=faces[fi];ff[ff==vi]=nv;faces[fi]=ff
   ed=np.concatenate([faces[:,[0,1]],faces[:,[1,2]],faces[:,[2,0]]]);keyedge=np.sort(ed,axis=1);_,eidx,counts=np.unique(keyedge,axis=0,return_index=True,return_counts=True);bound=ed[eidx[counts==1]];N=len(tops)
   if (counts>2).any() or len(bound)<3:continue
   side=np.concatenate([np.column_stack([bound[:,1],bound[:,0],bound[:,0]+N]),np.column_stack([bound[:,1],bound[:,0]+N,bound[:,1]+N])]);vss=np.asarray(tops+bots);fss=np.concatenate([faces,faces[:,::-1]+N,side]);msh=trimesh.Trimesh(vss,fss,process=False);msh.fix_normals()
   if not msh.is_watertight or not msh.is_winding_consistent or msh.volume<=0:rejected.append([name,k,idx,'invalid closed patch']);continue
   if len(msh.faces)<40 or msh.volume<1e-9:continue
   recs.append(add(f'R13 | {name} gold relief {k:02d}.{idx+1}',msh.vertices,msh.faces,gold))
# Three visible gemstone diamonds: positions from actual front close-ups; right ankle mostly occluded, left as original.
for name,cx,cy,rx,ry in [('Waist crystal',540,551,6.0,7.0),('Left knee crystal',506,775,7.0,9.0),('Left ankle crystal',493,913,7.0,9.0)]:
 # Clip candidate to observed violet region and visibility. Small inset: leaves existing gold border unchanged.
 cz=depth[cy,cx];accepted=False
 for scale in [1.,.85,.70,.55]:
  ring=np.array([[cx,cy-ry*scale],[cx+rx*scale,cy],[cx,cy+ry*scale],[cx-rx*scale,cy]],float);px=np.rint(ring[:,0]).astype(int);py=np.rint(ring[:,1]).astype(int);zs=depth[py,px]
  if ids[cy,cx]>=0 and np.all(ids[py,px]>=0) and np.max(np.abs(zs-cz))<.024:
   accepted=True;break
 if not accepted:rejected.append([name,'depth discontinuity']);continue
 ccol=colors[cy,cx].astype(float)
 if ccol[2]<ccol[0]+5 or ccol[2]<ccol[1]+15:rejected.append([name,'not purple']);continue
 x=ring[:,0]/s+xc;y=yc-ring[:,1]/s;outer=np.column_stack([x,y,zs+.0021]);mid=np.array([cx/s+xc,yc-cy/s,cz+.0055]);lower=outer.copy();lower[:,2]=zs-.0020;vs=np.vstack([outer,mid,lower]);fs=[]
 for i in range(4):
  j=(i+1)%4;fs.extend([(i,j,4),(i,i+5,j+5),(i,j+5,j)])
 fs.extend([(5,7,6),(5,8,7)]);recs.append(add('R13 | '+name,vs,np.array(fs),gemmat,smooth=False))
# Verify original 6 mesh/accessor/material definitions are byte-equivalent, not modified or decimated.
for k in ['meshes','materials','accessors','bufferViews','nodes','images','textures','samplers']:
 assert doc[k][:len(old_doc[k])]==old_doc[k],k
assert bytes(blob[:len(bin0)])==bin0
blob.extend(b'\0'*((-len(blob))%4));doc['buffers'][0]['byteLength']=len(blob);j=json.dumps(doc,separators=(',',':')).encode();j+=b' '*((-len(j))%4);out=a.out/'CHIBI01_R13_master.glb';out.write_bytes(struct.pack('<III',0x46546c67,2,28+len(j)+len(blob))+struct.pack('<II',len(j),0x4e4f534a)+j+struct.pack('<II',len(blob),0x004e4942)+blob)
receipt={'status':'REAL_ORNAMENT_RELIEF_CANDIDATE','source_sha256':hashlib.sha256(b).hexdigest(),'sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'base_meshes_unchanged':len(old_doc['meshes']),'original_binary_prefix_unchanged':True,'base_triangles':sum(old_doc['accessors'][pr['indices']]['count']//3 for m in old_doc['meshes'] for pr in m['primitives']),'new_meshes':len(recs),'added_triangles':sum(x['faces'] for x in recs),'new_parts':recs,'rejected':rejected,'limit':'Frontal conformal relief on existing visible gold motifs; not fully reconstructed crown or boots. No new inferred rear geometry. Shell bases deliberately overlap original gold surface to seat them.'};(a.out/'manifest.json').write_text(json.dumps(receipt,indent=2));print(json.dumps({k:v for k,v in receipt.items() if k not in ['new_parts','rejected']},indent=2));print('rejected',rejected)
