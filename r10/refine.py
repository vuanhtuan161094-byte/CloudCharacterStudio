"""R10 local CPU: material-aware surface cleanup, validated planar UV charts and texture bake."""
import os
os.environ.setdefault('OMP_NUM_THREADS','2');os.environ.setdefault('OPENBLAS_NUM_THREADS','2')
import argparse,json,math,hashlib,struct
from pathlib import Path
import numpy as np,trimesh,cv2,shapely
from shapely.strtree import STRtree
from scipy import sparse
from scipy.sparse.csgraph import connected_components
from scipy.ndimage import distance_transform_edt,gaussian_filter1d,binary_erosion
from scipy.spatial import cKDTree
from PIL import Image,ImageDraw
from numba import njit
p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--high',type=Path,required=True);p.add_argument('--inputs',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--size',type=int,default=4096);a=p.parse_args();P=a.out;P.mkdir(parents=True,exist_ok=True);S=a.size
names=['Skin and face','Pearl lavender hair','Violet silk','Dark armor','Antique gold','Amethyst ornament'];rough=np.array([.77,.54,.68,.46,.36,.32]);metal=np.array([0,.025,.015,.30,.68,.12]);matcols=np.array([[244,198,187],[214,191,244],[139,91,209],[54,39,83],[225,177,102],[135,68,215]],np.uint8)
def log(*s):print(*s,flush=True)
def lin(c):return np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)
def srgb(c):return np.clip(np.where(c<=.0031308,c*12.92,1.055*np.maximum(c,0)**(1/2.4)-.055),0,1)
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
# Regional masks authored against the actual approved REF02 input views, not generated training labels.
def ref_labels(name,rgba):
    C=rgba[:,:,:3].astype(np.float32)/255;R,G,B=C.transpose(2,0,1);mx=C.max(2);sat=mx-C.min(2);Y,X=np.indices(R.shape)
    hair=Image.new('L',(768,768));d=ImageDraw.Draw(hair)
    polys={
    'front':[(248,180),(300,138),(355,120),(426,118),(492,131),(530,168),(539,243),(505,295),(499,313),(550,320),(609,360),(620,405),(585,430),(555,400),(510,381),(475,344),(450,314),(346,316),(306,351),(273,368),(213,395),(190,435),(168,415),(182,370),(228,347),(227,312),(271,308),(278,290),(250,260)],
    'back':[(263,126),(292,86),(327,55),(380,55),(432,74),(450,128),(480,155),(510,187),(537,231),(507,270),(482,296),(532,329),(570,363),(589,410),(558,433),(525,407),(491,391),(480,421),(459,456),(432,470),(413,461),(426,438),(424,408),(401,376),(382,340),(357,376),(337,413),(341,447),(351,458),(323,475),(292,457),(268,418),(242,407),(211,421),(183,417),(174,382),(196,357),(236,344),(237,316),(281,310),(286,288),(263,255),(257,209),(281,171)],
    'left':[(238,140),(277,119),(324,124),(365,118),(411,130),(446,142),(485,184),(502,231),(479,278),(451,295),(474,314),(521,298),(543,325),(524,352),(542,380),(542,423),(511,449),(503,489),(460,503),(424,470),(385,449),(357,410),(342,364),(332,309),(292,304),(247,277),(227,231)],
    'right':[(222,140),(270,119),(320,110),(377,120),(428,144),(474,166),(493,205),(488,261),(475,302),(435,321),(441,346),(412,370),(397,407),(370,441),(344,481),(315,500),(279,487),(256,460),(237,432),(216,409),(217,376),(237,351),(220,334),(217,305),(245,284),(245,256),(224,227)]}
    d.polygon(polys[name],fill=255)
    if name=='front':d.ellipse((410,71,489,137),fill=255)
    if name=='left':d.ellipse((378,72,479,137),fill=255)
    if name=='right':d.ellipse((285,63,396,138),fill=255)
    hair=np.asarray(hair)>0
    fm=Image.new('L',(768,768));fp={'front':[(349,211),(367,197),(397,196),(402,228),(414,264),(434,285),(451,294),(426,309),(394,316),(357,305),(340,280),(334,252),(340,228)],'left':[(264,267),(283,283),(315,295),(330,302),(309,312),(278,307),(263,290)],'right':[(447,212),(472,214),(485,246),(483,285),(458,310),(432,305),(418,281),(428,253)]}
    if name in fp:ImageDraw.Draw(fm).polygon(fp[name],fill=255)
    face=np.asarray(fm)>0
    skin=(R>G+.025)&(R>B+.015)&(R>.48)&(G>B-.10)&(sat<.38);skin&=((Y>180)&(Y<331))|((Y>337)&(Y<378)&(abs(X-384)<54))|((Y>404)&(Y<492))|((Y>480)&(Y<607)&(abs(X-384)<110))
    gold=(R>G+.018)&(G>B+.045)&(R>B+.10)&(R>.33)&~face;gold&=~((Y>474)&(Y<581)&(abs(X-384)<80)&skin);skin&=~gold
    armor=((Y<147)|((Y>318)&(Y<431)&(abs(X-384)<108))|((Y>565)&(abs(X-384)<116)))&(mx<.46)&~hair
    gem=(B>R+.10)&(R>G+.055)&(sat>.30)&(((Y<143)&(abs(X-384)<90))|((Y>335)&(Y<429)&(abs(X-384)<77))|((Y>580)&(abs(X-384)<80)))&~hair
    ids=np.full(R.shape,2,np.uint8);ids[armor]=3;ids[hair]=1;ids[gem]=5;ids[gold]=4;ids[skin]=0;ids[face]=0;return ids
