"""CHIBI-01 R11: bounded geometry relaxation and coherent four-view texture rebake."""
import os
os.environ['OPENBLAS_NUM_THREADS']='2';os.environ['OMP_NUM_THREADS']='2'
import argparse,json,math,hashlib,struct
from pathlib import Path
import numpy as np,trimesh,cv2
from scipy import sparse
from scipy.ndimage import distance_transform_edt,gaussian_filter1d,binary_erosion
from PIL import Image,ImageDraw
from numba import njit
p=argparse.ArgumentParser();p.add_argument('--r10',type=Path,required=True);p.add_argument('--inputs',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();P=a.out;P.mkdir(parents=True,exist_ok=True);S=4096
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

D=np.load(a.r10/'uv_layout.npz');v0=D['v'];f=D['f'];n0=D['n'];uv=D['uv'];chartids=D['chart_ids'];label=D['labels'];probs=D['probs'];rgb0=D['source_color'];m=trimesh.Trimesh(v0,f,process=False);assert m.is_watertight
edges=m.edges_unique.astype(np.int32);e0,e1=edges.T;d=np.linalg.norm(v0[e0]-v0[e1],axis=1);nd=np.clip(np.sum(n0[e0]*n0[e1],axis=1),0,1);ew=(.12+.88*nd**2)/np.sqrt(np.maximum(d,.0004));W=sparse.csr_matrix((np.r_[ew,ew],(np.r_[e0,e1],np.r_[e1,e0])),shape=(len(v0),len(v0)),dtype=np.float32);A=sparse.diags(1/np.maximum(np.asarray(W.sum(1)).ravel(),1e-7))@W
x,y,z=v0.T;face=(y>.20)&(y<.61)&(abs(x)<.30)&(z>.065);skin=probs[:,0];hair=probs[:,1];cloth=probs[:,2];hard=probs[:,3:].sum(1);strength=np.clip(.58+.25*skin+.14*cloth+.18*hair-.42*hard,.23,.88);strength[face]=np.maximum(strength[face],.83);cap=np.clip(.0075+.0035*skin+.0015*cloth-.0045*hard,.0025,.011);cap[face]=.012
v=v0.copy()
for i in range(18):
    v+=.48*strength[:,None]*(A@v-v);v-=.42*strength[:,None]*(A@v-v)
for i in range(7):
    delta=A@v-v;normal=n0*np.sum(delta*n0,axis=1,keepdims=True);v+=.27*strength[:,None]*(.30*delta+.70*normal)
shift=v-v0;mag=np.linalg.norm(shift,axis=1);v=v0+shift*np.minimum(1,cap/np.maximum(mag,1e-8))[:,None]
t0=v0[f];norm0=np.cross(t0[:,1]-t0[:,0],t0[:,2]-t0[:,0]);area0=np.linalg.norm(norm0,axis=1)
for _ in range(18):
    t=v[f];norm1=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]);area1=np.linalg.norm(norm1,axis=1);dot=np.sum(norm0*norm1,axis=1)/np.maximum(area0*area1,1e-20);bad=(dot<.23)|(area1<.22*area0)
    if not bad.any():break
    idx=np.unique(f[bad]);v[idx]=v0[idx]+(v[idx]-v0[idx])*.45
