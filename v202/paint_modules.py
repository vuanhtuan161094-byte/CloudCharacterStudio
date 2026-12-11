"""Reference-derived cloth paint. No new generated concept image.
Rectify approved REF06A's isolated sleeve outer panel and extract its cloud paint.
Dark corset palette/ornament is an authored UV approximation, not a recovered scan.
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
import numpy as np, cv2, sys
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
ref=Image.open(sys.argv[2]).convert('RGB');ref.save(out/'REF06A_source.png')
# Rectified outer face, using the existing 215x302 sleeve crop (approved REF06A).
# Corners are on purple cloth, excluding cuff gold, open lining and background.
img=np.array(Image.open(sys.argv[3]).convert('RGB').resize((215,302)))
N=1024;y,x=np.mgrid[:N,:N];t=y/(N-1);u=x/(N-1)
left=np.array([[129,32],[118,59],[91,91],[61,124],[38,146],[65,170],[103,213],[109,244]],float)
right=np.array([[171,31],[165,57],[155,91],[149,123],[145,155],[138,192],[127,236],[117,255]],float)
a=np.array([0,.17,.33,.49,.63,.76,.90,1.]);lc=np.stack([np.interp(t,a,left[:,i]) for i in range(2)],-1);rc=np.stack([np.interp(t,a,right[:,i]) for i in range(2)],-1)
# Two mirrored painted sides, with same color on the seam. Full width remains visible.
v=(1-np.cos(4*np.pi*u))/2;coords=lc+(rc-lc)*v[:,:,None]
sample=cv2.remap(img,coords[:,:,0].astype('float32'),coords[:,:,1].astype('float32'),cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE).astype(float)
base=np.array([83,47,153])[None,None,:]*(1-t[:,:,None])+np.array([151,97,218])[None,None,:]*t[:,:,None]
# reject skin/gold/grey/background pixels; retain reference purple and its pale lavender clouds.
r,g,b=sample.transpose(2,0,1);valid=(b-r>9)&(b-g>13)&(b>75);weight=cv2.GaussianBlur(valid.astype('float32'),(0,0),2.5)*(.60+.35*t)
color=base*(1-weight[:,:,None])+sample*weight[:,:,None]
# A subtle baked fabric gradient rather than strong lighting from two sources.
color+=4*np.sin(2*np.pi*u*3)[:,:,None]*(.3+.7*t[:,:,None])
Image.fromarray(np.uint8(np.clip(color,0,255))).save(out/'V202_sleeve_paint.png')
# Tailored corset: calibrated purple/black/gold palette from REF06A; use clean panel design.
# U=0 is front center. Reference-inspired angled panel seams, no tiny modeled ornaments.
phi=np.cos(2*np.pi*u);band=np.exp(-((t-.87)/.10)**2);vert=np.cos(2*np.pi*u*4)
a0=np.array([62,35,100])*(1-t[:,:,None])+np.array([35,23,64])*t[:,:,None]
a0+=np.stack([9*phi+5*vert,5*phi+3*vert,14*phi+8*vert],-1);a0=a0*(1-.4*band[:,:,None])+np.array([77,43,137])*.4*band[:,:,None]
canvas=Image.fromarray(np.uint8(np.clip(a0,0,255)));d=ImageDraw.Draw(canvas)
# Front and back paired shaped panels; borders and central diamond, restrained at sprite scale.
for cx in [0,512,1024]:
    for sign in [-1,1]:
        pts=[(cx+sign*int(142-100*tt+24*np.sin(np.pi*tt)),int(95+tt*570)) for tt in np.linspace(0,1,60)]
        d.line(pts,fill=(31,20,56),width=20,joint='curve');d.line(pts,fill=(185,123,57),width=8,joint='curve');d.line([(x+sign*2,y-2) for x,y in pts],fill=(247,206,126),width=2,joint='curve')
    d.polygon([(cx,255),(cx+40,326),(cx,400),(cx-40,326)],fill=(175,116,59));d.polygon([(cx,272),(cx+28,326),(cx,381),(cx-28,326)],fill=(129,75,212));d.polygon([(cx,272),(cx+10,326),(cx,326),(cx-28,326)],fill=(205,157,249))
for k in [745,828,915]:
    d.line([(0,k),(1024,k)],fill=(44,25,73),width=9);d.line([(0,k-5),(1024,k-5)],fill=(112,76,168),width=3)
canvas.save(out/'V202_corset_paint.png')
print('Paint modules',out)
