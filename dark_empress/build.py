"""DE01-DE02 genuine MPFB prototype. Blender 4.5 LTS; no image-to-3D."""
import bpy, sys, json, math, hashlib, importlib
from pathlib import Path
from mathutils import Vector
from itertools import product
sys.path.insert(0,str(Path(__file__).resolve().parent))
from art_pass import art_pass, geometry_info
from hybrid_pilot import sculpt, refine_shaders, make_groom

args=sys.argv[sys.argv.index("--")+1:]
preset_path,pack_dir,out_dir=map(Path,args)
p=json.loads(preset_path.read_text())
cfg=p["prototype"]
out_dir.mkdir(parents=True,exist_ok=True)

# The extension is installed separately with Blender's extension CLI.
def service(name, attr):
    mods=[n for n in sys.modules if n.endswith("mpfb.services."+name)]
    if not mods:
        raise RuntimeError("MPFB service not loaded: "+name)
    return getattr(importlib.import_module(mods[0]),attr)

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
Human=service("humanservice","HumanService")
Target=service("targetservice","TargetService")
Location=service("locationservice","LocationService")
Export=service("exportservice","ExportService")
Object=service("objectservice","ObjectService")
root=Path(Location.get_mpfb_data("targets"))
macro=json.loads((root/"macrodetails/macro.json").read_text())
assert macro["macrotargets"]["gender"]["parts"][0]["low"]=="female"
body=Human.create_human(macro_detail_dict=cfg["macro"])
body.name="DE_MasterBody"
for name,value in cfg["targets"].items():
    file=root/(name+".target.gz")
    if not file.is_file():
        raise FileNotFoundError(file)
    Target.load_target(body,str(file),weight=value)
bpy.context.view_layer.update()
sculpt_report=sculpt(body)
# Fit rig only after morphing and custom sculpting the mesh.
rig=Human.add_builtin_rig(body,cfg["rig"])
assert rig and rig.type=="ARMATURE" and len(rig.data.bones)>20
rig.name="DE_MasterRig"
assert any(m.type=="ARMATURE" and m.object==rig for m in body.modifiers)
assert len(body.data.uv_layers)>0

def asset_path(name):
    hits=sorted(pack_dir.rglob(name))
    if len(hits)!=1:
        raise RuntimeError(f"Expected exactly one {name}: {hits}")
    return str(hits[0])

Human.set_character_skin(asset_path(cfg["skin"]),body,skin_type="GAMEENGINE")
assert body.data.materials
# Add SSS for Blender render, while export uses the available PBR base textures.
for mat in body.data.materials:
    if mat and mat.use_nodes:
        for node in mat.node_tree.nodes:
            if node.type=="BSDF_PRINCIPLED":
                node.inputs["Subsurface Weight"].default_value=0.065
                node.inputs["Roughness"].default_value=0.47
parts={}
for subdir,filename,kind in cfg["assets"]:
    obj=Human.add_mhclo_asset(asset_path(filename),body,asset_type=kind,material_type="GAMEENGINE",subdiv_levels=1)
    assert obj and obj.type=="MESH"
    obj.name="DE_"+kind
    parts[kind]=obj
assert {"Eyes","Eyebrows","Eyelashes","Hair","Clothes"}<=parts.keys()
assert len({ob.as_pointer() for ob in [body,*parts.values()]})==6
# Match dark hair only where the material has an unlinked base color.
for mat in parts["Hair"].data.materials:
    if mat and mat.use_nodes:
        for node in mat.node_tree.nodes:
            if node.type=="BSDF_PRINCIPLED" and not node.inputs["Base Color"].is_linked:
                node.inputs["Base Color"].default_value=(0.025,0.018,0.02,1)

bpy.context.view_layer.update()
art_report=art_pass(body,parts,cfg["art"])
shader_report=refine_shaders(body,parts)
groom_report=make_groom(body,parts)
bpy.context.view_layer.update()
deps=bpy.context.evaluated_depsgraph_get()
def bounds(obj):
    ev=obj.evaluated_get(deps)
    return [ev.matrix_world@Vector(v) for v in ev.bound_box]
coords,body_ids,eyes,mouth,_,_=geometry_info(body)
pts=[body.matrix_world@Vector(coords[i]) for i in body_ids]
eye_world=body.matrix_world@Vector((eyes[0]+eyes[1])*0.5)
face_d=float((Vector(eyes[0])-Vector(eyes[1])).length)
lo=Vector(tuple(min(v[i] for v in pts) for i in range(3)))
hi=Vector(tuple(max(v[i] for v in pts) for i in range(3)))
h=hi.z-lo.z
assert 0.9<h<2.8,(lo,hi,h)
center=(hi+lo)*0.5
# MakeHuman convention: inspect the front (negative Y). Render both sides and rear as evidence.
scene=bpy.context.scene
scene.render.engine="CYCLES"
scene.cycles.device="CPU"
scene.cycles.samples=32
scene.cycles.use_denoising=True
scene.render.image_settings.file_format="PNG"
scene.render.resolution_percentage=100
scene.render.film_transparent=False
scene.world.color=(0.075,0.075,0.075)
scene.view_settings.view_transform="AgX"
scene.view_settings.exposure=-0.10
def aim(obj,point):
    obj.rotation_euler=(Vector(point)-obj.location).to_track_quat("-Z","Y").to_euler()