if bad.any():v[np.unique(f[bad])]=v0[np.unique(f[bad])]
mesh=trimesh.Trimesh(v,f,process=False);n=np.asarray(mesh.vertex_normals,np.float32);assert mesh.is_watertight and mesh.euler_number==m.euler_number
shift=np.linalg.norm(v-v0,axis=1);lap0=np.linalg.norm(A@v0-v0,axis=1);lap1=np.linalg.norm(A@v-v,axis=1)
log('geometry',float(shift.max()),float(shift.mean()),'face laplacian improvement',float(1-lap1[face].mean()/lap0[face].mean()),'volume pct',100*(mesh.volume/m.volume-1))
np.savez_compressed(P/'geometry.npz',v=v,f=f,n=n,uv=uv,chart_ids=chartids,labels=label,probs=probs)
base=np.array(Image.open(a.r10/'CHIBI01_R10_baseColor.png').convert('RGB'));mr=np.array(Image.open(a.r10/'CHIBI01_R10_metallicRoughness.png').convert('RGB'));oldbase=base.copy();views=[]
for name,angle in [('front',0),('left',90),('back',180),('right',270)]:
    rgba=np.array(Image.open(a.inputs/f'{name}.png').convert('RGBA'));mask=rgba[:,:,3]>127;q,c,r=camera(v0,angle);dep,ids,_=rast(q,f,768,768);sil=ids>=0;aa=bounds(sil);bb=bounds(mask);ml,mrrow=rows(sil);il,ir=rows(mask)
    raw=np.column_stack([v0@r,-v0[:,1]]);mid=(raw.min(0)+raw.max(0))/2;scale=705/(raw[:,1].max()-raw[:,1].min())
    dist,ix=distance_transform_edt(~binary_erosion(mask,iterations=1),return_indices=True);ext=rgba[ix[0],ix[1],:3];clean=cv2.bilateralFilter(ext,5,14,2.5);blur=cv2.GaussianBlur(clean,(0,0),.65);sharp=np.clip(clean.astype(np.float32)+.38*(clean.astype(np.float32)-blur.astype(np.float32)),0,255)/255
    _,idx=distance_transform_edt(~sil,return_indices=True);depth=dep[idx[0],idx[1]]
    fm=Image.new('L',(768,768));ImageDraw.Draw(fm).polygon([(338,216),(350,198),(392,194),(407,216),(415,254),(431,280),(453,293),(423,307),(393,315),(358,307),(337,283),(328,256)],fill=255);fm=cv2.GaussianBlur(np.array(fm,np.float32)/255,(0,0),3.)
    views.append((name,c,r,mid,scale,aa,bb,ml,mrrow,il,ir,depth,dist,lin(sharp),fm));log('source',name,aa,bb)
def sample(im,x,y):
    h,w=im.shape[:2];x=np.clip(x,0,w-1.001);y=np.clip(y,0,h-1.001);x0=x.astype(np.int32);y0=y.astype(np.int32);dx=(x-x0).astype(np.float32);dy=(y-y0).astype(np.float32);return im[y0,x0]*(1-dx)[:,None]*(1-dy)[:,None]+im[y0,x0+1]*dx[:,None]*(1-dy)[:,None]+im[y0+1,x0]*(1-dx)[:,None]*dy[:,None]+im[y0+1,x0+1]*dx[:,None]*dy[:,None]
rough=np.array([.78,.52,.64,.43,.35,.32],np.float32);metal=np.array([0,0,0,.18,.48,.04],np.float32);coverage=0;facepix=0;tot=0

