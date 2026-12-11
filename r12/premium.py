"""R12: preserve R10 costume, selectively retain R11 facial correction and add material-specific finish."""
import os
os.environ['OPENBLAS_NUM_THREADS']='2';os.environ['OMP_NUM_THREADS']='2'
import argparse,json,math,hashlib,struct
from pathlib import Path
import numpy as np,trimesh,cv2
from scipy.ndimage import distance_transform_edt,binary_erosion,gaussian_filter1d
from PIL import Image,ImageDraw
from numba import njit
p=argparse.ArgumentParser();p.add_argument('--r10',type=Path,required=True);p.add_argument('--r11',type=Path,required=True);p.add_argument('--inputs',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();P=a.out;P.mkdir(parents=True,exist_ok=True);S=4096
names=['Skin and face','Pearl lavender hair','Violet silk','Dark armor','Antique gold','Amethyst ornament']
def log(*x):print(*x,flush=True)

def lin(c):return np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)

def srgb(c):return np.clip(np.where(c<=.0031308,12.92*c,1.055*np.maximum(c,0)**(1/2.4)-.055),0,1)

@njit(cache=True)
def rast(p,faces,w,h):
    depth=np.full((h,w),-1e10,np.float32);ids=np.full((h,w),-1,np.int32);uv=np.zeros((h,w,2),np.float32)
    for i in range(len(faces)):
        aa,b,c=faces[i];x0,y0,z0=p[aa];x1,y1,z1=p[b];x2,y2,z2=p[c];det=(x1-x0)*(y2-y0)-(x2-x0)*(y1-y0)
        if abs(det)<1e-8:continue
        for y in range(max(0,int(math.ceil(min(y0,y1,y2)))),min(h-1,int(math.floor(max(y0,y1,y2))))+1):
            for x in range(max(0,int(math.ceil(min(x0,x1,x2)))),min(w-1,int(math.floor(max(x0,x1,x2))))+1):
                u=((x-x0)*(y2-y0)-(x2-x0)*(y-y0))/det;t=((x1-x0)*(y-y0)-(x-x0)*(y1-y0))/det
                if u>=-1e-5 and t>=-1e-5 and u+t<=1.00001:
                    z=z0+u*(z1-z0)+t*(z2-z0)
                    if z>depth[y,x]:depth[y,x]=z;ids[y,x]=i;uv[y,x,0]=u;uv[y,x,1]=t
    return depth,ids,uv

def camera(v,angle,size=768,height=705):
    t=math.radians(angle);c=np.array([math.sin(t),0,math.cos(t)],np.float32);r=np.array([math.cos(t),0,-math.sin(t)],np.float32);q=np.column_stack([v@r,-v[:,1],v@c]);mid=(q[:,:2].max(0)+q[:,:2].min(0))/2;q[:,:2]=(q[:,:2]-mid)*(height/(q[:,1].max()-q[:,1].min()))+size/2;return q,c,r

def bounds(mask):
    y,x=np.where(mask);return x.min(),y.min(),x.max(),y.max()

def rows(mask):
    y=np.flatnonzero(mask.any(1));l=np.zeros(mask.shape[0]);r=l.copy()
    for i in y:
        x=np.flatnonzero(mask[i]);l[i]=x.min();r[i]=x.max()
    return [gaussian_filter1d(np.interp(np.arange(len(l)),y,q[y]),3) for q in [l,r]]

@njit(cache=True)
def atlas_rast(q,size):
    ids=np.full((size,size),-1,np.int32);ww=np.zeros((size,size,2),np.float32);conflicts=0
    for i in range(len(q)):
        x0,y0=q[i,0];x1,y1=q[i,1];x2,y2=q[i,2];det=(x1-x0)*(y2-y0)-(x2-x0)*(y1-y0)
        if abs(det)<1e-10:continue
        for y in range(max(0,int(math.ceil(min(y0,y1,y2)))),min(size-1,int(math.floor(max(y0,y1,y2))))+1):
            for x in range(max(0,int(math.ceil(min(x0,x1,x2)))),min(size-1,int(math.floor(max(x0,x1,x2))))+1):
                u=((x-x0)*(y2-y0)-(x2-x0)*(y-y0))/det;t=((x1-x0)*(y-y0)-(x-x0)*(y1-y0))/det
                if u>=-1e-5 and t>=-1e-5 and u+t<=1.00001:
                    if ids[y,x]>=0 and min(u,t,1-u-t)>.001 and min(ww[y,x,0],ww[y,x,1],1-ww[y,x,0]-ww[y,x,1])>.001:conflicts+=1
                    ids[y,x]=i;ww[y,x,0]=u;ww[y,x,1]=t
    return ids,ww,conflicts
