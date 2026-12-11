"""Derive real sewn-panel silhouettes and colors from approved isolated REF06B art."""
from pathlib import Path
from PIL import Image, ImageDraw
import numpy as np,cv2,json,sys
from scipy.spatial import Delaunay
import shapely
from shapely.geometry import Polygon
out=Path(sys.argv[1]);src=Path(sys.argv[2]);im=Image.open(src).convert('RGB'); W,H=im.size
# Coordinates on the 1728x864 displayed source, then mapped to original pixels.
boxes={'outer_left':(14,460,225,674),'outer_right':(529,460,753,674),'front_left':(778,459,894,673),'front_right':(893,459,979,673),'rear':(1215,459,1495,674)}
# One full rear piece has two tails. Keep the original notch and broad sweep.
preview=Image.new('RGB',(len(boxes)*250,280),(48,49,58));dr=ImageDraw.Draw(preview)
metadata={}
for k,(name,box) in enumerate(boxes.items()):
 a=np.array(im.crop(tuple(round(v*(W/1728 if i%2==0 else H/864)) for i,v in enumerate(box))));h,w=a.shape[:2]
 hsv=cv2.cvtColor(a,cv2.COLOR_RGB2HSV);s=hsv[:,:,1].astype(float);v=hsv[:,:,2].astype(float)
 # Violet, gold and near-white silk are distinct from low-saturation gray background.
 raw=((s>49)&(v>65)) | ((v>166)&(s>13))
 mask=(raw*255).astype('uint8'); mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8));n,lab,stats,_=cv2.connectedComponentsWithStats(mask)
 if n<2:raise ValueError(name)
 mask=(lab==(1+np.argmax(stats[1:,cv2.CC_STAT_AREA]))).astype(np.uint8)*255
 # Fill only small holes and smooth edge jaggies. Keep meaningful silhouette concavities.
 contours,hier=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE);c=max(contours,key=cv2.contourArea)
 mask[:]=0;cv2.drawContours(mask,[c],-1,255,-1); mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
 yy,xx=np.where(mask>0); x0,x1,y0,y1=xx.min(),xx.max()+1,yy.min(),yy.max()+1
 a=a[y0:y1,x0:x1];mask=mask[y0:y1,x0:x1];h,w=a.shape[:2]
 # Pad texture to avoid UV edge bleed. Extend nearest interior colors to 2px outside the boundary.
 from scipy.ndimage import distance_transform_edt
 _,near=distance_transform_edt(mask==0,return_indices=True);rgb=a[near[0],near[1]];rgb[mask>0]=a[mask>0]
 rgba=np.dstack([rgb,np.full((h,w),255,np.uint8)]);Image.fromarray(rgba).save(out/f'panel_{name}.png')
 # Sample actual contour densely and use a 3.5 px interior triangulation.
 cs,_=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE);ct=max(cs,key=cv2.contourArea)
 cnt=cv2.approxPolyDP(ct,.70,True).reshape(-1,2).astype(float);poly=Polygon(cnt).buffer(0)
 if poly.geom_type!='Polygon':poly=max(poly.geoms,key=lambda x:x.area)
 boundary=np.array(poly.exterior.coords[:-1]); segs=[]
 for A,B in zip(boundary,np.roll(boundary,-1,axis=0)):
  n=max(1,int(np.ceil(np.linalg.norm(B-A)/3.0)));segs.extend([A+(B-A)*j/n for j in range(n)])
 boundary=np.array(segs)
 gx,gy=np.meshgrid(np.arange(1,w,3.5),np.arange(1,h,3.5));points=np.c_[gx.ravel(),gy.ravel()];keep=shapely.contains_xy(poly.buffer(-.8),points[:,0],points[:,1]);pts=np.vstack([boundary,points[keep]])
 pts=np.unique(np.round(pts,4),axis=0);tri=Delaunay(pts).simplices;tp=pts[tri];tg=shapely.polygons(tp);good=shapely.covers(poly.buffer(.08),tg);tri=tri[good]
 assert len(tri)>100
 used=np.unique(tri);re=np.full(len(pts),-1);re[used]=np.arange(len(used));pts=pts[used];tri=re[tri]
 norm=np.column_stack([pts[:,0]/max(w-1,1),pts[:,1]/max(h-1,1)])
 np.savez_compressed(out/f'panel_{name}.npz',uv=norm,faces=tri)
 # Preview only: original reference crop cut by its real contour.
 pic=Image.fromarray(np.dstack([a,mask]));pic.thumbnail((230,235));preview.paste(pic,(k*250+(250-pic.width)//2,8),pic);dr.text((k*250+9,250),name,fill='white')
 metadata[name]={'texture':[w,h],'vertices':len(pts),'faces':len(tri),'source_box':box,'coverage':float(mask.mean()/255),'triangulated_area':float(np.sum(shapely.area(shapely.polygons(pts[tri])))/poly.area)}
preview.save(out/'panel_source_review.jpg',quality=95);(out/'panel_patterns.json').write_text(json.dumps(metadata,indent=2));print(json.dumps(metadata,indent=2))