def project(pos,norm,pr,old):
    samples=[];ws=[];front_face=None
    for name,c,r,mid,scale,aa,bb,ml,mrrow,il,ir,depth,dist,tex,fm in views:
        qx=(pos@r-mid[0])*scale+384;qy=(-pos[:,1]-mid[1])*scale+384;qz=pos@c;sy=(qy-aa[1])*(bb[3]-bb[1])/max(aa[3]-aa[1],1)+bb[1]
        m_l=np.interp(qy,np.arange(768),ml);m_r=np.interp(qy,np.arange(768),mrrow);i_l=np.interp(sy,np.arange(768),il);i_r=np.interp(sy,np.arange(768),ir);xg=(qx-aa[0])*(bb[2]-bb[0])/max(aa[2]-aa[0],1)+bb[0];xr=(qx-(m_l+m_r)/2)*np.clip((i_r-i_l)/np.maximum(m_r-m_l,10),.65,1.5)+(i_l+i_r)/2;mix=.18 if name in ('front','back') else .34;sx=(1-mix)*xg+mix*xr
        px=np.clip(np.rint(qx).astype(int),0,767);py=np.clip(np.rint(qy).astype(int),0,767);tx=np.clip(np.rint(sx).astype(int),0,767);ty=np.clip(np.rint(sy).astype(int),0,767);occ=np.maximum(0,depth[py,px]-qz);facing=np.clip(norm@c,0,1);visibility=np.exp(-(occ/.013)**2)*np.exp(-(dist[ty,tx]/7)**2);weight=facing**5*visibility;color=sample(tex,sx,sy)
        if name=='front':
            region=fm[ty,tx]*np.clip((qz+.025)/.13,0,1);front_face=region*visibility
            # Preserve direct front detail even on steep front-facing thin folds.
            # Away from face, require a positive front depth and favor actual front visibility.
            panel=np.clip((qz+.015)/.14,0,1)*np.clip((facing+.05)/.48,0,1)
            weight=np.maximum(weight*1.30,visibility*panel*.48);weight=np.maximum(weight,region*visibility*2.5)
        samples.append(color);ws.append(weight)
    weights=np.column_stack(ws);best=weights.max(1);soft=weights*np.maximum(weights/np.maximum(best[:,None],1e-8),1e-8)**2;color=(np.stack(samples,1)*soft[:,:,None]).sum(1)/np.maximum(soft.sum(1,keepdims=True),1e-8);confidence=np.clip(best/.43,0,1)**.7;mix=.88*confidence;front_face=np.clip(front_face,0,1);mix=np.maximum(mix,.985*front_face);color=old+(color-old)*mix[:,None]
    rgb=srgb(color);R,G,B=rgb.T;sat=rgb.max(1)-rgb.min(1);lum=rgb.mean(1);gray=(sat<.11)&(B>=R-.04)&(lum>.23)&(lum<.78);strength=(.30*pr[:,1]+.24*pr[:,2])*gray*np.clip((.11-sat)/.11,0,1)*(1-front_face);violet=np.column_stack([lum+.025,lum-.055,lum+.12]).clip(0,1);rgb+=(violet-rgb)*strength[:,None]
    # Suppress unambiguously wrong warm skin spill on lavender hair, retain the crown and all eye pixels.
    hair_core=np.clip((pr[:,1]-.69)/.26,0,1)*np.clip((.80-pos[:,1])/.13,0,1)*(1-front_face)
    R,G,B=rgb.T;lum=rgb.mean(1);sat=rgb.max(1)-rgb.min(1)
    warm=np.clip((R-B+.012)/.12,0,1);dirty=np.clip((.10-sat)/.10,0,1)*np.clip((.82-lum)/.28,0,1)
    hc=np.column_stack([lum+.022,lum-.043,lum+.124]).clip(0,1)
    k=np.clip(.87*hair_core*np.maximum(warm,dirty*.7),0,1)
    rgb+=(hc-rgb)*k[:,None]
    # A little less baked darkening in high confidence silk and hair, preserving gold borders.
    R,G,B=rgb.T;lum=rgb.mean(1);cool=np.clip((B-R+.015)/.10,0,1)
    material=np.clip((np.maximum(pr[:,1],pr[:,2])-.72)/.25,0,1)*cool*(1-front_face)
    rgb+=(np.sqrt(np.clip(rgb,0,1))-rgb)*(.085*material)[:,None]
    pr=pr.copy();pr[:,0]=pr[:,0]*(1-front_face)+front_face;pr[:,1:] *= 1-front_face[:,None];pr/=np.maximum(pr.sum(1,keepdims=True),1e-7);return rgb,pr,confidence,front_face
ids,bary,conflicts=atlas_rast(uv,S);assert conflicts==0;valid=ids>=0;Y,X=np.where(valid);log('UV',len(Y),'pixels',conflicts,'overlap')
for i in range(0,len(Y),100000):
    yy=Y[i:i+100000];xx=X[i:i+100000];fi=ids[yy,xx];tri=f[fi];b=bary[yy,xx];w=np.column_stack([1-b[:,0]-b[:,1],b[:,0],b[:,1]]);pos=(v0[tri]*w[:,:,None]).sum(1);norm=(n0[tri]*w[:,:,None]).sum(1);norm/=np.maximum(np.linalg.norm(norm,axis=1,keepdims=True),1e-6);pr=(probs[tri]*w[:,:,None]).sum(1);old=lin(oldbase[yy,xx].astype(np.float32)/255);rgb,pr,conf,fac=project(pos,norm,pr,old);base[yy,xx]=np.rint(rgb.clip(0,1)*255).astype(np.uint8);mr[yy,xx,0]=255;mr[yy,xx,1]=np.rint(pr@rough*255).astype(np.uint8);mr[yy,xx,2]=np.rint(pr@metal*255).astype(np.uint8);coverage+=int((conf>.5).sum());facepix+=int((fac>.5).sum());tot+=len(yy)
    if i%800000==0:log('rebake',i,'/',len(Y))
