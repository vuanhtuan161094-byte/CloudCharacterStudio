"""R14: side-dominant UV repaint on locked R12 mesh. No new concept images."""
import os
os.environ['OPENBLAS_NUM_THREADS']='2';os.environ['OMP_NUM_THREADS']='2'
import numpy as np,cv2,trimesh,math,json,hashlib
from pathlib import Path
from PIL import Image,ImageDraw
from numba import njit
from scipy.ndimage import distance_transform_edt,gaussian_filter1d,binary_erosion
import argparse
p=argparse.ArgumentParser();p.add_argument('--r10',type=Path,required=True);p.add_argument('--r11',type=Path,required=True);p.add_argument('--r12',type=Path,required=True);p.add_argument('--inputs',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True);S=4096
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
D=np.load(a.r10/'uv_layout.npz');E=np.load(a.r11/'geometry.npz');v0=D['v'];f=D['f'];uv=D['uv'];pr0=D['probs'];chartids=D['chart_ids'];v=v0+(E['v']-v0)*face_mask(v0)[:,None];n=np.asarray(trimesh.Trimesh(v,f,process=False).vertex_normals,np.float32)
original=np.array(Image.open(a.r12/'CHIBI01_R12_baseColor.png').convert('RGB'));base=original.copy();views={}
for name,angle in [('front',0),('left',90),('right',270)]:
    rgba=np.array(Image.open(a.inputs/f'{name}.png').convert('RGBA'));mask=rgba[:,:,3]>127;q,c,r=camera(v,angle);dep,ids,_=rast(q,f,768,768);sil=ids>=0;aa=bounds(sil);bb=bounds(mask);ml,mr=rows(sil);il,ir=rows(mask)
    raw=np.column_stack([v@r,-v[:,1]]);mid=(raw.min(0)+raw.max(0))/2;scale=705/(raw[:,1].max()-raw[:,1].min());dist,ix=distance_transform_edt(~binary_erosion(mask,iterations=2),return_indices=True);rgb=rgba[ix[0],ix[1],:3];clean=cv2.bilateralFilter(rgb,5,18,2).astype(np.float32)/255
    _,idx=distance_transform_edt(~sil,return_indices=True);depth=dep[idx[0],idx[1]];views[name]=(c,r,mid,scale,aa,bb,ml,mr,il,ir,depth,dist,clean)
def sample(img,x,y):
    x=np.clip(x,0,img.shape[1]-1.001);y=np.clip(y,0,img.shape[0]-1.001);x0=x.astype(np.int32);y0=y.astype(np.int32);dx=(x-x0)[:,None];dy=(y-y0)[:,None]
    return (img[y0,x0]*(1-dx)+img[y0,x0+1]*dx)*(1-dy)+(img[y0+1,x0]*(1-dx)+img[y0+1,x0+1]*dx)*dy

def projected(name,pos,norm):
    c,r,mid,scale,aa,bb,ml,mr,il,ir,depth,dist,tex=views[name];qx=(pos@r-mid[0])*scale+384;qy=(-pos[:,1]-mid[1])*scale+384;qz=pos@c
    sy=(qy-aa[1])*(bb[3]-bb[1])/max(aa[3]-aa[1],1)+bb[1];m_l=np.interp(qy,np.arange(768),ml);m_r=np.interp(qy,np.arange(768),mr);i_l=np.interp(sy,np.arange(768),il);i_r=np.interp(sy,np.arange(768),ir)
    xg=(qx-aa[0])*(bb[2]-bb[0])/max(aa[2]-aa[0],1)+bb[0];xr=(qx-(m_l+m_r)/2)*np.clip((i_r-i_l)/np.maximum(m_r-m_l,10),.65,1.5)+(i_l+i_r)/2;mix=.58 if name!='front' else .18;sx=(1-mix)*xg+mix*xr
    px=np.clip(np.rint(qx).astype(int),0,767);py=np.clip(np.rint(qy).astype(int),0,767);tx=np.clip(np.rint(sx).astype(int),0,767);ty=np.clip(np.rint(sy).astype(int),0,767)
    occ=np.maximum(0,depth[py,px]-qz);vis=np.exp(-(occ/.015)**2)*np.exp(-(dist[ty,tx]/5)**2);facing=np.clip(norm@c,0,1)
    return sample(tex,sx,sy),vis,facing

