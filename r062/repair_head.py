"""R06.2: continuous face surface from approved front/profile proportions.
Bake a seam-safe UV map from the approved visible face. Hidden skin is an authored
color field, not an AI-recovered scan. No new generated reference or R05 mesh.
"""
import argparse,json,math
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import distance_transform_edt,map_coordinates
p=argparse.ArgumentParser();p.add_argument('--prep',type=Path,required=True);a=p.parse_args();out=a.prep
cal=json.loads((out/'calibration.json').read_text())
# Normalized bottom of neck -> skull top. Width/side profile authored from REF04,
# ignoring protruding ears and background extrema. PCHIP preserves smooth slopes.
t=np.array([0,.06,.13,.19,.24,.29,.35,.42,.50,.58,.67,.76,.84,.91,.96,.99,1.])
rx=np.array([.086,.071,.063,.069,.112,.161,.201,.228,.239,.245,.245,.226,.197,.151,.100,.045,.001])
front=np.array([-.080,-.068,-.061,-.065,-.118,-.177,-.204,-.214,-.219,-.228,-.224,-.207,-.171,-.125,-.078,-.026,.018])
back=np.array([.086,.069,.068,.083,.115,.173,.208,.237,.251,.259,.256,.237,.211,.170,.124,.071,.018])
# Preserve the scale of the previous assembly, replace only the distorted head.
# The local nose and socket displacements are subtle and continuous.
fx,ff,fb=[PchipInterpolator(t,q) for q in (rx,front,back)]
def surface(tt,theta):
    rr=fx(tt); f=ff(tt); b=fb(tt); mid=(f+b)*.5; c=np.cos(theta); x=rr*np.sin(theta)
    y=mid-np.where(c>=0,(mid-f)*np.maximum(c,0)**.63,(b-mid)*c)
    # front center nose, subtle lips and cheek/eye relief. Never deform rear skull.
    mask=np.clip(c,0,1)**3
    y-=mask*(.022*np.exp(-(x/.048)**2-((tt-.356)/.038)**2)+.004*np.exp(-(x/.055)**2-((tt-.282)/.018)**2))
    y+=mask*.007*np.exp(-((np.abs(x)-.10)/.057)**2-((tt-.45)/.048)**2)
    return x,y,1.30+.70*tt
N=104;K=128
T,A=np.meshgrid(np.linspace(0,1,N+1),np.linspace(-math.pi,math.pi,K,endpoint=False),indexing='ij')
X,Y,Z=surface(T,A); verts=np.stack([X,Y,Z],axis=-1).reshape(-1,3)
faces=[]
for i in range(N):
    for j in range(K):faces.append([i*K+j,i*K+(j+1)%K,(i+1)*K+(j+1)%K,(i+1)*K+j])
faces += [list(reversed(range(K))),list(range(N*K,(N+1)*K))]
(out/'R062_head_surface.json').write_text(json.dumps({'vertices':verts.tolist(),'faces':faces,'uv':np.stack([(A+math.pi)/(2*math.pi),T],axis=-1).reshape(-1,2).tolist(),'rings':N+1,'segments':K,'method':'smooth REF04-calibrated authored surface, not raw AI head'}))
# Bake front visible detail into a continuous angular UV, blend into the back
# reference's skin colors. No face details are duplicated on side/back.
ref=np.array(Image.open(out/'head_0_alpha.png').convert('RGBA'),dtype=float)/255
rear=np.array(Image.open(out/'head_2_alpha.png').convert('RGBA'),dtype=float)/255
W=2048;H=1024
TT,AA=np.meshgrid(np.linspace(1,0,H),np.linspace(-math.pi,math.pi,W),indexing='ij');XX,YY,ZZ=surface(TT,AA)
head_w=.70*cal['head'][0]['size'][0]/cal['head'][0]['size'][1]
px=(XX/head_w+.5)*(ref.shape[1]-1);py=(1-TT)*(ref.shape[0]-1)
coords=np.stack([py,px]);alpha=map_coordinates(ref[:,:,3],coords,order=1,mode='constant',cval=0)
front_rgb=np.stack([map_coordinates(ref[:,:,k],coords,order=1,mode='nearest') for k in range(3)],axis=-1)
# Rear sample around centerline avoids ears/edge/background.
yr=np.clip(((1-TT[:,0])*(rear.shape[0]-1)).astype(int),0,rear.shape[0]-1)
row=np.median(rear[yr,rear.shape[1]//2-8:rear.shape[1]//2+8,:3],axis=1)
row=np.clip(row,[.70,.48,.50],[1,.92,.94]);row=.65*row+.35*np.array([.95,.81,.83])
edge=distance_transform_edt(ref[:,:,3]>.5)
edge_weight=np.clip(map_coordinates(edge,coords,order=1,mode='constant',cval=0)/3,0,1)
# Remove low-chroma backdrop leakage at outer cheeks/neck; preserve central eyes.
backdrop=((np.abs(XX)>.155)|(TT<.22)) & (front_rgb[:,:,0]-front_rgb[:,:,1]<.055) & (front_rgb[:,:,0]<.83)
w=np.clip((np.cos(AA)-.08)/.46,0,1);w=w*w*(3-2*w)*alpha*edge_weight*(~backdrop)
rgb=front_rgb*w[:,:,None]+row[:,None,:]*(1-w[:,:,None]);rgb[:,-1]=rgb[:,0]
Image.fromarray(np.uint8(np.clip(rgb*255,0,255))).save(out/'R062_face_uv.png')
assert np.isfinite(verts).all() and len(faces)==N*K+2
print('R062 calibrated head: ',len(verts),'vertices; baked 2048x1024 seam-safe face UV')