def smoothstep(a,b,x):
    t=np.clip((x-a)/(b-a),0,1);return t*t*(3-2*t)
def face_mask(pos):
    x,y,z=pos.T
    return smoothstep(.18,.26,y)*(1-smoothstep(.58,.68,y))*(1-smoothstep(.24,.32,np.abs(x)))*smoothstep(.045,.135,z)
D=np.load(a.r10/'uv_layout.npz');E=np.load(a.r11/'geometry.npz');v0=D['v'];v1=E['v'];f=D['f'];n0=D['n'];uv=D['uv'];chartids=D['chart_ids'];label=D['labels'];probs=D['probs']
for k in ['f','uv','chart_ids','labels','probs']: assert np.array_equal(D[k],E[k]),k
fm=face_mask(v0);v=v0+(v1-v0)*fm[:,None];m=trimesh.Trimesh(v0,f,process=False);mesh=trimesh.Trimesh(v,f,process=False);n=np.asarray(mesh.vertex_normals,np.float32)
assert mesh.is_watertight and mesh.euler_number==m.euler_number
tri0=v0[f];tri=v[f];cross0=np.cross(tri0[:,1]-tri0[:,0],tri0[:,2]-tri0[:,0]);cross=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]);assert np.all(np.sum(cross0*cross,axis=1)>0)
body=v0[:,1]<.18;assert np.array_equal(v[body],v0[body]);log('unchanged R10 vertices',int((fm==0).sum()),'face mask vertices',int((fm>0).sum()))
base0=np.array(Image.open(a.r10/'CHIBI01_R10_baseColor.png').convert('RGB'));base1=np.array(Image.open(a.r11/'CHIBI01_R11_baseColor.png').convert('RGB'));base=base0.copy();mr=np.array(Image.open(a.r10/'CHIBI01_R10_metallicRoughness.png').convert('RGB'))
# Only transfer bounded high-frequency signal from a consistent reference view, not a full new projection.
views=[]
for name,angle in [('front',0),('left',90),('back',180),('right',270)]:
    rgba=np.array(Image.open(a.inputs/f'{name}.png').convert('RGBA'));mask=rgba[:,:,3]>127;q,c,r=camera(v0,angle);dep,ids0,_=rast(q,f,768,768);sil=ids0>=0;aa=bounds(sil);bb=bounds(mask);ml,mrrow=rows(sil);il,ir=rows(mask)
    raw=np.column_stack([v0@r,-v0[:,1]]);mid=(raw.min(0)+raw.max(0))/2;scale=705/(raw[:,1].max()-raw[:,1].min())
    dist,ix=distance_transform_edt(~binary_erosion(mask,iterations=2),return_indices=True);ext=rgba[ix[0],ix[1],:3].astype(np.float32)/255
    detail=np.clip(ext-cv2.GaussianBlur(ext,(0,0),1.15),-.10,.10)
    _,idx=distance_transform_edt(~sil,return_indices=True);depth=dep[idx[0],idx[1]]
    views.append((name,c,r,mid,scale,aa,bb,ml,mrrow,il,ir,depth,dist,ext,detail))
def sample(img,x,y):
    x=np.clip(x,0,img.shape[1]-1.001);y=np.clip(y,0,img.shape[0]-1.001);x0=x.astype(np.int32);y0=y.astype(np.int32);dx=(x-x0)[:,None];dy=(y-y0)[:,None]
    return (img[y0,x0]*(1-dx)+img[y0,x0+1]*dx)*(1-dy)+(img[y0+1,x0]*(1-dx)+img[y0+1,x0+1]*dx)*dy

