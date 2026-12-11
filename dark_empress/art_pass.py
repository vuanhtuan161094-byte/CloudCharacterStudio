"""Native mesh + PBR material art pass. No reference-image projection."""
import bpy
import numpy as np

def principled(obj):
    for mat in obj.data.materials:
        if mat and mat.use_nodes:
            for node in mat.node_tree.nodes:
                if node.type=="BSDF_PRINCIPLED":
                    yield mat,node

def pixels(image):
    w,h=map(int,image.size)
    assert w>0 and h>0
    a=np.empty(w*h*4,dtype=np.float32)
    image.pixels.foreach_get(a)
    return a.reshape((h,w,4))

def replace_diffuse(mat,node,name,process):
    sock=node.inputs["Base Color"]
    if not sock.is_linked:
        col=np.array(sock.default_value,dtype=np.float32).reshape((1,1,4))
        sock.default_value=tuple(process(col)[0,0])
        return {"mode":"constant"}
    src=sock.links[0].from_node
    if src.type!="TEX_IMAGE" or src.image is None:
        return {"mode":"unsupported_source","node":src.type}
    old=src.image
    # Preserve alpha exactly and keep simple image -> PBR graph for glTF.
    a=pixels(old)
    new_a=np.clip(process(a.copy()),0,1).astype(np.float32)
    new_a[...,3]=a[...,3]
    h,w=a.shape[:2]
    img=bpy.data.images.new(name,width=w,height=h,alpha=True,float_buffer=False)
    img.colorspace_settings.name=old.colorspace_settings.name
    img.pixels.foreach_set(new_a.reshape(-1))
    img.update()
    img.pack()
    for other in mat.node_tree.nodes:
        if other.type=="TEX_IMAGE" and other.image==old:
            other.image=img
    return {"mode":"texture","size":[w,h],"image":img.name}

def morphed_vertices(body):
    # Blend the existing relative shape keys, including macro and localized targets.
    keys=body.data.shape_keys.key_blocks
    n=len(body.data.vertices)
    def coords(block):
        a=np.empty(n*3,dtype=np.float32)
        block.data.foreach_get("co",a)
        return a.reshape(n,3)
    a=coords(keys[0])
    for key in list(keys)[1:]:
        if abs(key.value)>1e-7 and not key.mute:
            a+=(coords(key)-coords(key.relative_key))*key.value
    return a

def group_indices(obj,name):
    group=obj.vertex_groups.get(name)
    assert group is not None,name
    return np.array([v.index for v in obj.data.vertices if any(g.group==group.index and g.weight>0.5 for g in v.groups)],dtype=np.int32)

def geometry_info(body):
    coords=morphed_vertices(body)
    def joint(name):
        ids=group_indices(body,name)
        assert len(ids)>0,name
        return coords[ids].mean(axis=0)
    eyes=[joint("joint-l-eye"),joint("joint-r-eye")]
    mouth=joint("joint-mouth")
    body_ids=group_indices(body,"body")
    low=coords[body_ids].min(axis=0)
    high=coords[body_ids].max(axis=0)
    return coords,body_ids,eyes,mouth,low,high

