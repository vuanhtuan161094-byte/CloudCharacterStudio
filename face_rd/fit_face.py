"""DE04 face-only R&D. Dense multi-view landmark fitting, NOT a finished head."""
import argparse, hashlib, json, math, traceback, urllib.request
from pathlib import Path
import numpy as np
import torch
from PIL import Image, ImageDraw

PIN="cad7f3ab99ebf175947e40c5252c642612aae927"
BASE="https://raw.githubusercontent.com/google-ai-edge/mediapipe/"+PIN+"/"
OBJ_URL=BASE+"mediapipe/modules/face_geometry/data/canonical_face_model.obj"
MODEL_URL="https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task"
NAMES=["front","threequarter_left","threequarter_right","profile_left","profile_right"]
YAW=np.array([0,-40,40,-80,80],np.float32)
BOUNDARIES=[0,424/2048,834/2048,1244/2048,1664/2048,1]
OVAL=[10,338,297,332,284,251,389,356,454,323,361,288,397,365,379,378,400,377,152,148,176,149,150,136,172,58,132,93,234,127,162,21,54,103,67,109]
ANCHORS=[1,4,6,33,133,263,362,61,291,13,14,152,10]
DEV="cuda" if torch.cuda.is_available() else "cpu"

def get(url,p):
    if not p.exists():
        req=urllib.request.Request(url,headers={"User-Agent":"CloudCharacterStudio-DE04"})
        with urllib.request.urlopen(req,timeout=90) as r:
            data=r.read()
        p.write_bytes(data)
    return hashlib.sha256(p.read_bytes()).hexdigest()

def load_obj(p):
    v=[]; f=[]
    for l in p.read_text().splitlines():
        s=l.split()
        if not s: continue
        if s[0]=="v": v.append([float(x) for x in s[1:4]])
        if s[0]=="f": f.append([int(x.split("/")[0])-1 for x in s[1:4]])
    v=np.array(v,np.float32); f=np.array(f,np.int64)
    assert v.shape==(468,3) and f.shape==(898,3)
    assert f.min()==0 and f.max()==467
    return v,f

def detect(sheet,model,out):
    import mediapipe as mp
    from mediapipe.tasks.python import vision
    from mediapipe.tasks.python import BaseOptions
    img=Image.open(sheet).convert("RGB")
    w,h=img.size
    if not 2.65<w/h<3.5: raise ValueError("Upload the approved five-panel face sheet, not a single portrait.")
    cfg=vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_path=str(model)),running_mode=vision.RunningMode.IMAGE,num_faces=1,min_face_detection_confidence=0.35,min_face_presence_confidence=0.4,output_facial_transformation_matrixes=True)
    obs={}; status={}; panels={}
    with vision.FaceLandmarker.create_from_options(cfg) as lm:
        for i,name in enumerate(NAMES):
            crop=img.crop((round(w*BOUNDARIES[i]),0,round(w*BOUNDARIES[i+1]),h))
            # Add a neutral horizontal border to avoid near-edge detection failure.
            pad=round(crop.width*0.12)
            padded=Image.new("RGB",(crop.width+2*pad,crop.height),(55,52,56))
            padded.paste(crop,(pad,0))
            rgb=np.asarray(padded)
            res=lm.detect(mp.Image(image_format=mp.ImageFormat.SRGB,data=rgb))
            if len(res.face_landmarks)!=1 or len(res.face_landmarks[0])<468:
                status[name]={"detected":False,"reason":"no reliable face detection; never fabricate points"}
                continue
            raw=np.array([[l.x*padded.width-pad,l.y*h,l.z*padded.width] for l in res.face_landmarks[0]],np.float32)
            xy=raw[:468,:2]
            if not np.isfinite(raw).all() or np.ptp(xy[:,1])<h*0.10:
                status[name]={"detected":False,"reason":"invalid landmark geometry"}
                continue
            status[name]={"detected":True,"landmarks":len(raw),"face_box_height_px":float(np.ptp(xy[:,1])),"out_of_crop":int(np.count_nonzero((xy[:,0]<0)|(xy[:,0]>crop.width)|(xy[:,1]<0)|(xy[:,1]>h)))}
            if status[name]["out_of_crop"]>30:
                status[name]["detected"]=False; status[name]["reason"]="too many points outside panel"; continue
            # Coordinates in crop-height units, x right / y up.
            obs[i]=np.column_stack((xy[:,0]/h,-xy[:,1]/h)).astype(np.float32)
            panels[i]=crop
            np.save(out/(name+"_landmarks.npy"),raw)
            if res.facial_transformation_matrixes:
                np.save(out/(name+"_mediapipe_pose.npy"),np.asarray(res.facial_transformation_matrixes[0]))
            draw=ImageDraw.Draw(crop.copy())
            overlay=crop.copy(); draw=ImageDraw.Draw(overlay)
            for j,(x,y) in enumerate(xy):
                color=(255,190,50) if j in ANCHORS else (70,230,195)
                r=2.5 if j in ANCHORS else 1.3
                draw.ellipse((x-r,y-r,x+r,y+r),fill=color)
            overlay.save(out/(name+"_detected.png"))
    return obs,panels,status