m=trimesh.load(a.source,force='mesh',process=False);v0=np.asarray(m.vertices,np.float32).copy();v=v0.copy();f=np.asarray(m.faces,np.int32);rgb0=np.asarray(m.visual.vertex_colors[:,:3],np.float32)/255;n0=np.asarray(m.vertex_normals,np.float32)
assert len(f)==180000
probs=np.zeros((len(v),6),np.float32);weights=np.zeros(len(v),np.float32)
for name,angle in [('front',0),('left',90),('back',180),('right',270)]:
    rgba=np.array(Image.open(a.inputs/f'{name}.png').convert('RGBA'));mask=rgba[:,:,3]>127;labels=ref_labels(name,rgba);preview=matcols[labels].copy();preview[~mask]=[65,65,70];Image.fromarray(preview).save(P/f'mask_{name}.png')
    q,c,r=camera(v,angle);z,ids,_=rast(q,f,768,768);sil=ids>=0;aa=bounds(sil);bb=bounds(mask);yy=(q[:,1]-aa[1])*(bb[3]-bb[1])/(aa[3]-aa[1])+bb[1]
    ml,mr=rows(sil);il,ir=rows(mask);t=np.arange(768);m_l=np.interp(q[:,1],t,ml);m_r=np.interp(q[:,1],t,mr);i_l=np.interp(yy,t,il);i_r=np.interp(yy,t,ir)
    xg=(q[:,0]-aa[0])*(bb[2]-bb[0])/(aa[2]-aa[0])+bb[0];xr=(q[:,0]-(m_l+m_r)/2)*np.clip((i_r-i_l)/np.maximum(m_r-m_l,10),.65,1.5)+(i_l+i_r)/2;mix=.18 if name in ('front','back') else .42;xx=(1-mix)*xg+mix*xr
    xx=np.clip(np.rint(xx).astype(int),0,767);yy=np.clip(np.rint(yy).astype(int),0,767);px=np.clip(np.rint(q[:,0]).astype(int),0,767);py=np.clip(np.rint(q[:,1]).astype(int),0,767)
    dist,nn=distance_transform_edt(~binary_erosion(mask,iterations=1),return_indices=True);_,di=distance_transform_edt(~sil,return_indices=True);dep=z[di[0,py,px],di[1,py,px]];facing=np.clip(n0@c,0,1);occ=np.maximum(0,dep-q[:,2]);w=facing**3*np.exp(-(occ/.015)**2)*np.exp(-(dist[yy,xx]/8)**2);lab=labels[nn[0,yy,xx],nn[1,yy,xx]];probs[np.arange(len(v)),lab]+=w;weights+=w;log('semantic',name,int((w>.05).sum()))