order=np.argsort(chartids,kind='stable');groups=np.split(order,np.flatnonzero(np.diff(chartids[order]))+1);tiny=[]
for group in groups:
    coords=uv[group].reshape(-1,2);lo=np.maximum(np.floor(coords.min(0)).astype(int)-3,0);hi=np.minimum(np.ceil(coords.max(0)).astype(int)+4,S);x0,y0=lo;x1,y1=hi;sl=np.s_[y0:y1,x0:x1];ii=ids[sl];mask=(ii>=0)&(chartids[np.maximum(ii,0)]==chartids[group[0]])
    if not mask.any():tiny.append((group,sl));continue
    ix=distance_transform_edt(~mask,return_distances=False,return_indices=True);pad=~mask&(ii<0);base[sl][pad]=base[sl][ix[0][pad],ix[1][pad]];mr[sl][pad]=mr[sl][ix[0][pad],ix[1][pad]]
# Subpixel charts need paint from the same spatial projection, not arbitrary average colors.
if tiny:
    tv=np.array([v0[f[g].ravel()].mean(0) for g,_ in tiny]);tn=np.array([n0[f[g].ravel()].mean(0) for g,_ in tiny]);tn/=np.maximum(np.linalg.norm(tn,axis=1,keepdims=True),1e-6);tp=np.array([probs[f[g].ravel()].mean(0) for g,_ in tiny]);oc=lin(np.array([rgb0[f[g].ravel()].mean(0) for g,_ in tiny]));cr,pr,_,_=project(tv,tn,tp,oc)
    for i,(g,sl) in enumerate(tiny):
        pad=ids[sl]<0;base[sl][pad]=np.rint(cr[i]*255).astype(np.uint8);mr[sl][pad]=[255,int(pr[i]@rough*255),int(pr[i]@metal*255)]
log('subpixel charts',len(tiny));Image.fromarray(base).save(P/'CHIBI01_R11_baseColor.png');Image.fromarray(mr).save(P/'CHIBI01_R11_metallicRoughness.png');log('maps saved','strong coverage',coverage/tot,'face texels',facepix)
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
    used,remap=np.unique(ff[sel].ravel(),return_inverse=True);attrs={'POSITION':accessor(nv[used],'VEC3'),'NORMAL':accessor(nn[used],'VEC3'),'TEXCOORD_0':accessor(newuv[used],'VEC2')};mi=len(materials);materials.append({'name':name,'pbrMetallicRoughness':{'baseColorTexture':{'index':0},'metallicRoughnessTexture':{'index':1},'baseColorFactor':[1,1,1,1],'metallicFactor':1,'roughnessFactor':1},'doubleSided':True});prim={'attributes':attrs,'indices':accessor(remap,'SCALAR',5125,34963),'material':mi,'mode':4};meshes.append({'name':name,'primitives':[prim]});nodes.append({'mesh':len(meshes)-1,'name':name})