def geometry_makeup(body,coords,body_ids,eyes,mouth,low,high,h,w):
    # Map softly tapered makeup from actual 3D face landmarks to the native UV atlas.
    # No external photograph or concept pixels are copied. Alpha is unchanged.
    eye_mid=(eyes[0]+eyes[1])*0.5
    d=float(np.linalg.norm(eyes[0]-eyes[1]))
    assert 0.025<d<0.18,("eye distance",d)
    assert abs(float(eye_mid[0]-mouth[0]))<d*0.65,("mouth center",mouth.tolist())
    mesh=body.data
    mesh.calc_loop_triangles()
    uv=mesh.uv_layers.active.data
    valid=set(body_ids.tolist())
    masks=np.zeros((h,w,4),dtype=np.float32)
    # x/z are mirrored in the model; negative Y is the face direction.
    # Region is restricted to anterior head polygons rather than projecting onto the rear.
    for tri in mesh.loop_triangles:
        ids=list(tri.vertices)
        if any(i not in valid for i in ids):
            continue
        vs=coords[ids]
        if vs[:,2].max()<mouth[2]-0.30*d or vs[:,2].min()>eye_mid[2]+0.60*d:
            continue
        if vs[:,1].min()>eye_mid[1]+0.20*d or abs(vs[:,0]-eye_mid[0]).min()>1.20*d:
            continue
        tx=np.array([uv[i].uv[:] for i in tri.loops],dtype=np.float32)*np.array([w,h],dtype=np.float32)
        x0=max(0,int(np.floor(tx[:,0].min())))
        x1=min(w-1,int(np.ceil(tx[:,0].max())))
        y0=max(0,int(np.floor(tx[:,1].min())))
        y1=min(h-1,int(np.ceil(tx[:,1].max())))
        if x0>x1 or y0>y1: continue
        xx,yy=np.meshgrid(np.arange(x0,x1+1,dtype=np.float32)+0.5,np.arange(y0,y1+1,dtype=np.float32)+0.5)
        a,b,c=tx
        den=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
        if abs(den)<1e-6: continue
        u=((b[1]-c[1])*(xx-c[0])+(c[0]-b[0])*(yy-c[1]))/den
        v=((c[1]-a[1])*(xx-c[0])+(a[0]-c[0])*(yy-c[1]))/den
        t=1-u-v
        inside=(u>=-0.015)&(v>=-0.015)&(t>=-0.015)
        pos=u[...,None]*vs[0]+v[...,None]*vs[1]+t[...,None]*vs[2]
        x,y,z=pos[...,0],pos[...,1],pos[...,2]
        front=np.clip((eye_mid[1]+0.12*d-y)/(0.29*d),0,1)
        def g(cx,cz,sx,sz):
            return np.exp(-0.5*((x-cx)/(sx*d))**2-0.5*((z-cz)/(sz*d))**2)*front*inside
        blush=np.zeros_like(x)
        shadow=np.zeros_like(x)
        for eye in eyes:
            sign=np.sign(eye[0]-eye_mid[0])
            blush=np.maximum(blush,g(eye[0]+sign*0.15*d,eye[2]-0.37*d,0.22,0.18))
            shadow=np.maximum(shadow,g(eye[0],eye[2]+0.13*d,0.20,0.085))
        lip=g(mouth[0],mouth[2],0.23,0.095)
        # Single subtle beauty mark below the outer eye, artistic rather than exact biometric placement.
        eye=max(eyes,key=lambda e:e[0])
        mark=g(eye[0]+0.27*d,eye[2]-0.28*d,0.021,0.021)
        region=masks[y0:y1+1,x0:x1+1]
        region[:]=np.maximum(region,np.stack([blush,shadow,lip,mark],axis=-1))
    return masks

def art_pass(body,parts,cfg):
    report={}
    coords,body_ids,eyes,mouth,low,high=geometry_info(body)
    report["native_landmarks"]={"eye_distance_m":float(np.linalg.norm(eyes[0]-eyes[1])),"mouth":mouth.tolist(),"body_height_m":float(high[2]-low[2])}
    for mat,node in principled(body):
        node.inputs["Roughness"].default_value=cfg["skin_roughness"]
        node.inputs["Subsurface Weight"].default_value=cfg["subsurface_weight"]
        node.inputs["Coat Weight"].default_value=0.055
        node.inputs["Coat Roughness"].default_value=0.35
        def skin(a):
            a[...,:3]*=np.array(cfg["skin_tint"],dtype=np.float32)
            if a.shape[0]>1:
                mask=geometry_makeup(body,coords,body_ids,eyes,mouth,low,high,*a.shape[:2])
                def tint(k,color,strength):
                    f=mask[...,k,None]*strength
                    a[...,:3]=a[...,:3]*(1-f)+np.array(color,dtype=np.float32)*f
                tint(0,[0.74,0.29,0.37],0.34)
                tint(1,[0.43,0.23,0.29],0.24)
                tint(2,[0.65,0.18,0.24],0.36)
                tint(3,[0.18,0.07,0.08],0.83)
                report["makeup_uv_pixels"]=int(np.count_nonzero(mask[...,0]>0.1))
            return a
        report["skin"]=replace_diffuse(mat,node,"DE02_Skin_Art",skin)
    for kind in ("Hair","Eyebrows","Eyelashes"):
        entries=[]
        for mat,node in principled(parts[kind]):
            node.inputs["Roughness"].default_value=cfg["hair_roughness"] if kind=="Hair" else 0.49
            fac=np.array(cfg["hair_tint"] if kind=="Hair" else [0.45,0.35,0.38],dtype=np.float32)
            def darken(a):
                a[...,:3]*=fac
                return a
            entries.append(replace_diffuse(mat,node,"DE02_"+kind+"_Art",darken))
        report[kind]=entries
    for mat,node in principled(parts["Eyes"]):
        node.inputs["Roughness"].default_value=cfg["eye_roughness"]
        node.inputs["Coat Weight"].default_value=0.23
        node.inputs["Coat Roughness"].default_value=0.17
    for poly in body.data.polygons:
        poly.use_smooth=True
    smooth=body.modifiers.new("DE02 render surface","SUBSURF")
    smooth.levels=1
    smooth.render_levels=cfg["body_smoothing_render_levels"]
    report["surface_subdivision"]=smooth.render_levels
    report["status"]="ART_HYPOTHESIS_VISUAL_REVIEW_REQUIRED"
    return report