def repaint(pos,norm,pr,old):
    x,y,z=pos.T;_,fv,fn=projected('front',pos,norm);lock=smoothstep(.30,.68,fn)*smoothstep(.25,.85,fv);head=smoothstep(.18,.25,y)*(1-smoothstep(.65,.76,y));res=old.copy()
    for name in ('left','right'):
        col,vis,fac=projected(name,pos,norm);w=smoothstep(.20,.65,fac)*smoothstep(.18,.75,vis)*(1-lock);R,G,B=col.T;oldR,oldG,oldB=old.T;warm=(R>G+.025)&(R>B+.035);ow=(oldR>oldG+.025)&(oldR>oldB+.035)
        hair=pr[:,1];cloth=pr[:,2];skin=pr[:,0];hard=pr[:,3:].sum(1)
        # Protect frontal face, permit full replacement from one side view where visible.
        w*=np.where((head<.35)&warm&(~ow)&(hard<.4)&(skin<.4),.25,1)
        res+=(col-res)*((.80+.20*head)*w)[:,None]
        # Clear unphysical warm ghost tint on hair surfaces, without replacing a real eye.
        rr,gg,bb=res.T;bad=(rr>gg+.025)&(rr>bb+.02)&(~warm)
        strength=.78*head*smoothstep(.50,.85,hair)*smoothstep(.20,.65,fac)*(1-lock)*bad
        lum=res.mean(1);lav=np.column_stack([lum+.025,lum-.04,lum+.10]).clip(0,1);res+=(lav-res)*strength[:,None]
    return np.clip(res,0,1)
ids,bary,conflicts=atlas_rast(uv,S);assert conflicts==0;Y,X=np.where(ids>=0);changed=0
for i in range(0,len(Y),160000):
    yy=Y[i:i+160000];xx=X[i:i+160000];fi=ids[yy,xx];tri=f[fi];b=bary[yy,xx];w=np.column_stack([1-b[:,0]-b[:,1],b[:,0],b[:,1]])
    pos=(v[tri]*w[:,:,None]).sum(1);norm=(n[tri]*w[:,:,None]).sum(1);norm/=np.maximum(np.linalg.norm(norm,axis=1,keepdims=True),1e-6);pr=(pr0[tri]*w[:,:,None]).sum(1);old=original[yy,xx].astype(np.float32)/255;new=np.rint(repaint(pos,norm,pr,old)*255).astype(np.uint8);changed+=int((np.max(np.abs(new.astype(int)-original[yy,xx]),axis=1)>3).sum());base[yy,xx]=new
    if i%1600000==0:print('paint',i,len(Y),flush=True)
order=np.argsort(chartids,kind='stable');groups=np.split(order,np.flatnonzero(np.diff(chartids[order]))+1)
for group in groups:
    coords=uv[group].reshape(-1,2);lo=np.maximum(np.floor(coords.min(0)).astype(int)-3,0);hi=np.minimum(np.ceil(coords.max(0)).astype(int)+4,S);x0,y0=lo;x1,y1=hi;sl=np.s_[y0:y1,x0:x1];ii=ids[sl];mask=(ii>=0)&(chartids[np.maximum(ii,0)]==chartids[group[0]])
    if not mask.any():continue
    ix=distance_transform_edt(~mask,return_distances=False,return_indices=True);pad=~mask&(ii<0);base[sl][pad]=base[sl][ix[0][pad],ix[1][pad]]
Image.fromarray(base).save(a.out/'R14_baseColor.png');(a.out/'paint_receipt.json').write_text(json.dumps({'changed_texels_gt_3_levels':changed,'interior_texels':len(Y),'uv_conflicts':conflicts,'geometry_modified':False,'original_texture_sha256':hashlib.sha256((a.r12/'CHIBI01_R12_baseColor.png').read_bytes()).hexdigest()},indent=2));print('done',changed,len(Y),flush=True)