def T(x): return torch.as_tensor(x,dtype=torch.float32,device=DEV)

def rotation(a):
    y,p,r=a.unbind(-1)
    cy,sy=torch.cos(y),torch.sin(y)
    cp,sp=torch.cos(p),torch.sin(p)
    cr,sr=torch.cos(r),torch.sin(r)
    one,zero=torch.ones_like(y),torch.zeros_like(y)
    def m(*x): return torch.stack(x,dim=-1).reshape(-1,3,3)
    return m(cr,-sr,zero,sr,cr,zero,zero,zero,one) @ m(one,zero,zero,zero,cp,-sp,zero,sp,cp) @ m(cy,zero,sy,zero,one,zero,-sy,zero,cy)

def project(v,a,ls,t):
    return (v[None] @ rotation(a).transpose(1,2))[...,:2]*ls.exp()[:,None,None]+t[:,None,:]

def weights(v,f,ids):
    # Visibility approximation only. In profiles the far half and view-dependent contour are downweighted.
    normals=np.zeros_like(v)
    n=np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]])
    for j in range(3): np.add.at(normals,f[:,j],n)
    normals/=np.maximum(np.linalg.norm(normals,axis=1,keepdims=True),1e-7)
    if normals[[1,4,6],2].mean()<0: normals=-normals
    a=T(np.deg2rad([[YAW[i],0,0] for i in ids]))
    n=(T(normals)[None] @ rotation(a).transpose(1,2)).detach().cpu().numpy()
    w=np.clip((n[:,:,2]+0.08)/0.50,0.015,1)
    for k,i in enumerate(ids):
        w[k,OVAL]*=1 if i==0 else 0.24
        if i>=3: w[k]*=0.30
        # Central facial features get extra influence; don't assume any dense landmark is ground truth.
        w[k,ANCHORS]*=1.3
    return w