def restore(pos,norm,old,pr):
    x,y,z=pos.T;hard=pr[:,3]+pr[:,4]+pr[:,5];loc=np.maximum(smoothstep(.65,.78,y),np.maximum(smoothstep(.04,.16,y)*(1-smoothstep(.24,.33,y)),1-smoothstep(-.64,-.48,y)))
    R,G,B=old.T;gold=(R>G+.018)&(G>B+.025)&(R>B+.06)&(R>.32)
    k=np.maximum(smoothstep(.55,.84,hard)*loc,.58*gold.astype(np.float32)*(1-face_mask(pos)))
    # Avoid processing irrelevant silk, hair and face texels.
    keep=k>.04;result=old.copy()
    if not keep.any():return result
    pos=pos[keep];norm=norm[keep];old=old[keep];k=k[keep];sumd=np.zeros_like(old);sumw=np.zeros(len(old),np.float32)
    for name,c,r,mid,scale,aa,bb,ml,mrrow,il,ir,depth,dist,ext,detail in views:
        qx=(pos@r-mid[0])*scale+384;qy=(-pos[:,1]-mid[1])*scale+384;qz=pos@c
        sy=(qy-aa[1])*(bb[3]-bb[1])/(aa[3]-aa[1])+bb[1]
        m_l=np.interp(qy,np.arange(768),ml);m_r=np.interp(qy,np.arange(768),mrrow);i_l=np.interp(sy,np.arange(768),il);i_r=np.interp(sy,np.arange(768),ir)
        xg=(qx-aa[0])*(bb[2]-bb[0])/(aa[2]-aa[0])+bb[0];xr=(qx-(m_l+m_r)/2)*np.clip((i_r-i_l)/np.maximum(m_r-m_l,10),.65,1.5)+(i_l+i_r)/2;mix=.18 if name in ('front','back') else .34;sx=(1-mix)*xg+mix*xr
        px=np.clip(np.rint(qx).astype(int),0,767);py=np.clip(np.rint(qy).astype(int),0,767);tx=np.clip(np.rint(sx).astype(int),0,767);ty=np.clip(np.rint(sy).astype(int),0,767)
        occ=np.maximum(0,depth[py,px]-qz);facing=np.clip(norm@c,0,1);vis=np.exp(-(occ/.010)**2)*np.exp(-(dist[ty,tx]/3)**2)
        ref=sample(ext,sx,sy);cd=np.linalg.norm(ref-old,axis=1);w=facing**7*vis*np.exp(-(cd/.20)**2)
        sumd+=sample(detail,sx,sy)*w[:,None];sumw+=w
    conf=smoothstep(.12,.58,sumw);delta=sumd/np.maximum(sumw[:,None],1e-8);amount=(k*conf*.72)[:,None];result[keep]=np.clip(old+np.clip(delta*amount,-.045,.045),0,1)
    return result
ids,bary,conflicts=atlas_rast(uv,S);assert conflicts==0;Y,X=np.where(ids>=0);face_count=0;detail_count=0
rough=np.array([.73,.43,.57,.42,.31,.29],np.float32);metal=np.array([0.,0.,0.,.19,.59,.08],np.float32)
for i in range(0,len(Y),100000):
    yy=Y[i:i+100000];xx=X[i:i+100000];fi=ids[yy,xx];tri=f[fi];b=bary[yy,xx];w=np.column_stack([1-b[:,0]-b[:,1],b[:,0],b[:,1]]);pos=(v0[tri]*w[:,:,None]).sum(1);norm=(n0[tri]*w[:,:,None]).sum(1);norm/=np.maximum(np.linalg.norm(norm,axis=1,keepdims=True),1e-6);pr=(probs[tri]*w[:,:,None]).sum(1)
    blend=face_mask(pos);old=base0[yy,xx].astype(np.float32)/255;new=base1[yy,xx].astype(np.float32)/255
    c=srgb(lin(old)*(1-blend[:,None])+lin(new)*blend[:,None]);r=restore(pos,norm,c,pr);detail_count+=int((np.max(np.abs(r-c),axis=1)>.004).sum());face_count+=int((blend>.5).sum());base[yy,xx]=np.rint(r*255).astype(np.uint8)
    mr[yy,xx,0]=255;mr[yy,xx,1]=np.rint(pr@rough*255).astype(np.uint8);mr[yy,xx,2]=np.rint(pr@metal*255).astype(np.uint8)
    if i%1000000==0:log('texture',i,'/',len(Y))