R,G,B=rgb0.T;mx=rgb0.max(1);sat=mx-rgb0.min(1);x,y,z=v.T;facezone=(y>.23)&(y<.66)&(abs(x)<.29)&(z>.085);hairzone=(y>.30)|((y>-.17)&(z<-.045));skin=(R>G+.025)&(R>B+.015)&(R>.46)&(G>B-.13)&(sat<.39);gold=(R>G+.015)&(G>B+.038)&(R>B+.085)&(R>.31)
prior=np.full(len(v),2,np.int32);prior[(mx<.44)&((y>.76)|(y<-.58)|((y>.05)&(y<.29)&(abs(x)<.20)))]=3;prior[hairzone]=1;prior[skin&(facezone|((abs(x)>.28)&(y>-.32)&(y<.08))|((abs(x)<.21)&(y<-.22)&(y>-.62)))]=0;prior[gold&~(facezone&skin)]=4;prior[facezone&(skin|((mx<.52)&(z>.23)))]=0
probs[np.arange(len(v)),prior]+=.14+.30*np.exp(-weights/.2);probs[facezone&skin,0]+=.6;probs[gold&~(facezone&skin),4]+=.55
edges=m.edges_unique.astype(np.int32);d=np.linalg.norm(v[edges[:,0]]-v[edges[:,1]],axis=1);cd=np.linalg.norm(rgb0[edges[:,0]]-rgb0[edges[:,1]],axis=1);nd=np.clip(np.sum(n0[edges[:,0]]*n0[edges[:,1]],axis=1),0,1);w=(.06+.94*nd**3)*np.exp(-(cd/.23)**2)/np.maximum(d,1e-4);A=sparse.csr_matrix((np.r_[w,w],(np.r_[edges[:,0],edges[:,1]],np.r_[edges[:,1],edges[:,0]])),shape=(len(v),len(v)),dtype=np.float32);A=sparse.diags(1/np.maximum(np.asarray(A.sum(1)).ravel(),1e-6))@A;probs/=np.maximum(probs.sum(1,keepdims=True),1e-7);anchor=probs.copy()
for _ in range(9):probs=.64*anchor+.36*(A@probs)
fp=probs[f].mean(1);label=fp.argmax(1).astype(np.int32);adj=m.face_adjacency;FA=sparse.csr_matrix((np.ones(len(adj)*2,np.float32),(np.r_[adj[:,0],adj[:,1]],np.r_[adj[:,1],adj[:,0]])),shape=(len(f),len(f)))
for _ in range(2):
    votes=FA@np.eye(6,dtype=np.float32)[label];best=votes.argmax(1);upd=(votes.max(1)>=3)&(fp.max(1)<.76);label[upd]=best[upd]
log('material counts',dict(zip(names,np.bincount(label,minlength=6).tolist())))
# Local skin relaxation only, no arbitrary cuts to fused costume.
sw=np.clip((probs[:,0]-.65)/.35,0,1)*facezone*(mx>.59)*(sat<.31)
for _ in range(3):
    delta=A@v-v;nn=n0*np.sum(delta*n0,axis=1,keepdims=True);v+=.15*sw[:,None]*(.35*delta+.65*nn)
shift=v-v0;mag=np.linalg.norm(shift,axis=1);v=v0+shift*np.minimum(1,.0012/np.maximum(mag,1e-8))[:,None];mesh=trimesh.Trimesh(v,f,process=False);assert mesh.is_watertight and mesh.euler_number==m.euler_number
n=np.asarray(mesh.vertex_normals,np.float32);fn=np.asarray(mesh.face_normals,np.float32);cent=v[f].mean(1);log('modified vertices',int((np.linalg.norm(v-v0,axis=1)>1e-6).sum()))
# Connected chart candidates from signed dominant normal and spatial blocks.
axes=np.argmax(abs(fn),axis=1);direction=axes*2+(fn[np.arange(len(fn)),axes]<0);voxel=np.floor((cent-v.min(0))/.20).astype(np.int32);_,group=np.unique(np.column_stack([direction,voxel]),axis=0,return_inverse=True);same=group[adj[:,0]]==group[adj[:,1]];aa=adj[same];G=sparse.csr_matrix((np.ones(len(aa)*2,np.int8),(np.r_[aa[:,0],aa[:,1]],np.r_[aa[:,1],aa[:,0]])),shape=(len(f),len(f)));_,comp=connected_components(G,directed=False);order=np.argsort(comp,kind='stable');groups=np.split(order,np.flatnonzero(np.diff(comp[order]))+1);charts=[];splits=0;overlap_pairs=0
# Exact positive-area triangle overlap tests inside each chart; split conflicting sheets.
def chart_split(idx,ax):
    global splits,overlap_pairs
    pts=v[f[idx]][:,:,[k for k in range(3) if k!=ax]].astype(np.float64)
    if len(idx)>1:
        poly=shapely.polygons(pts);tr=STRtree(poly);ii,jj=tr.query(poly);sel=ii<jj;ii=ii[sel];jj=jj[sel]
        if len(ii):
            area=shapely.area(shapely.intersection(poly[ii],poly[jj]));bad=area>1e-12
            if bad.any():
                overlap_pairs+=int(bad.sum());splits+=1;so=np.argsort(cent[idx,ax],kind='stable');h=len(idx)//2;chart_split(idx[so[:h]],ax);chart_split(idx[so[h:]],ax);return
    density=1.4 if np.mean(fp[idx,0])>.65 and np.mean(cent[idx,1])>.22 else 1.;q=(pts-pts.reshape(-1,2).min(0))*density;charts.append((idx,q.astype(np.float32),q.reshape(-1,2).max(0)))