def fit(v0,f,obs,ids,initial=None,geometry=True,steps=600):
    v=T(v0 if initial is None else initial)
    v0=T(v0)
    q=torch.nn.Parameter(torch.zeros_like(v)) if geometry else torch.zeros_like(v)
    a0=T(np.deg2rad([[YAW[i],0,0] for i in ids]))
    a=torch.nn.Parameter(a0.clone())
    target=T(np.stack([obs[i] for i in ids]))
    w=T(weights(v0.cpu().numpy(),f,ids))
    scale=T([np.ptp(obs[i][:,1])/max(0.01,float(v[:,1].max()-v[:,1].min())) for i in ids])
    logscale=torch.nn.Parameter(scale.log())
    t=torch.nn.Parameter(target.mean(dim=1)-(project(v,a,logscale,torch.zeros(len(ids),2,device=DEV))).mean(dim=1).detach())
    e=np.unique(np.sort(np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]),axis=1),axis=0)
    ei=torch.as_tensor(e,dtype=torch.long,device=DEV)
    uv=v0[ei[:,0]]-v0[ei[:,1]]
    edge0=torch.linalg.norm(uv,dim=1).clamp_min(1e-3)
    adj=torch.zeros((len(v),len(v)),device=DEV)
    adj[ei[:,0],ei[:,1]]=1;adj[ei[:,1],ei[:,0]]=1
    L=torch.eye(len(v),device=DEV)-adj/adj.sum(1,keepdim=True).clamp_min(1)
    # Keep a coherent canonical mesh instead of reconstructing disconnected 2D points.
    opt=torch.optim.Adam([{"params":[a,logscale,t],"lr":0.012}]+([{"params":[q],"lr":0.006}] if geometry else []))
    trace=[]
    for step in range(steps):
        opt.zero_grad()
        delta=0.35*torch.tanh(q)
        x=v+delta
        pred=project(x,a,logscale,t)
        residual=torch.linalg.norm(pred-target,dim=-1)
        data=(w*(torch.sqrt(residual**2+0.006**2)-0.006)).sum()/w.sum()
        pose_reg=0.003*((a-a0)**2).mean()
        loss=data+pose_reg
        if geometry:
            ev=x[ei[:,0]]-x[ei[:,1]]
            edge_strain=(torch.linalg.norm(ev,dim=1)/edge0-1)
            loss=loss+0.018*(delta**2).mean()+0.04*((L@delta)**2).mean()+0.004*(edge_strain**2).mean()
        loss.backward()
        opt.step()
        with torch.no_grad():
            a[:,0].clamp_(-math.pi/2,math.pi/2)
            a[:,1:].clamp_(-0.45,0.45)
            logscale.clamp_(-4,2)
        if step in (0,steps//2,steps-1): trace.append(float(loss.detach().cpu()))
    with torch.no_grad():
        final=(v+0.35*torch.tanh(q)).cpu().numpy()
        pred=project(T(final),a,logscale,t).cpu().numpy()
        ww=w.cpu().numpy()
        err={}
        for k,i in enumerate(ids):
            r=np.linalg.norm(pred[k]-obs[i],axis=1)
            err[NAMES[i]]={"weighted_rmse_over_crop_height":float(np.sqrt(np.sum(ww[k]*r*r)/ww[k].sum())),
                           "weighted_rmse_over_face_height":float(np.sqrt(np.sum(ww[k]*r*r)/ww[k].sum())/np.ptp(obs[i][:,1])),
                           "yaw_deg":float(np.rad2deg(a[k,0].cpu().item()))}
        return final,pred,{"loss":trace,"views":err}

def obj_write(path,v,f):
    with path.open("w") as fp:
        fp.write("# Derived from MediaPipe canonical face model; geometry proxy only, not closed head\n")
        for x in v: fp.write("v %.7f %.7f %.7f\n"%tuple(x))
        for x in f: fp.write("f %d %d %d\n"%tuple(x+1))

def geometry_report(v0,v,f):
    e=np.unique(np.sort(np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]),axis=1),axis=0)
    ratio=np.linalg.norm(v[e[:,0]]-v[e[:,1]],axis=1)/np.maximum(1e-8,np.linalg.norm(v0[e[:,0]]-v0[e[:,1]],axis=1))
    area=np.linalg.norm(np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]),axis=1)*0.5
    return {"vertices":len(v),"triangles":len(f),"finite":bool(np.isfinite(v).all()),"degenerate_triangles":int((area<1e-7).sum()),"edge_strain_p95":float(np.percentile(np.abs(ratio-1),95)),"max_displacement_normalized":float(np.linalg.norm(v-v0,axis=1).max()),"closed_head":False}

def synthetic(v,f):
    known=v.copy()
    known[:,2]+=0.075*np.exp(-3*(v[:,0]**2+v[:,1]**2))
    ids=[0,1,2]
    pred=project(T(known),T(np.deg2rad([[YAW[i],0,0] for i in ids])),T(np.log([0.6,0.6,0.6])),T([[0.5,-0.5]]*3)).detach().cpu().numpy()
    obs={i:pred[k] for k,i in enumerate(ids)}
    _,_,report=fit(v,f,obs,ids,steps=200)
    assert np.isfinite(report["loss"]).all() and report["loss"][-1]<report["loss"][0]
    return report

