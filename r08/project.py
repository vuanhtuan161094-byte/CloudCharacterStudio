import json, hashlib, math, argparse
from pathlib import Path
import numpy as np, trimesh, cv2
from scipy.ndimage import distance_transform_edt, gaussian_filter1d
from scipy.spatial import cKDTree
from scipy import sparse
from PIL import Image,ImageDraw
from numba import njit
parser=argparse.ArgumentParser();parser.add_argument('--input',type=Path,required=True);parser.add_argument('--inputs',type=Path,required=True);parser.add_argument('--out',type=Path,required=True);args=parser.parse_args()
P=args.out.resolve();P.mkdir(parents=True,exist_ok=True);S=768
src=args.input.resolve();inputs=args.inputs.resolve()
assert hashlib.sha256(src.read_bytes()).hexdigest()=='83e0b28242c6a2e3fcd2681a9d096653dbf6e92d02a039d0779b22c23f4fcfe2'
mesh=trimesh.load(src,force='mesh',process=False)
parts=sorted(mesh.split(only_watertight=False),key=lambda p:len(p.faces),reverse=True)
print('components', [len(p.faces) for p in parts],flush=True)
mesh=trimesh.util.concatenate([p for p in parts if len(p.faces)>=100]);mesh.remove_unreferenced_vertices()
v=np.asarray(mesh.vertices,np.float32);f=np.asarray(mesh.faces,np.int32);n=np.asarray(mesh.vertex_normals,np.float32)
print('kept',len(v),len(f),flush=True)
@njit(cache=True)
def rast(p,faces,w,h):
    depth=np.full((h,w),-1e10,np.float32);ids=np.full((h,w),-1,np.int32);uv=np.zeros((h,w,2),np.float32)
    for i in range(len(faces)):
        a,b,c=faces[i];x0,y0,z0=p[a];x1,y1,z1=p[b];x2,y2,z2=p[c]
        det=(x1-x0)*(y2-y0)-(x2-x0)*(y1-y0)
        if abs(det)<1e-8:continue
        xmin=max(0,int(math.ceil(min(x0,x1,x2))));xmax=min(w-1,int(math.floor(max(x0,x1,x2))))
        ymin=max(0,int(math.ceil(min(y0,y1,y2))));ymax=min(h-1,int(math.floor(max(y0,y1,y2))))
        for y in range(ymin,ymax+1):
            for x in range(xmin,xmax+1):
                u=((x-x0)*(y2-y0)-(x2-x0)*(y-y0))/det;t=((x1-x0)*(y-y0)-(x-x0)*(y1-y0))/det
                if u>=-1e-5 and t>=-1e-5 and u+t<=1.00001:
                    z=z0+u*(z1-z0)+t*(z2-z0)
                    if z>depth[y,x]:depth[y,x]=z;ids[y,x]=i;uv[y,x,0]=u;uv[y,x,1]=t
    return depth,ids,uv

def camera(v,angle,size=S,height=705):
    a=math.radians(angle);c=np.array([math.sin(a),0,math.cos(a)],np.float32);r=np.array([math.cos(a),0,-math.sin(a)],np.float32)
    p=np.column_stack([v@r,-v[:,1],v@c]);mid=(p[:,:2].max(0)+p[:,:2].min(0))/2
    p[:,:2]=(p[:,:2]-mid)*(height/(p[:,1].max()-p[:,1].min()))+size/2
    return p,c,r

def bounds(mask):
    y,x=np.where(mask);return x.min(),y.min(),x.max(),y.max()
def rows(mask):
    y=np.flatnonzero(mask.any(1));a=np.zeros(mask.shape[0]);b=a.copy()
    for i in y:
        x=np.flatnonzero(mask[i]);a[i]=x.min();b[i]=x.max()
    return tuple(gaussian_filter1d(np.interp(np.arange(len(a)),y,x[y]),3) for x in [a,b])