def light(name,loc,power,size,focus=None):
    data=bpy.data.lights.new(name,"AREA")
    data.energy=power
    data.shape="DISK"
    data.size=size
    ob=bpy.data.objects.new(name,data)
    scene.collection.objects.link(ob)
    ob.location=loc
    aim(ob,center if focus is None else focus)
    return ob
light("DE_Key",center+Vector((2,-3,2.5)),360,2.0)
light("DE_Fill",center+Vector((-2,-2,1.2)),145,2.4)
light("DE_Rim",center+Vector((0,2,2)),310,1.8)
head_key=light("DE_HeadSoftbox",eye_world+Vector((-0.65,-0.85,0.64)),45,0.65,eye_world)
head_rim=light("DE_HeadRim",eye_world+Vector((0.55,0.48,0.44)),32,0.42,eye_world)
head_fill=light("DE_HeadFill",eye_world+Vector((0.60,-0.65,0.08)),17,0.6,eye_world)
cam_data=bpy.data.cameras.new("DE_ReviewCamera")
cam=bpy.data.objects.new("DE_ReviewCamera",cam_data)
scene.collection.objects.link(cam)
scene.camera=cam
cam_data.type="ORTHO"
renders=[]
def render(name,deg,face=False):
    angle=math.radians(deg)
    point=center.copy()
    if face:
        point=eye_world+Vector((0,0,face_d*0.26))
    for l in (head_key,head_rim,head_fill):
        l.hide_render=not face
    cam.location=point+Vector((math.sin(angle)*4,-math.cos(angle)*4,0))
    aim(cam,point)
    cam_data.ortho_scale=face_d*(7.5 if name!="beauty_35" else 6.65) if face else h*1.17
    scene.render.resolution_x=960 if face else 720
    scene.render.resolution_y=960 if face else 1008
    scene.render.filepath=str(out_dir/(name+".png"))
    bpy.ops.render.render(write_still=True)
    renders.append(name+".png")

# Save original editable asset, not export-baked mesh.
cam.location=center+Vector((0,-4,0))
aim(cam,center)
cam_data.ortho_scale=h*1.15
scene.render.resolution_x=640
scene.render.resolution_y=896
bpy.ops.file.pack_all()
master_name="DE03_master.blend"
glb_name="DE03_game_preview.glb"
bpy.ops.wm.save_as_mainfile(filepath=str(out_dir/master_name))
for name,deg in [("face_front",0),("face_left45",45),("face_right45",-45),("face_side",90),("beauty_35",-35)]:
    render(name,deg,True)
render("body_front",0)
# Export fallback hair for the modular game preview only. The actual strand groom remains in master BLEND.
parts["Hair"].hide_set(False)
parts["Hair"].hide_render=False

# Export a duplicate with masks and helper geometry removed, preserving original shape keys in BLEND.
export_root=Export.create_character_copy(body,name_suffix="_export")
export_body=Object.find_object_of_type_amongst_nearest_relatives(export_root,"Basemesh")
assert export_body is not None
Export.bake_modifiers_remove_helpers(export_body,bake_masks=True,bake_subdiv=False,remove_helpers=True,also_proxy=True)
bpy.ops.object.select_all(action="DESELECT")
export_root.select_set(True)
for child in Object.get_list_of_children(export_root):
    child.select_set(True)
bpy.context.view_layer.objects.active=export_root
bpy.ops.export_scene.gltf(filepath=str(out_dir/glb_name),export_format="GLB",use_selection=True,export_animations=False)
# Validate the GLB container includes skin and mesh data, not merely a valid file header.
import struct
raw=(out_dir/glb_name).read_bytes()
magic,version,total,jlen,jtype=struct.unpack_from("<4sIIII",raw)
assert magic==b"glTF" and version==2 and total==len(raw) and jtype==0x4E4F534A
gltf=json.loads(raw[20:20+jlen])
assert gltf.get("skins") and gltf.get("meshes")
assert any("JOINTS_0" in primitive["attributes"] for mesh in gltf["meshes"] for primitive in mesh["primitives"])
manifest={
    "status":"TECHNICAL_CANDIDATE_ONLY","visual_acceptance":"PENDING",
    "owner_preset":p["owner_preset"],"prototype_mapping":cfg,"revision":p["revision"],"art_pass":art_report,"sculpt":sculpt_report,"shaders":shader_report,"groom":groom_report,
    "blender":bpy.app.version_string,"mpfb_source":"d0a32e57a7f915cb2f2b95410e2117648c7bbb7e",
    "body_vertices":len(body.data.vertices),"body_polygons":len(body.data.polygons),
    "uv_layers":len(body.data.uv_layers),"shape_keys":len(body.data.shape_keys.key_blocks) if body.data.shape_keys else 0,
    "bones":len(rig.data.bones),"height_m":h,"parts":{k:{"name":v.name,"vertices":len(v.data.vertices)} for k,v in parts.items()},
    "glb_meshes":len(gltf["meshes"]),"glb_skins":len(gltf["skins"]),
    "renders":renders,"pose_acceptance":"NOT_TESTED","clipping_acceptance":"NOT_TESTED",
    "reference_images_uploaded":False,"final_face_hair_costume":False,
    "files":{n:hashlib.sha256((out_dir/n).read_bytes()).hexdigest() for n in [master_name,glb_name,*renders]}
}
(out_dir/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
print(json.dumps(manifest,indent=2))
