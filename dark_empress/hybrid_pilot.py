"""DE03 bounded reference-guided sculpt and render-only strand groom.
Native MPFB mesh, no image-projection, no face reconstruction claim."""
import bpy, numpy as np, math, random
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from art_pass import geometry_info, principled, replace_diffuse

def smooth(x):
    x=np.clip(x,0,1)
    return x*x*(3-2*x)

def sculpt(body):
    a,ids,eyes,mouth,low,high=geometry_info(body)
    mid=(eyes[0]+eyes[1])*0.5
    d=float(np.linalg.norm(eyes[0]-eyes[1]))
    assert 0.025<d<0.18
    x=(a[:,0]-mid[0])/d
    y=(a[:,1]-mid[1])/d
    z=(a[:,2]-mid[2])/d
    # Ref front: approx pupils (169,286),(275,286), lip seam y390,
    # chin y447. DE02: pupils (402,403),(498,403), lip seam y512,
    # chin y577. Ratios relative to projected pupil spacing, not calibrated 3D.
    # Compress lower face with smooth falloff into jaw/neck; modest taper, not remesh.
    lower=smooth(-z/0.65)*smooth((z+2.7)/0.85)
    anterior=smooth((1.08-y)/1.1)
    delta=np.zeros_like(a)
    delta[:,2]=(-z)*d*0.135*lower*anterior
    jaw=np.exp(-0.5*((z+1.22)/0.52)**2)*anterior
    delta[:,0]=-x*d*0.135*jaw
    # Local eye contour deformation. Move helper and surrounding eyelid vertices together.
    for eye in eyes:
        ex=(a[:,0]-eye[0])/d
        ez=(a[:,2]-eye[2])/d
        ey=(a[:,1]-eye[1])/d
        w=np.exp(-0.5*(ex/0.25)**2-0.5*(ez/0.19)**2-0.5*(ey/0.32)**2)
        delta[:,0]+=d*ex*0.17*w
        delta[:,2]+=d*ez*0.18*w
    nose=np.exp(-0.5*(x/0.23)**2-0.5*((z+0.57)/0.32)**2)*anterior
    delta[:,0]-=x*d*0.10*nose
    # Bounded sculpt, entirely zero outside head/neck band.
    head=(z>-2.7)&(z<1.8)&(np.abs(x)<1.75)&(y<1.25)
    delta[~head]=0
    norm=np.linalg.norm(delta,axis=1)
    cap=d*0.25
    delta*=np.minimum(1,cap/np.maximum(norm,1e-9))[:,None]
    key=body.shape_key_add(name="DE03_ReferenceGuidedSculpt",from_mix=False)
    basis=body.data.shape_keys.key_blocks[0]
    xyz=np.empty(len(a)*3,dtype=np.float32)
    basis.data.foreach_get("co",xyz)
    key.data.foreach_set("co",(xyz.reshape(-1,3)+delta).astype(np.float32).reshape(-1))
    key.relative_key=basis
    key.value=1.0
    bpy.context.view_layer.update()
    a2,_,eyes2,mouth2,_,_=geometry_info(body)
    return {"method":"bounded native mesh delta from approximate front ratios and profile review",
            "reference_front_pupil_px":[169,275],"reference_eye_to_lip_over_pupil_distance":104/106,
            "reference_eye_to_chin_over_pupil_distance":161/106,
            "DE02_eye_to_lip_over_pupil_distance":109/96,"DE02_eye_to_chin_over_pupil_distance":174/96,
            "mesh_eye_to_mouth_before":float((mid[2]-mouth[2])/d),
            "mesh_eye_to_mouth_after":float(((eyes2[0][2]+eyes2[1][2])*0.5-mouth2[2])/np.linalg.norm(eyes2[0]-eyes2[1])),
            "changed_vertices":int(np.count_nonzero(np.linalg.norm(delta,axis=1)>0.00001)),
            "max_delta_m":float(np.linalg.norm(delta,axis=1).max()),
            "identity_reconstruction":"NOT_PROVEN","shape_key":key.name}

def mat(name,color,roughness):
    m=bpy.data.materials.new(name)
    m.diffuse_color=(*color,1)
    m.use_nodes=True
    n=m.node_tree.nodes.get("Principled BSDF")
    n.inputs["Base Color"].default_value=(*color,1)
    n.inputs["Roughness"].default_value=roughness
    n.inputs["Specular IOR Level"].default_value=0.27
    return m