def lin(c):return np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)
def srgb(c):return np.clip(np.where(c<=.0031308,c*12.92,1.055*np.maximum(c,0)**(1/2.4)-.055),0,1)
acc=np.zeros((len(v),3),np.float32);wsum=np.zeros(len(v),np.float32);info={}
for name,angle in [('front',0),('left',90),('back',180),('right',270)]:
    rgba=np.array(Image.open(inputs/f'{name}.png').convert('RGBA'));mask=rgba[:,:,3]>127
    p,c,r=camera(v,angle);z,ids,bary=rast(p,f,S,S);sil=ids>=0;a=bounds(sil);b=bounds(mask)
    y=(p[:,1]-a[1])*(b[3]-b[1])/(a[3]-a[1])+b[1]
    ml,mr=rows(sil);il,ir=rows(mask);t=np.arange(S)
    m_l=np.interp(p[:,1],t,ml);m_r=np.interp(p[:,1],t,mr);i_l=np.interp(y,t,il);i_r=np.interp(y,t,ir)
    x_global=(p[:,0]-a[0])*(b[2]-b[0])/(a[2]-a[0])+b[0]
    x_row=(p[:,0]-(m_l+m_r)/2)*np.clip((i_r-i_l)/np.maximum(m_r-m_l,10),.65,1.5)+(i_l+i_r)/2
    mix=.18 if name in ("front","back") else .42
    x=(1-mix)*x_global+mix*x_row
    d,ix=distance_transform_edt(~mask,return_indices=True);ext=rgba[ix[0],ix[1],:3]
    xx=np.clip(x,0,S-1.001);yy=np.clip(y,0,S-1.001);x0=xx.astype(int);y0=yy.astype(int);dx=xx-x0;dy=yy-y0
    col=(ext[y0,x0]*(1-dx)[:,None]*(1-dy)[:,None]+ext[y0,x0+1]*dx[:,None]*(1-dy)[:,None]+ext[y0+1,x0]*(1-dx)[:,None]*dy[:,None]+ext[y0+1,x0+1]*dx[:,None]*dy[:,None])/255
    col=lin(col).astype(np.float32)
    px=np.clip(np.rint(p[:,0]).astype(int),0,S-1);py=np.clip(np.rint(p[:,1]).astype(int),0,S-1)
    _,ix=distance_transform_edt(~sil,return_indices=True);dep=z[ix[0,py,px],ix[1,py,px]]
    facing=np.clip(n@c,0,1);occ=np.maximum(0,dep-p[:,2]);source_dist=d[np.clip(np.rint(yy).astype(int),0,S-1),np.clip(np.rint(xx).astype(int),0,S-1)]
    weight=facing**3*np.exp(-(occ/.027)**2)*np.exp(-(source_dist/18)**2)
    if name=='front':
        face=(v[:,1]>.23)&(v[:,1]<.64)&(np.abs(v[:,0])<.27)&(v[:,2]>.09);weight[face]*=4
    acc+=col*weight[:,None];wsum+=weight
    info[name]={'angle':angle,'mesh_silhouette':list(map(int,a)),'ref_silhouette':list(map(int,b)),'vertices_visible':int((weight>.05).sum())};print(name,info[name],flush=True)
valid=wsum>.003;colors=np.zeros_like(acc);colors[valid]=acc[valid]/wsum[valid,None];print('coverage',float(valid.mean()),flush=True)
if not valid.all():
    known=np.flatnonzero(valid);missing=np.flatnonzero(~valid);tree=cKDTree(v[known]);dist,inds=tree.query(v[missing],k=8,workers=2);near=known[inds]
    score=dist*(1+2*(1-np.einsum('ijk,ik->ij',n[near],n[missing])));colors[missing]=colors[near[np.arange(len(missing)),score.argmin(1)]]
