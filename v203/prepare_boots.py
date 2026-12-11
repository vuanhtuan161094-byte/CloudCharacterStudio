from PIL import Image
import cv2,numpy as np,sys
from pathlib import Path
out=Path(sys.argv[1]);src=Image.open(sys.argv[2]).convert('RGB');W,H=src.size
# Four isolated boot views from REF06B. Map one complete boot per view, not the surrounding gray backdrop.
boxes=[(172,684,236,855),(699,688,788,855),(433,686,495,855),(1025,686,1109,855)]
views=[]
for box in boxes:
 a=np.asarray(src.crop(tuple(round(v*(W/1728 if i%2==0 else H/864)) for i,v in enumerate(box))));hsv=cv2.cvtColor(a,cv2.COLOR_RGB2HSV)
 m=((hsv[:,:,1]>45)&(hsv[:,:,2]>45)).astype(np.uint8);m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8));n,l,st,c=cv2.connectedComponentsWithStats(m);m=l==1+np.argmax(st[1:,cv2.CC_STAT_AREA]);y,x=np.where(m);a=a[y.min():y.max()+1,x.min():x.max()+1];m=m[y.min():y.max()+1,x.min():x.max()+1];views.append((a,m))
N=512;dst=np.zeros((N,N,3),float);total=np.zeros((N,N),float);theta=(np.arange(N)+.5)*2*np.pi/N
for k,(a,m) in enumerate(views):
 h,w=a.shape[:2];d=theta-k*np.pi/2;weight=np.maximum(0,np.cos(d))**7;proj=np.sin(d)*.49+.5
 for j in range(N):
  y=min(h-1,round(j*(h-1)/(N-1)));xs=np.flatnonzero(m[y]);xs=xs if len(xs)>1 else np.arange(w);x=np.clip(np.rint(xs.min()+proj*(xs.max()-xs.min())).astype(int),0,w-1);dst[j]+=a[y,x]*weight[:,None];total[j]+=weight
Image.fromarray(np.uint8(np.clip(dst/np.maximum(total[:,:,None],1e-9),0,255))).save(out/'V203_boot_atlas.png')