def refine_shaders(body,parts):
    report={}
    for m,n in principled(body):
        n.inputs["Subsurface Weight"].default_value=0.105
        n.inputs["Subsurface Scale"].default_value=0.012
        n.inputs["Subsurface Radius"].default_value=(1.0,0.45,0.28)
        n.inputs["Roughness"].default_value=0.43
        n.inputs["Coat Weight"].default_value=0.025
        # Small physical-scale pore relief, for Cycles beauty render.
        tree=m.node_tree
        noise=tree.nodes.new("ShaderNodeTexNoise")
        noise.name="DE03 fine pore noise"
        noise.inputs["Scale"].default_value=420
        noise.inputs["Detail"].default_value=2
        bump=tree.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value=0.16
        bump.inputs["Distance"].default_value=0.00016
        if n.inputs["Normal"].is_linked:
            tree.links.new(n.inputs["Normal"].links[0].from_socket,bump.inputs["Normal"])
        tree.links.new(noise.outputs["Fac"],bump.inputs["Height"])
        tree.links.new(bump.outputs["Normal"],n.inputs["Normal"])
    for m,n in principled(parts["Eyes"]):
        n.inputs["Roughness"].default_value=0.27
        n.inputs["Coat Weight"].default_value=0.12
        n.inputs["Coat Roughness"].default_value=0.16
        n.inputs["Specular IOR Level"].default_value=0.36
        # Preserve the native UV eye texture and geometry, reduce extreme saturated areas.
        def eye(a):
            rgb=a[...,:3]
            sat=rgb.max(axis=-1)-rgb.min(axis=-1)
            mask=np.clip((sat-0.07)*5,0,0.45)[...,None]
            amber=np.array([0.32,0.16,0.08],dtype=np.float32)
            a[...,:3]=rgb*(1-mask)+amber*mask
            return a
        report["eye"]=replace_diffuse(m,n,"DE03_EyeWarmIris",eye)
    # Neutral modeling top; no costume design.
    for m,n in principled(parts["Clothes"]):
        def neutral(a):
            lum=a[...,:3].mean(axis=-1,keepdims=True)
            a[...,:3]=0.48+0.40*lum
            return a
        report["review_top"]=replace_diffuse(m,n,"DE03_NeutralReviewTop",neutral)
        n.inputs["Roughness"].default_value=0.82
    report["skin_render_pores"]=True
    report["glb_skin_shader_approximation"]=True
    return report

