"""Simplified clean cloud paint inspired by approved REF06A; texture only.
The reference crop is retained for comparison, not presented as our model.
"""
from PIL import Image,ImageDraw
from pathlib import Path
import numpy as np,sys
from math import pi,sin,cos
out=Path(sys.argv[2]);out.mkdir(exist_ok=True,parents=True)
im=Image.open(sys.argv[1]).convert('RGB');w,h=im.size
im.crop((round(20*w/1774),round(425*h/887),round(235*w/1774),round(727*h/887))).save(out/'sleeve_reference.png')
N=1024;Y,X=np.mgrid[:N,:N];t=Y/(N-1);u=X/(N-1)
a=np.array([91,49,160])*(1-t[:,:,None])+np.array([155,94,225])*t[:,:,None];a+=np.sin(2*pi*u*4)[:,:,None]*2.5
im=Image.fromarray(np.uint8(np.clip(a,0,255)));d=ImageDraw.Draw(im)
def bez(ps):
 return [tuple(sum(ps[i][j]*c*(1-t)**(3-i)*t**i for i,c in enumerate([1,3,3,1])) for j in range(2)) for t in np.linspace(0,1,30)]
seg=[[(0,180),(28,118),(60,99),(99,122)],[(99,122),(69,77),(103,32),(146,42)],[(146,42),(180,45),(195,69),(181,100)],[(181,100),(205,70),(252,70),(269,113)],[(269,113),(300,86),(345,108),(352,143)],[(352,143),(379,170),(351,203),(311,200)],[(311,200),(282,231),(239,223),(220,202)],[(220,202),(189,237),(142,233),(113,207)],[(113,207),(74,233),(18,213),(0,180)]]
for cx in [256,768]:
 def tr(p):return (cx-176+p[0],690+p[1])
 pts=[tr(p) for sg in seg for p in bez(sg)];d.polygon(pts,fill=(221,188,251))
 for ccx,ccy,rad in [(137,119,46),(272,156,32)]:
  pts=[]
  for i in range(80):
   tt=i/79;ang=2.1*pi*tt+pi*.15;rr=rad*(1-tt)*.95+2;pts.append(tr((ccx+rr*cos(ang),ccy+rr*sin(ang))))
  for i in range(79):d.line([pts[i],pts[i+1]],fill=(151,91,224),width=max(3,round(14*(1-i/100))))
im.save(out/'sleeve_baseColor.png')