def main(sheet,out):
    out.mkdir(parents=True,exist_ok=True)
    vendor=out.parent/"vendor";vendor.mkdir(exist_ok=True)
    receipt={"status":"FAILED","visual_acceptance":"PENDING","device":DEV,"input":sheet.name,"source_sha256":hashlib.sha256(sheet.read_bytes()).hexdigest()}
    try:
        if DEV=="cuda":
            receipt["gpu"]=torch.cuda.get_device_name(0)
        else:
            torch.set_num_threads(2)
            receipt["gpu"]=None
            receipt["cpu_note"]="Small 468-vertex fitting runs on CPU; no CUDA required."
        receipt["torch"]=torch.__version__
        obj=vendor/"canonical.obj";model=vendor/"face_landmarker.task"
        receipt["canonical_sha256"]=get(OBJ_URL,obj)
        raw=obj.read_bytes()
        # Match pinned Git blob exactly, not only the advertised topology.
        assert hashlib.sha1(("blob "+str(len(raw))+"\0").encode()+raw).hexdigest()=="0e666d1c4e75949d1639c2bcf347a38da4834164"
        receipt["model_sha256"]=get(MODEL_URL,model)
        v,f=load_obj(obj)
        v=(v-v.mean(axis=0))/np.ptp(v[:,1])
        receipt["synthetic"]=synthetic(v,f)
        obs,panels,status=detect(sheet,model,out)
        receipt["detections"]=status
        if not all(i in obs for i in (0,1,2)):
            raise RuntimeError("Need reliable front and both three-quarter detections. Inspect overlays; no fake fit.")
        ids=sorted(obs)
        # Independent camera fits for baseline, frontal-only fit, and multi-view fit.
        _,_,baseline=fit(v,f,obs,ids,geometry=False,steps=250)
        front,_,_=fit(v,f,obs,[0],steps=500)
        _,_,front_all=fit(v,f,obs,ids,initial=front,geometry=False,steps=300)
        # Leave one three-quarter image out. Optimize only the held-out camera for evaluation.
        hold=2
        train=[i for i in ids if i!=hold]
        partial,_,_=fit(v,f,obs,train,steps=650)
        _,_,hold_fit=fit(v,f,obs,[hold],initial=partial,geometry=False,steps=350)
        _,_,hold_base=fit(v,f,obs,[hold],geometry=False,steps=350)
        _,_,hold_front=fit(v,f,obs,[hold],initial=front,geometry=False,steps=350)
        final,pred,report=fit(v,f,obs,ids,steps=800)
        receipt.update({"baseline_camera_only":baseline,"frontal_only_all_views":front_all,"multi_view_fit":report,
                        "holdout":{"view":NAMES[hold],"canonical":hold_base,"front_only":hold_front,"multi_view_excluding_holdout":hold_fit},
                        "geometry":geometry_report(v,final,f)})
        assert receipt["geometry"]["finite"] and receipt["geometry"]["degenerate_triangles"]==0
        for filename,verts in [("canonical_baseline.obj",v),("front_only_proxy.obj",front),("multiview_proxy.obj",final)]:
            obj_write(out/filename,verts,f)
        for k,i in enumerate(ids):
            crop=panels[i].copy();draw=ImageDraw.Draw(crop);h=crop.height
            for face in f:
                pts=[(float(pred[k,j,0]*h),float(-pred[k,j,1]*h)) for j in face]
                draw.line(pts+[pts[0]],fill=(36,180,160),width=1)
            for x,y in obs[i]*h:
                draw.ellipse((x-1.3,-y-1.3,x+1.3,-y+1.3),fill=(255,194,40))
            crop.save(out/(NAMES[i]+"_fit_overlay.png"))
        # Independent 3D surface previews, no image projection.
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig=plt.figure(figsize=(13,7))
        for j,(name,mesh) in enumerate([("canonical",v),("front only",front),("multi-view",final)]):
            for k,az in enumerate([90,45,0]):
                ax=fig.add_subplot(3,3,j*3+k+1,projection="3d")
                ax.plot_trisurf(mesh[:,0],mesh[:,2],mesh[:,1],triangles=f,color="#dfb9a8",linewidth=0,shade=True)
                ax.set_box_aspect((np.ptp(mesh[:,0]),np.ptp(mesh[:,2]),np.ptp(mesh[:,1])))
                ax.view_init(elev=0,azim=az)
                ax.set_axis_off();ax.set_title(name+" / "+["front","45","side"][k])
        fig.tight_layout();fig.savefig(out/"surface_comparison.png",dpi=160);plt.close(fig)
        receipt["status"]="R_AND_D_PROXY_READY"
        receipt["limitations"]=["468 vertices only","open facial surface, not a full head","uncalibrated AI views","profile points may be inferred or occluded","no eyes/teeth/scalp/hair/UV/rig","no identity or aesthetic PASS","no Blender integration"]
    except Exception:
        receipt["error"]=traceback.format_exc()
        print(receipt["error"],flush=True)
        raise
    finally:
        (out/"receipt.json").write_text(json.dumps(receipt,indent=2),encoding="utf-8")
        print(json.dumps(receipt,indent=2),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--sheet",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    args=p.parse_args();main(args.sheet,args.out)