for idx in groups:chart_split(idx,int(axes[idx[0]]))
log('charts',len(charts),'splits',splits,'overlap pairs',overlap_pairs)
PAD=3
def pack(scale):
    sizes=np.array([np.ceil(c[2]*scale).astype(int)+2*PAD+2 for c in charts]);rot=sizes[:,0]<sizes[:,1];sizes[rot]=sizes[rot][:,::-1];order=np.lexsort((-sizes[:,0],-sizes[:,1]));shelves=[];cursor=0;places=np.zeros((len(charts),2),int)
    for i in order:
        w,h=sizes[i];best=-1;score=10**12
        for j,(sy,sh,sx) in enumerate(shelves):
            if h<=sh and sx+w<=S:
                sc=(sh-h)*w+(S-sx-w)*.035
                if sc<score:score=sc;best=j
        if best<0:
            if cursor+h>S or w>S:return None
            places[i]=[0,cursor];shelves.append([cursor,h,w]);cursor+=h
        else:
            sy,sh,sx=shelves[best];places[i]=[sx,sy];shelves[best][2]+=w
    return places,rot,sizes,cursor
low=80.;high=1300.;best=None
for _ in range(12):
    sc=(low+high)/2;res=pack(sc)
    if res is None:high=sc
    else:low=sc;best=res
assert best is not None
placement,rotate,sizes,usedheight=best;uv=np.zeros((len(f),3,2),np.float32);chartids=np.empty(len(f),np.int32)
for i,(idx,q,e) in enumerate(charts):
    if rotate[i]:q=q[:,:,::-1].copy()
    uv[idx]=q*low+placement[i]+PAD+.5;chartids[idx]=i
log('packed scale',low,'height',usedheight,'size',S)
np.savez_compressed(P/'uv_layout.npz',v=v,f=f,n=n,uv=uv,chart_ids=chartids,labels=label,probs=probs,source_color=rgb0)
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
ids,bary,conflicts=atlas_rast(uv,S);log('UV interior collisions',conflicts);assert conflicts==0
valid=ids>=0;Y,X=np.where(valid);log('occupied pixels',len(Y));hi=np.load(a.high);hv=np.asarray(hi['v'],np.float32);hc=lin(hi['rgb'].astype(np.float32)/255);hm=trimesh.Trimesh(hv,hi['f'],process=False);hn=np.asarray(hm.vertex_normals,np.float32);tree=cKDTree(hv)
base=np.zeros((S,S,3),np.uint8);mr=np.zeros((S,S,3),np.uint8);mr[:,:,1]=255;maskcolor=np.zeros((S,S,3),np.uint8)
for i in range(0,len(Y),100000):
    yy=Y[i:i+100000];xx=X[i:i+100000];fi=ids[yy,xx];tri=f[fi];b=bary[yy,xx];w=np.column_stack([1-b[:,0]-b[:,1],b[:,0],b[:,1]]);pos=(v[tri]*w[:,:,None]).sum(1);norm=(n[tri]*w[:,:,None]).sum(1);norm/=np.maximum(np.linalg.norm(norm,axis=1,keepdims=True),1e-6)
    d,nn=tree.query(pos,k=4,workers=2);alignment=np.clip(np.einsum('ijk,ik->ij',hn[nn],norm),0,1);score=(.035+alignment**5)/np.maximum(d,.0009)**2;C=(hc[nn]*score[:,:,None]).sum(1)/np.maximum(score.sum(1,keepdims=True),1e-9);old=(lin(rgb0[tri])*w[:,:,None]).sum(1);confidence=alignment.max(1)*np.exp(-(d[:,0]/.012)**2);C=old+(C-old)*confidence[:,None]*.87
    lab=label[fi];pr=(probs[tri]*w[:,:,None]).sum(1);rgb=srgb(C);R,G,B=rgb.T;sat=rgb.max(1)-rgb.min(1);bright=rgb.mean(1);hair=(lab==1)&(pr[:,1]>.66)&(bright>.27)&(bright<.79)&(sat<.12)&(B>=R-.035);cloth=(lab==2)&(pr[:,2]>.70)&(bright>.22)&(bright<.64)&(sat<.085)&(B>=R-.02);target=np.column_stack([bright-.008,bright-.075,bright+.14]).clip(0,1);strength=(.50*hair+.42*cloth)*np.clip((.14-sat)/.14,0,1);rgb+=(target-rgb)*strength[:,None];base[yy,xx]=np.rint(rgb.clip(0,1)*255).astype(np.uint8);mr[yy,xx,0]=255;mr[yy,xx,1]=np.rint((pr@rough).clip(0,1)*255).astype(np.uint8);mr[yy,xx,2]=np.rint((pr@metal).clip(0,1)*255).astype(np.uint8);maskcolor[yy,xx]=matcols[lab]
    if i%1000000==0:log('baked',i,'/',len(Y))