order=np.argsort(chartids,kind='stable');groups=np.split(order,np.flatnonzero(np.diff(chartids[order]))+1)
for group in groups:
    coords=uv[group].reshape(-1,2);lo=np.maximum(np.floor(coords.min(0)).astype(int)-3,0);hi=np.minimum(np.ceil(coords.max(0)).astype(int)+4,S);x0,y0=lo;x1,y1=hi;sl=np.s_[y0:y1,x0:x1];ii=ids[sl];mask=(ii>=0)&(chartids[np.maximum(ii,0)]==chartids[group[0]])
    if not mask.any():continue
    ix=distance_transform_edt(~mask,return_distances=False,return_indices=True);pad=~mask&(ii<0);base[sl][pad]=base[sl][ix[0][pad],ix[1][pad]];mr[sl][pad]=mr[sl][ix[0][pad],ix[1][pad]]
Image.fromarray(base).save(P/'CHIBI01_R12_baseColor.png');Image.fromarray(mr).save(P/'CHIBI01_R12_metallicRoughness.png');log('face and detail texels',face_count,detail_count)

# Actual GLB: duplicated UV seam vertices, consistent normals, independent material groups.
key=np.column_stack([f.ravel(),chartids.repeat(3)]);unique,idx,inv=np.unique(key,axis=0,return_index=True,return_inverse=True);newuv=(uv.reshape(-1,2)[idx]+.5)/S;nv=v[unique[:,0]];nn=n[unique[:,0]];ff=inv.reshape(-1,3).astype(np.uint32);blob=bytearray();views=[];acc=[]
def append_bytes(data,target=None):
    blob.extend(b'\0'*((-len(blob))%4));off=len(blob);blob.extend(data);q={'buffer':0,'byteOffset':off,'byteLength':len(data)}
    if target:q['target']=target
    views.append(q);return len(views)-1
def accessor(arr,kind,component=5126,target=34962):
    arr=np.ascontiguousarray(arr,dtype='<f4' if component==5126 else '<u4');q={'bufferView':append_bytes(arr.tobytes(),target),'componentType':component,'count':len(arr),'type':kind}
    if kind=='VEC3' and target==34962:q.update(min=arr.min(0).tolist(),max=arr.max(0).tolist())
    acc.append(q);return len(acc)-1
materials=[];nodes=[];meshes=[]
# Each node owns only its used seam vertices, for editability and correct counts in importers.
for i,name in enumerate(names):
    sel=label==i
    if not sel.any():continue
    used,remap=np.unique(ff[sel].ravel(),return_inverse=True);attrs={'POSITION':accessor(nv[used],'VEC3'),'NORMAL':accessor(nn[used],'VEC3'),'TEXCOORD_0':accessor(newuv[used],'VEC2')};mi=len(materials);materials.append({'name':name,'pbrMetallicRoughness':{'baseColorTexture':{'index':0},'metallicRoughnessTexture':{'index':1},'baseColorFactor':[1,1,1,1],'metallicFactor':1,'roughnessFactor':1},'doubleSided':True});
    if i in (1,2):materials[-1]['extensions']={'KHR_materials_sheen':{'sheenColorFactor':[.13,.10,.18] if i==1 else [.10,.055,.16],'sheenRoughnessFactor':.55}}
    if i in (3,5):materials[-1]['extensions']={'KHR_materials_clearcoat':{'clearcoatFactor':.18 if i==3 else .30,'clearcoatRoughnessFactor':.36 if i==3 else .25}}
    prim={'attributes':attrs,'indices':accessor(remap,'SCALAR',5125,34963),'material':mi,'mode':4};meshes.append({'name':name,'primitives':[prim]});nodes.append({'mesh':len(meshes)-1,'name':name})