imgs=[{'name':name,'bufferView':append_bytes((P/name).read_bytes()),'mimeType':'image/png'} for name in ['CHIBI01_R11_baseColor.png','CHIBI01_R11_metallicRoughness.png']];blob.extend(b'\0'*((-len(blob))%4));doc={'asset':{'version':'2.0','generator':'CHIBI01 R11 CPU surface and texture rebake'},'scene':0,'scenes':[{'nodes':list(range(len(nodes)))}],'nodes':nodes,'meshes':meshes,'materials':materials,'images':imgs,'textures':[{'sampler':0,'source':0},{'sampler':0,'source':1}],'samplers':[{'magFilter':9729,'minFilter':9729,'wrapS':33071,'wrapT':33071}],'accessors':acc,'bufferViews':views,'buffers':[{'byteLength':len(blob)}]};j=json.dumps(doc,separators=(',',':')).encode();j+=b' '*((-len(j))%4);file=P/'CHIBI01_R11_final.glb';file.write_bytes(struct.pack('<III',0x46546c67,2,28+len(j)+len(blob))+struct.pack('<II',len(j),0x4e4f534a)+j+struct.pack('<II',len(blob),0x004e4942)+blob);log('GLB exported',file.stat().st_size)
# Real CPU texture samples. Approximate studio lighting, not a Blender render.
for angle in [0,45,90,135,180,270,315]:
    q,c,r=camera(v,angle,1024,900);zb,ii,bb=rast(q,f,1024,1024);vis=ii>=0;fi=ii[vis];tri=f[fi];b=bb[vis];w=np.column_stack([1-b[:,0]-b[:,1],b[:,0],b[:,1]]);tex=(uv[fi]*w[:,:,None]).sum(1);u=tex[:,0];t=tex[:,1]
    def sample(img):
        x0=np.clip(np.floor(u).astype(int),0,S-2);y0=np.clip(np.floor(t).astype(int),0,S-2);du=u-x0;dt=t-y0;return (img[y0,x0]*(1-du)[:,None]*(1-dt)[:,None]+img[y0,x0+1]*du[:,None]*(1-dt)[:,None]+img[y0+1,x0]*(1-du)[:,None]*dt[:,None]+img[y0+1,x0+1]*du[:,None]*dt[:,None])/255
    col=lin(sample(base));pbr=sample(mr);norm=(n[tri]*w[:,:,None]).sum(1);norm/=np.maximum(np.linalg.norm(norm,axis=1,keepdims=True),1e-6);l=c*.75+r*(-.45)+np.array([0,.48,0]);l/=np.linalg.norm(l);h=c+l;h/=np.linalg.norm(h);diffuse=.87+.13*np.clip(norm@l,0,1);spec=np.clip(norm@h,0,1)**(10+40*(1-pbr[:,1]));col=col*diffuse[:,None]+spec[:,None]*(.012+.055*pbr[:,2])[:,None];canvas=np.full((1024,1024,3),(90,90,98),np.uint8);canvas[vis]=np.rint(srgb(col)*255).astype(np.uint8);Image.fromarray(canvas).save(P/f'color_{angle:03}.png');canvas[vis]=np.rint(np.clip(.32+.55*np.maximum(norm@l,0),0,1)*255).astype(np.uint8)[:,None];Image.fromarray(canvas).save(P/f'clay_{angle:03}.png');log('render',angle)
rec={'status':'SMOOTH_UV_CANDIDATE_NOT_FINAL','source_sha256':hashlib.sha256((a.r10/'CHIBI01_R10_UV.glb').read_bytes()).hexdigest(),'faces':len(f),'vertices':len(v),'watertight_pre_uv':bool(mesh.is_watertight),'euler':int(mesh.euler_number),'max_displacement':float(shift.max()),'mean_displacement':float(shift.mean()),'changed_vertices':int((shift>1e-6).sum()),'volume_change_pct':float(100*(mesh.volume/m.volume-1)),'face_region_mean_laplacian_reduction_pct':float(100*(1-lap1[face].mean()/lap0[face].mean())),'atlas_size':S,'uv_interior_conflicts':conflicts,'strong_new_projection_fraction':coverage/tot,'front_face_repaint_texels':facepix,'subpixel_charts_repainted':len(tiny),'materials':len(materials),'render':'CPU rasterizer matched R10 light; not Blender or full PBR','limits':['No physical part separation','Reference baked lighting remains','No exhaustive self-intersection verification','No rig or animation'],'sha256':hashlib.sha256(file.read_bytes()).hexdigest()};(P/'manifest.json').write_text(json.dumps(rec,indent=2));log(rec)
