import argparse, math
from pathlib import Path
import numpy as np,trimesh
from PIL import Image,ImageDraw
from numba import njit
S=768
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

def lin(c):return np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)
def srgb(c):return np.clip(np.where(c<=.0031308,c*12.92,1.055*np.maximum(c,0)**(1/2.4)-.055),0,1)
def render(m,angle,name):
    vs=np.asarray(m.vertices,np.float32);fs=np.asarray(m.faces,np.int32);ns=np.asarray(m.vertex_normals,np.float32);rgb=lin(np.asarray(m.visual.vertex_colors[:,:3],np.float32)/255)
    p,c,r=camera(vs,angle,1024,900);z,ids,uv=rast(p,fs,1024,1024);mask=ids>=0;tri=fs[ids[mask]];b=uv[mask];w=np.column_stack([1-b[:,0]-b[:,1],b[:,0],b[:,1]])
    cc=(rgb[tri]*w[:,:,None]).sum(1);norm=(ns[tri]*w[:,:,None]).sum(1);norm/=np.maximum(np.linalg.norm(norm,axis=1,keepdims=True),1e-6)
    l=c*.75+r*(-.45)+np.array([0,.48,0]);l/=np.linalg.norm(l);cc*= (.83+.17*np.clip(norm@l,0,1))[:,None]
    out=np.full((1024,1024,3),(90,90,98),np.uint8);out[mask]=np.rint(srgb(cc)*255).astype(np.uint8);Image.fromarray(out).save(P/name)

parser=argparse.ArgumentParser();parser.add_argument('--out',type=Path,required=True);a=parser.parse_args();P=a.out.resolve();m=trimesh.load(P/'CHIBI01_R09_detail_srgb.glb',force='mesh',process=False)
for a in [0,45,90,135,180,270]:render(m,a,f'lod_{a:03}.png')