# Extend each UV chart to its rectangle padding independently.
for i,(idx,q,e) in enumerate(charts):
    x,y=placement[i];w,h=sizes[i];sl=np.s_[y:y+h,x:x+w];mask=valid[sl]
    if not mask.any():
        c=np.rint(rgb0[f[idx].ravel()].mean(0)*255).astype(np.uint8);ll=int(np.bincount(label[idx],minlength=6).argmax());base[sl]=c;mr[sl]=[255,int(rough[ll]*255),int(metal[ll]*255)];maskcolor[sl]=matcols[ll];continue
    ix=distance_transform_edt(~mask,return_distances=False,return_indices=True);base[sl]=base[sl][ix[0],ix[1]];mr[sl]=mr[sl][ix[0],ix[1]];maskcolor[sl]=maskcolor[sl][ix[0],ix[1]]
Image.fromarray(base).save(P/'CHIBI01_R10_baseColor.png');Image.fromarray(mr).save(P/'CHIBI01_R10_metallicRoughness.png');Image.fromarray(maskcolor).save(P/'CHIBI01_R10_material_regions.png');log('atlas images saved')
# Actual GLB: duplicated UV seam vertices, consistent normals, independent material groups.
key=np.column_stack([f.ravel(),chartids.repeat(3)]);unique,idx,inv=np.unique(key,axis=0,return_index=True,return_inverse=True);newuv=(uv.reshape(-1,2)[idx]+.5)/S;nv=v[unique[:,0]];nn=n[unique[:,0]];ff=inv.reshape(-1,3).astype(np.uint32);blob=bytearray();views=[];acc=[]
def append_bytes(data,target=None):
    blob.extend(b'\0'*((-len(blob))%4));off=len(blob);blob.extend(data);q={'buffer':0,'byteOffset':off,'byteLength':len(data)}
    if target:q['target']=target
    views.append(q);return len(views)-1
def accessor(arr,kind,component=5126,target=34962):
    arr=np.ascontiguousarray(arr,dtype='<f4' if component==5126 else '<u4');q={'bufferView':append_bytes(arr.tobytes(),target),'componentType':component,'count':len(arr),'type':kind}
    if kind=='VEC3' and target==34962:q.update(min=arr.min(0).tolist(),max=arr.max(0).tolist())
    acc.append(q);return len(acc)-1
materials=[];nodes=[];meshes=[]
# Each node owns only its used seam vertices, for editability and correct counts in importers.
for i,name in enumerate(names):
    sel=label==i
    if not sel.any():continue
    used,remap=np.unique(ff[sel].ravel(),return_inverse=True);attrs={'POSITION':accessor(nv[used],'VEC3'),'NORMAL':accessor(nn[used],'VEC3'),'TEXCOORD_0':accessor(newuv[used],'VEC2')};mi=len(materials);materials.append({'name':name,'pbrMetallicRoughness':{'baseColorTexture':{'index':0},'metallicRoughnessTexture':{'index':1},'baseColorFactor':[1,1,1,1],'metallicFactor':1,'roughnessFactor':1},'doubleSided':True});prim={'attributes':attrs,'indices':accessor(remap,'SCALAR',5125,34963),'material':mi,'mode':4};meshes.append({'name':name,'primitives':[prim]});nodes.append({'mesh':len(meshes)-1,'name':name})
