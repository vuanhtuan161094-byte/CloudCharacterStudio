import os
os.environ['OPENBLAS_NUM_THREADS']='2'
import numpy as np, cv2, json, struct, math, argparse
from PIL import Image,ImageDraw
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--r10',type=Path,required=True);p.add_argument('--r11',type=Path,required=True);p.add_argument('--r12',type=Path,required=True);p.add_argument('--premium-script',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
# load functions without running the R12 pipeline
src=a.premium_script.read_text();start=src.index('@njit(cache=True)\ndef rast');end=src.index('def bounds(mask)');exec('from numba import njit\n'+src[start:end].replace('cache=True','cache=False'))
D=np.load(a.r10/'uv_layout.npz');E=np.load(a.r11/'geometry.npz');v0=D['v'];v1=E['v'];f=D['f'];uv=D['uv'];
def ss(a,b,x):
 t=np.clip((x-a)/(b-a),0,1);return t*t*(3-2*t)
x,y,z=v0.T;fm=ss(.18,.26,y)*(1-ss(.58,.68,y))*(1-ss(.24,.32,np.abs(x)))*ss(.045,.135,z);v=v0+(v1-v0)*fm[:,None]
q,c,r=camera(v,0,1024,900);zb,ids,bb=rast(q,f,1024,1024);vis=ids>=0;fi=ids[vis];b=bb[vis];w=np.column_stack([1-b[:,0]-b[:,1],b[:,0],b[:,1]]);tex=(uv[fi]*w[:,:,None]).sum(1);base=np.array(Image.open(a.r12/'CHIBI01_R12_baseColor.png').convert('RGB'));p=np.zeros((1024,1024,3),np.uint8);p[vis]=base[np.clip(np.rint(tex[:,1]).astype(int),0,4095),np.clip(np.rint(tex[:,0]).astype(int),0,4095)];
prob=np.zeros((1024,1024,6),np.float32);prob[vis]=(D['probs'][f[fi]]*w[:,:,None]).sum(1)
# gold masks in tightly selected regions, avoid skin
regions={'Crown':(440,60,626,204),'Collar':(506,418,576,462),'Left shoulder':(431,426,493,481),'Right shoulder':(580,426,644,490),'Waist':(506,531,574,574),'Left knee':(460,749,539,846),'Right knee':(548,749,606,846),'Left ankle':(450,858,535,943),'Right ankle':(533,858,595,943)}
R,G,B=p.astype(np.float32).transpose(2,0,1);m=(R-G>8)&(G-B>10)&(R>80)&(prob[:,:,4]>.28)&vis
combined=np.zeros(m.shape,np.uint8)
for name,(x0,y0,x1,y1) in regions.items():
 mm=(m[y0:y1,x0:x1]*255).astype(np.uint8);mm=cv2.morphologyEx(mm,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8));mm=cv2.morphologyEx(mm,cv2.MORPH_OPEN,np.ones((2,2),np.uint8));mm=cv2.erode(mm,np.ones((3,3),np.uint8));num,lab,stat,ctr=cv2.connectedComponentsWithStats(mm);mm=np.where((lab>0)&(stat[lab,cv2.CC_STAT_AREA]>=12),255,0).astype(np.uint8);combined[y0:y1,x0:x1]=mm;print(name,int((mm>0).sum()),num-1)
im=np.array(Image.open(a.r12/'color_000.png').convert('RGB'));o=im.copy();o[combined>0]=(np.array([255,55,80])*.7+o[combined>0]*.3).astype(np.uint8);out=Image.fromarray(o);dr=ImageDraw.Draw(out)
for name,rect in regions.items():dr.rectangle(rect,outline='white',width=1);dr.text(rect[:2],name,fill='white')
out.save(a.out/'ornament_mask.png');np.savez_compressed(a.out/'projection.npz',v=v,f=f,uv=uv,z=zb,ids=ids,colors=p,prob=prob,mask=combined,regions=json.dumps(regions),q=q)
