"""R06.1: exact source receipts, individual clean views and paint maps.
No generative concept images. Crops derive from the eight approved references.
"""
import argparse, hashlib, json, math
from pathlib import Path
from PIL import Image, ImageDraw, ImageOps, ImageFilter
import numpy as np
from scipy import ndimage as ndi

p=argparse.ArgumentParser();p.add_argument('--refs',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
manifest=json.loads((a.refs/'manifest.json').read_text())
for name,record in manifest.items():
 f=a.refs/record['filename'];assert hashlib.sha256(f.read_bytes()).hexdigest()==record['sha256'],name
 assert list(Image.open(f).size)==record['size']

def extract(name,kind,ranges):
 src=Image.open(a.refs/(name+'.webp')).convert('RGB');w,h=src.size; result=[]
 for index,(x0,x1) in enumerate(ranges):
  # Shadow below feet is deliberately excluded from body crops.
  ymax=int(h*.934) if kind=='body' else h
  tile=src.crop((int(x0*w),0,int(x1*w),ymax)); rgb=np.asarray(tile).astype(np.float32)
  # Gray studio background estimated separately at left/right boundaries per row.
  bg=(np.median(rgb[:,:8],axis=1)+np.median(rgb[:,-8:],axis=1))*.5
  delta=np.linalg.norm(rgb-bg[:,None,:],axis=2)
  if kind=='head':
   mask=(rgb[:,:,0]-rgb[:,:,1]>9)&(rgb[:,:,0]-rgb[:,:,2]>3)
  else:
   mask=delta>22
   # The floor shadow is darker than the backdrop and attached at the soles.
   bottom=int(tile.height*.93); mask[bottom:] &= rgb[bottom:].mean(axis=2)>bg[bottom:].mean(axis=1)[:,None]+2
  mask=ndi.binary_closing(mask,iterations=3);mask=ndi.binary_fill_holes(mask)
  lab,n=ndi.label(mask);counts=np.bincount(lab.ravel());counts[0]=0
  assert n>0 and counts.max()>1000,(kind,index)
  mask=lab==counts.argmax();mask=ndi.binary_fill_holes(mask)
  ys,xs=np.where(mask);box=(int(xs.min()),int(ys.min()),int(xs.max())+1,int(ys.max())+1)
  cropped=tile.crop(box); ma=Image.fromarray((mask[box[1]:box[3],box[0]:box[2]]*255).astype(np.uint8));
  rgba=cropped.convert('RGBA');rgba.putalpha(ma);rgba.save(a.out/f'{kind}_{index}_alpha.png')
  # TripoSR no-remove-bg expects a gray square RGB input, foreground 85%.
  size=768; thumb=rgba.copy();thumb.thumbnail((int(size*.85),int(size*.85)),Image.Resampling.LANCZOS)
  inp=Image.new('RGB',(size,size),(128,128,128));inp.paste(thumb,((size-thumb.width)//2,(size-thumb.height)//2),thumb);inp.save(a.out/f'{kind}_{index}_input.png')
  # Sample horizontal cross sections, top to bottom. Smooth only the measurement,
  # never the original image or facial detail.
  ar=np.asarray(ma)>127; rows=[]
  for frac in np.linspace(0,1,81):
   y=int(round(frac*(ar.shape[0]-1))); band=ar[max(0,y-2):y+3].any(axis=0); xx=np.flatnonzero(band)
   rows.append([float(xx[0]/max(1,ar.shape[1]-1)),float(xx[-1]/max(1,ar.shape[1]-1))] if len(xx) else [0.49,.51])
  result.append({'size':list(cropped.size),'source_crop':list(box),'source_x0':int(x0*w),'source_image_size':[w,h],'cross_sections':rows})
 return result
# View order as delivered: front, right profile (looks right), back, left profile.
body=extract('REF03','body',[(0,.28125),(.28125,.49),(.49,.76),(.76,1)])
# First 4 of 6 equally spaced head views; the remaining three-quarter views are kept for review.
head=extract('REF04','head',[(0,1/6),(1/6,2/6),(2/6,3/6),(3/6,4/6)])
# Construct 4-view head image atlas, extending edge colors outside silhouette
# to avoid dark gray border bleeding. Atlas does not manufacture new facial features.
S=768; atlas=Image.new('RGB',(S*2,S*2),(239,208,210))
for i in range(4):
 im=Image.open(a.out/f'head_{i}_alpha.png'); ar=np.asarray(im); mask=ar[:,:,3]>100
 if not mask.all():
  idx=ndi.distance_transform_edt(~mask,return_distances=False,return_indices=True); rgb=ar[:,:,:3][idx[0],idx[1]]
 else: rgb=ar[:,:,:3]
 tile=Image.fromarray(rgb).resize((S,S),Image.Resampling.LANCZOS);atlas.paste(tile,((i%2)*S,(i//2)*S))
atlas.save(a.out/'head_atlas.png')
# Source palette anchors picked from the approved reference appearance; new UV
# maps are authored, not alleged recovered original UVs.
palette={'skin':[248,221,222],'hair_root':[241,230,253],'hair_mid':[202,176,245],'hair_tip':[136,85,220],'cloth_dark':[56,32,102],'cloth_mid':[126,65,208],'cloth_light':[212,177,250],'gold':[218,169,91],'armor':[43,29,70],'gem':[152,80,237]}
# Anti-aliased cloud patterns: original vector motifs built from cubic Bezier
# loops and a gradient. U crosses panel, V follows fabric from waist to hem.
N=1024

def cubic(p0,p1,p2,p3,n=24):
 return [tuple((1-t)**3*p0[j]+3*(1-t)**2*t*p1[j]+3*(1-t)*t*t*p2[j]+t**3*p3[j] for j in (0,1)) for t in np.linspace(0,1,n)]

def cloud(draw,cx,cy,scale,mirror=False):
 # A continuous cloud curl silhouette rather than a repeated line-only icon.
 segs=[((0,45),(16,16),(39,12),(63,27)),((63,27),(48,-10),(89,-28),(108,2)),((108,2),(125,-18),(167,-12),(171,20)),((171,20),(199,10),(219,22),(216,43)),((216,43),(209,70),(172,72),(145,65)),((145,65),(121,83),(80,73),(62,57)),((62,57),(40,77),(9,70),(0,45))]
 pts=[]
 for seg in segs: pts+=cubic(*seg)
 def tr(pt):return (cx+(-1 if mirror else 1)*pt[0]*scale,cy+pt[1]*scale)
 draw.polygon([tr(x) for x in pts],fill=(220,190,255))
 spiral=[]
 for t in np.linspace(0,1,70):
  angle=math.pi*.2+t*math.pi*2.0;r=20*(1-t)+2;spiral.append(tr((105+r*math.cos(angle),28+r*math.sin(angle))))
 draw.line(spiral,fill=(156,102,226),width=max(2,int(7*scale)),joint='curve')

def cloth(light=False,plain=False):
 # Top of image is V=1 (tip/hem); bottom is V=0 (root/waist).
 yy=np.linspace(0,1,N)[:,None,None];root=np.array([55,27,105] if not light else [121,75,180]);tip=np.array([173,116,240] if not light else [242,218,255]);
 arr=np.broadcast_to(tip*(1-yy)+root*yy,(N,N,3)).copy();u=np.linspace(0,1,N)[None,:,None]
 arr+=7*np.cos(2*np.pi*(u*1.7+yy*.18));im=Image.fromarray(np.clip(arr,0,255).astype(np.uint8));d=ImageDraw.Draw(im)
 if not plain:
  for x,y,s,m in [(65,120,1.65,False),(930,250,1.55,True),(235,395,1.15,False)]:cloud(d,x,y,s,m)
 return im
cloth().save(a.out/'cloud_cloth.png');cloth(True,True).save(a.out/'lavender_cloth.png');cloth(False,True).save(a.out/'plain_cloth.png')
# Hair gradient, lighter central ridge and darker edges on each lock.
yy=np.linspace(0,1,N)[:,None,None];t=1-yy
root=np.array(palette['hair_root']);tip=np.array(palette['hair_tip']);arr=np.broadcast_to(root*(1-t)+tip*t,(N,N,3)).copy();u=np.linspace(0,1,N)[None,:,None];arr+=12*np.cos(2*np.pi*u);Image.fromarray(np.clip(arr,0,255).astype(np.uint8)).save(a.out/'hair_paint.png')
cal={'body':body,'head':head,'palette':palette,'source_refs':manifest,'ai_inputs':['body_0_input.png','head_0_input.png'],'multiview_note':'Single-image AI per part. Four-view silhouette measurements and four-view face projection constrain assembly; not a learned multiview reconstruction.'}
(a.out/'calibration.json').write_text(json.dumps(cal,indent=2))
print('Prepared exact references:',{k:[v['size'] for v in cal[k]] for k in ['body','head']})