def make_groom(body,parts):
    a,ids,eyes,mouth,low,high=geometry_info(body)
    eye=(eyes[0]+eyes[1])*0.5
    d=float(np.linalg.norm(eyes[0]-eyes[1]))
    # Scalp follows actual deformed head surface via BVH ray intersections.
    verts=set(ids.tolist())
    faces=[tuple(p.vertices) for p in body.data.polygons
           if all(i in verts for i in p.vertices) and max(a[i,2] for i in p.vertices)>eye[2]-1.15*d]
    bvh=BVHTree.FromPolygons(a.tolist(),faces,all_triangles=False)
    upper=a[ids][a[ids,2]>eye[2]+0.17*d]
    assert len(upper)>100
    mn,mx=upper.min(axis=0),upper.max(axis=0)
    center=np.array([eye[0],(mn[1]+mx[1])*0.5,eye[2]+0.42*d],dtype=float)
    radii=np.array([(mx[0]-mn[0])*0.5,(mx[1]-mn[1])*0.5,mx[2]-center[2]])
    assert min(radii)>0.025,(radii,center)
    rng=random.Random(31)
    cache={}
    misses=0
    def direction(theta,phi):
        return np.array([math.sin(theta)*math.cos(phi),math.sin(theta)*math.sin(phi),math.cos(theta)])
    def surface(q,lift=0.0):
        nonlocal misses
        q=np.asarray(q,dtype=float); q=q/np.linalg.norm(q)
        direction_world=q*radii
        unit=direction_world/np.linalg.norm(direction_world)
        k=tuple(np.round(q,5))
        if k not in cache:
            loc,normal,index,distance=bvh.ray_cast(Vector(center),Vector(unit),float(5*d))
            if loc is None:
                misses+=1
                cache[k]=(center+direction_world,unit)
            else:
                cache[k]=(np.array(loc),unit)
        pos,normal=cache[k]
        return pos+normal*lift
    def hairline(phi):
        # Front higher, rear lower; temples not hidden by cap.
        rear=(math.sin(phi)+1)*0.5
        return math.radians(62+43*rear+5*abs(math.cos(phi)))
    coll=bpy.data.collections.new("DE03_RENDER_GROOM")
    bpy.context.scene.collection.children.link(coll)
    world=body.matrix_world.copy()
    colors=[(0.016,0.010,0.009),(0.027,0.017,0.015),(0.041,0.026,0.022),(0.061,0.041,0.033)]
    mats=[mat("DE03_HairTone_%d"%i,c,0.47+0.04*i) for i,c in enumerate(colors)]
    objects=[]
    def make_mesh(name,v,f):
        me=bpy.data.meshes.new(name)
        me.from_pydata(v,[],f); me.update()
        ob=bpy.data.objects.new(name,me); coll.objects.link(ob)
        ob.matrix_world=world
        me.materials.append(mats[0])
        for p in me.polygons: p.use_smooth=True
        objects.append(ob)
        return ob
    # Dark scalp under the swept strands; conforms to the head, not a generic sphere.
    rings,steps=22,88
    v=[];f=[]
    for r in range(rings+1):
        for j in range(steps):
            phi=j*2*math.pi/steps
            theta=0.008+(hairline(phi)-0.008)*r/rings
            v.append(surface(direction(theta,phi),0.0025).tolist())
    for r in range(rings):
        for j in range(steps):
            a0=r*steps+j; a1=r*steps+(j+1)%steps
            f.append((a0,a1,a1+steps,a0+steps))
    make_mesh("DE03_ScalpUnderlay",v,f)
    strand_groups=[[] for _ in mats]
    target=direction(0.64,math.pi/2)
    # Swept paths from a varied hairline to upper-back bun.
    for i in range(2100):
        phi=2*math.pi*(i/2100+rng.uniform(-0.012,0.012))
        theta=hairline(phi)*rng.uniform(0.60,1.015)
        start=direction(theta,phi)
        end=target+np.array([rng.uniform(-0.16,0.16),rng.uniform(-0.07,0.07),rng.uniform(-0.08,0.08)])
        end=end/np.linalg.norm(end)
        lift=d*rng.uniform(0.050,0.115)
        pts=[]
        for k in range(24):
            t=k/23
            q=(1-t)*start+t*end
            q+=np.array([0.018*math.sin(math.pi*t)*math.cos(phi),0,0.025*math.sin(math.pi*t)])
            q/=np.linalg.norm(q)
            pts.append(surface(q,lift*(0.65+0.60*math.sin(math.pi*t))).tolist())
        strand_groups[rng.choices(range(4),[5,7,3,1])[0]].append(pts)
    # Bun has actual layered spiral strand curves around a dark compact core.
    bc=surface(target,0.037)
    br=np.array([0.60*d,0.55*d,0.58*d])
    v=[];f=[]
    for i in range(19):
        th=0.005+(math.pi-0.01)*i/18
        for j in range(48):
            v.append((bc+br*direction(th,2*math.pi*j/48)).tolist())
    for i in range(18):
        for j in range(48):
            a0=i*48+j; a1=i*48+(j+1)%48
            f.append((a0,a1,a1+48,a0+48))
    make_mesh("DE03_BunCore",v,f)
    for i in range(920):
        phase=2*math.pi*i/920
        base_theta=rng.uniform(0.14,math.pi-0.14)
        rr=rng.uniform(1.015,1.07)
        pts=[]
        for j in range(32):
            t=j/31
            th=np.clip(base_theta+0.17*math.sin(2*math.pi*t+phase),0.08,math.pi-0.08)
            phi=phase+t*math.pi*2.1
            pts.append((bc+br*rr*direction(th,phi)).tolist())
        strand_groups[rng.choices(range(4),[5,7,3,1])[0]].append(pts)
    # Two soft face-framing groups and a few wisps, not a solid sheet across eyes.
    for side in (-1,1):
        for i in range(135):
            f0=rng.uniform(0.0,1.0)
            phi=-math.pi/2+side*(0.08+0.64*f0)
            p0=surface(direction(hairline(phi)*0.84,phi),0.006)
            endpoint=np.array([eye[0]+side*d*(0.70+0.45*f0),eye[1]-d*(0.25+0.08*f0),eye[2]+d*(0.17-0.68*f0)])
            c1=p0+np.array([side*d*0.21,-d*0.23,-d*0.18])
            c2=endpoint+np.array([-side*d*0.19,-d*0.10,d*0.34])
            pts=[]
            for j in range(24):
                t=j/23; u=1-t
                p=u**3*p0+3*u*u*t*c1+3*u*t*t*c2+t**3*endpoint
                pts.append(p.tolist())
            strand_groups[rng.choices(range(4),[5,7,3,1])[0]].append(pts)
    for i,paths in enumerate(strand_groups):
        cu=bpy.data.curves.new("DE03_Strands_%d"%i,"CURVE")
        cu.dimensions="3D"; cu.resolution_u=1
        cu.bevel_depth=d*(0.0064 if i<2 else 0.0049)
        cu.bevel_resolution=1
        cu.materials.append(mats[i])
        for pts in paths:
            sp=cu.splines.new("POLY"); sp.points.add(len(pts)-1)
            for k,(point,pos) in enumerate(zip(sp.points,pts)):
                point.co=(*pos,1.0)
                point.radius=1.0-0.53*(k/(len(pts)-1))**3
        ob=bpy.data.objects.new(cu.name,cu); coll.objects.link(ob)
        ob.matrix_world=world
        objects.append(ob)
    # Retain original game hair only as a separate fallback; never show it in the beauty render.
    parts["Hair"].hide_render=True
    parts["Hair"].hide_set(True)
    return {"strand_count":sum(map(len,strand_groups)),"curve_objects":4,
            "scalp_rays":len(cache),"ray_fallbacks":misses,"mode":"editable bevelled strand curves, render only",
            "render_hair":"compact high bun with swept strands and wisps",
            "glb_hair":"previous modular long01 fallback, not the beauty groom",
            "head_local_eye":eye.tolist(),"interpupil_m":d,"groom_objects":len(objects)}