# Surface graph propagation; maintain strongest directly observed features.
# Use actual mesh connectivity instead of jumping across nearby unrelated surfaces.
edges=mesh.edges_unique.astype(np.int32);dist=np.linalg.norm(v[edges[:,0]]-v[edges[:,1]],axis=1)
normal=np.maximum(0,np.sum(n[edges[:,0]]*n[edges[:,1]],axis=1))
w=(.25+.75*normal**2)/np.maximum(dist,1e-5)
A=sparse.csr_matrix((np.r_[w,w],(np.r_[edges[:,0],edges[:,1]],np.r_[edges[:,1],edges[:,0]])),shape=(len(v),len(v)),dtype=np.float32)
rowsum=np.asarray(A.sum(axis=1)).ravel();A=sparse.diags(1/np.maximum(rowsum,1e-6))@A
anchor=colors.copy();confidence=np.clip(wsum/.28,0,1)**.65;confidence[~valid]=0
# Preserve strong projected facial details, smooth uncertain transition seams.
strength=(.92*confidence)[:,None]
for i in range(45):colors=strength*anchor+(1-strength)*(A@colors)
print('surface diffusion done',flush=True)
rgb=srgb(colors);mesh.visual.vertex_colors=np.column_stack([np.rint(rgb*255).astype(np.uint8),np.full(len(v),255,np.uint8)]);mesh.export(P/'CHIBI01_R08_color_high.glb')
# Separate preview LOD; original sculpt remains unchanged. Not animation retopology.
cell=.0115;g=np.floor((v-v.min(0))/cell).astype(np.int32);keys=g[:,0].astype(np.int64)*1000000+g[:,1]*1000+g[:,2];_,inv=np.unique(keys,return_inverse=True);cnt=np.bincount(inv)
nv=np.column_stack([np.bincount(inv,weights=v[:,j])/cnt for j in range(3)]);nc=np.column_stack([np.bincount(inv,weights=rgb[:,j])/cnt for j in range(3)])
nf=inv[f];nf=nf[(nf[:,0]!=nf[:,1])&(nf[:,1]!=nf[:,2])&(nf[:,2]!=nf[:,0])];_,u=np.unique(np.sort(nf,axis=1),axis=0,return_index=True);nf=nf[np.sort(u)]
lod=trimesh.Trimesh(vertices=nv,faces=nf,process=False);lod.visual.vertex_colors=np.column_stack([np.rint(nc*255).astype(np.uint8),np.full(len(nv),255,np.uint8)]);lod.remove_unreferenced_vertices();lod.export(P/'CHIBI01_R08_lod_preview.glb');print('lod',len(lod.vertices),len(lod.faces),flush=True)
def render(m,angle,name):
    vs=np.asarray(m.vertices,np.float32);fs=np.asarray(m.faces,np.int32);ns=np.asarray(m.vertex_normals,np.float32);rgb=lin(np.asarray(m.visual.vertex_colors[:,:3],np.float32)/255)
    p,c,r=camera(vs,angle,1024,900);z,ids,uv=rast(p,fs,1024,1024);mask=ids>=0;tri=fs[ids[mask]];b=uv[mask];w=np.column_stack([1-b[:,0]-b[:,1],b[:,0],b[:,1]])
    cc=(rgb[tri]*w[:,:,None]).sum(1);norm=(ns[tri]*w[:,:,None]).sum(1);norm/=np.maximum(np.linalg.norm(norm,axis=1,keepdims=True),1e-6)
    l=c*.75+r*(-.45)+np.array([0,.48,0]);l/=np.linalg.norm(l);cc*= (.83+.17*np.clip(norm@l,0,1))[:,None]
    out=np.full((1024,1024,3),(90,90,98),np.uint8);out[mask]=np.rint(srgb(cc)*255).astype(np.uint8);Image.fromarray(out).save(P/name)
for a in [0,45,90,135,180,270]:render(mesh,a,f'color_{a:03}.png')
render(lod,45,'lod_045.png')
review=Image.new('RGB',(1536,1080),(45,44,52));draw=ImageDraw.Draw(review)
for i,a in enumerate([0,45,90,135,180,270]):
    im=Image.open(P/f'color_{a:03}.png').resize((512,512),Image.Resampling.LANCZOS);x=i%3*512;y=i//3*540;review.paste(im,(x,y));draw.text((x+12,y+516),f'{a:03} deg | CPU mesh render',fill='white')
review.save(P/'R08_color_review.jpg',quality=94)
receipt={'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'source_faces':1041340,'components_before':[len(p.faces) for p in parts],'faces_high':len(mesh.faces),'vertices_high':len(mesh.vertices),'faces_lod':len(lod.faces),'vertices_lod':len(lod.vertices),'direct_vertex_coverage':float(valid.mean()),'views':info,'method':'visibility-aware four-view vertex color projection + surface graph diffusion; baked source lighting; not PBR or UV','render':'CPU triangle rasterizer, not Blender','rigging':'NOT_DONE','visual_acceptance':'PENDING','lod':'experimental vertex clustering, not final retopology'}
(P/'manifest.json').write_text(json.dumps(receipt,indent=2));print(receipt,flush=True)