imgs=[{'name':name,'bufferView':append_bytes((P/name).read_bytes()),'mimeType':'image/png'} for name in ['CHIBI01_R12_baseColor.png','CHIBI01_R12_metallicRoughness.png']];blob.extend(b'\0'*((-len(blob))%4));doc={'asset':{'version':'2.0','generator':'CHIBI01 R12 R10 costume-preserving premium finish'},'extensionsUsed':['KHR_materials_sheen','KHR_materials_clearcoat'],'scene':0,'scenes':[{'nodes':list(range(len(nodes)))}],'nodes':nodes,'meshes':meshes,'materials':materials,'images':imgs,'textures':[{'sampler':0,'source':0},{'sampler':0,'source':1}],'samplers':[{'magFilter':9729,'minFilter':9729,'wrapS':33071,'wrapT':33071}],'accessors':acc,'bufferViews':views,'buffers':[{'byteLength':len(blob)}]};j=json.dumps(doc,separators=(',',':')).encode();j+=b' '*((-len(j))%4);file=P/'CHIBI01_R12_premium.glb';file.write_bytes(struct.pack('<III',0x46546c67,2,28+len(j)+len(blob))+struct.pack('<II',len(j),0x4e4f534a)+j+struct.pack('<II',len(blob),0x004e4942)+blob);log('GLB exported',file.stat().st_size)
# Real CPU texture samples. Approximate studio lighting, not a Blender render.
for angle in [0,45,90,135,180,270,315]:
    q,c,r=camera(v,angle,1024,900);zb,ii,bb=rast(q,f,1024,1024);vis=ii>=0;fi=ii[vis];tri=f[fi];b=bb[vis];w=np.column_stack([1-b[:,0]-b[:,1],b[:,0],b[:,1]]);tex=(uv[fi]*w[:,:,None]).sum(1);u=tex[:,0];t=tex[:,1]
    def sample(img):
        x0=np.clip(np.floor(u).astype(int),0,S-2);y0=np.clip(np.floor(t).astype(int),0,S-2);du=u-x0;dt=t-y0;return (img[y0,x0]*(1-du)[:,None]*(1-dt)[:,None]+img[y0,x0+1]*du[:,None]*(1-dt)[:,None]+img[y0+1,x0]*(1-du)[:,None]*dt[:,None]+img[y0+1,x0+1]*du[:,None]*dt[:,None])/255
    col=lin(sample(base));pbr=sample(mr);norm=(n[tri]*w[:,:,None]).sum(1);norm/=np.maximum(np.linalg.norm(norm,axis=1,keepdims=True),1e-6);l=c*.75+r*(-.45)+np.array([0,.48,0]);l/=np.linalg.norm(l);h=c+l;h/=np.linalg.norm(h);diffuse=.87+.13*np.clip(norm@l,0,1);spec=np.clip(norm@h,0,1)**(10+40*(1-pbr[:,1]));col=col*diffuse[:,None]+spec[:,None]*(.012+.055*pbr[:,2])[:,None];canvas=np.full((1024,1024,3),(90,90,98),np.uint8);canvas[vis]=np.rint(srgb(col)*255).astype(np.uint8);Image.fromarray(canvas).save(P/f'color_{angle:03}.png');canvas[vis]=np.rint(np.clip(.32+.55*np.maximum(norm@l,0),0,1)*255).astype(np.uint8)[:,None];Image.fromarray(canvas).save(P/f'clay_{angle:03}.png');log('render',angle)

rec={'status':'R10_COSTUME_PRESERVED_R12_CANDIDATE','source_r10_sha256':hashlib.sha256((a.r10/'CHIBI01_R10_UV.glb').read_bytes()).hexdigest(),'source_r11_sha256':hashlib.sha256((a.r11/'CHIBI01_R11_final.glb').read_bytes()).hexdigest(),'faces':len(f),'vertices':len(v),'unchanged_geometry_vertices':int(np.all(v==v0,axis=1).sum()),'face_mask_vertices':int((fm>0).sum()),'costume_geometry_unchanged_below_y_018':True,'watertight_pre_uv':bool(mesh.is_watertight),'euler':int(mesh.euler_number),'volume_change_pct':float(100*(mesh.volume/m.volume-1)),'atlas_size':S,'uv_conflicts':conflicts,'face_blend_texels_gt_half':face_count,'detail_restore_texels_gt_1_rgb':detail_count,'materials':6,'render':'matched CPU rasterizer, not full PBR or Blender','limits':['Detail transfer is texture, not restored independent relief geometry','No full physical part separation or animation retopology','Baked reference lighting remains','No commercial clearance'],'sha256':hashlib.sha256(file.read_bytes()).hexdigest()}
(P/'manifest.json').write_text(json.dumps(rec,indent=2));log(rec)