imgs=[{'name':name,'bufferView':append_bytes((P/name).read_bytes()),'mimeType':'image/png'} for name in ['CHIBI01_R10_baseColor.png','CHIBI01_R10_metallicRoughness.png']];blob.extend(b'\0'*((-len(blob))%4));doc={'asset':{'version':'2.0','generator':'CHIBI01 R10 CPU chart bake'},'scene':0,'scenes':[{'nodes':list(range(len(nodes)))}],'nodes':nodes,'meshes':meshes,'materials':materials,'images':imgs,'textures':[{'sampler':0,'source':0},{'sampler':0,'source':1}],'samplers':[{'magFilter':9729,'minFilter':9729,'wrapS':33071,'wrapT':33071}],'accessors':acc,'bufferViews':views,'buffers':[{'byteLength':len(blob)}]};j=json.dumps(doc,separators=(',',':')).encode();j+=b' '*((-len(j))%4);file=P/'CHIBI01_R10_UV.glb';file.write_bytes(struct.pack('<III',0x46546c67,2,28+len(j)+len(blob))+struct.pack('<II',len(j),0x4e4f534a)+j+struct.pack('<II',len(blob),0x004e4942)+blob);log('GLB exported',file.stat().st_size)
# Real CPU texture samples. Approximate studio lighting, not a Blender render.
for angle in [0,45,90,135,180,270,315]:
    q,c,r=camera(v,angle,1024,900);zb,ii,bb=rast(q,f,1024,1024);vis=ii>=0;fi=ii[vis];tri=f[fi];b=bb[vis];w=np.column_stack([1-b[:,0]-b[:,1],b[:,0],b[:,1]]);tex=(uv[fi]*w[:,:,None]).sum(1);u=tex[:,0];t=tex[:,1]
    def sample(img):
        x0=np.clip(np.floor(u).astype(int),0,S-2);y0=np.clip(np.floor(t).astype(int),0,S-2);du=u-x0;dt=t-y0;return (img[y0,x0]*(1-du)[:,None]*(1-dt)[:,None]+img[y0,x0+1]*du[:,None]*(1-dt)[:,None]+img[y0+1,x0]*(1-du)[:,None]*dt[:,None]+img[y0+1,x0+1]*du[:,None]*dt[:,None])/255
    col=lin(sample(base));pbr=sample(mr);norm=(n[tri]*w[:,:,None]).sum(1);norm/=np.maximum(np.linalg.norm(norm,axis=1,keepdims=True),1e-6);l=c*.75+r*(-.45)+np.array([0,.48,0]);l/=np.linalg.norm(l);h=c+l;h/=np.linalg.norm(h);diffuse=.87+.13*np.clip(norm@l,0,1);spec=np.clip(norm@h,0,1)**(10+40*(1-pbr[:,1]));col=col*diffuse[:,None]+spec[:,None]*(.012+.055*pbr[:,2])[:,None];canvas=np.full((1024,1024,3),(90,90,98),np.uint8);canvas[vis]=np.rint(srgb(col)*255).astype(np.uint8);Image.fromarray(canvas).save(P/f'color_{angle:03}.png');canvas[vis]=matcols[label[fi]];Image.fromarray(canvas).save(P/f'material_{angle:03}.png')
rec={'status':'UV_TEXTURE_CANDIDATE_NOT_FINAL','source_sha256':hashlib.sha256(a.source.read_bytes()).hexdigest(),'faces':len(f),'geometric_vertices':len(v),'uv_split_vertices':len(nv),'atlas_size':S,'atlas_charts':len(charts),'overlap_chart_splits':splits,'positive_area_overlaps_detected_and_split':overlap_pairs,'atlas_pixel_interior_conflicts':conflicts,'baked_pixels':len(Y),'material_faces':dict(zip(names,np.bincount(label,minlength=6).tolist())),'watertight_before_uv_split':bool(mesh.is_watertight),'euler':int(mesh.euler_number),'max_vertex_displacement':float(np.linalg.norm(v-v0,axis=1).max()),'modified_vertices':int((np.linalg.norm(v-v0,axis=1)>1e-6).sum()),'volume_change_pct':100*(mesh.volume/m.volume-1),'render':'CPU UV texture rasterizer, not Blender/PBR validation','maps':'Baked reference paint; estimated metallic and roughness, not recovered true PBR','separation':'Material surface groups only; fused hair/cloth geometry not physically separated','rig':'NOT_DONE','sha256':hashlib.sha256(file.read_bytes()).hexdigest()};(P/'manifest.json').write_text(json.dumps(rec,indent=2));log(json.dumps(rec,indent=2))
