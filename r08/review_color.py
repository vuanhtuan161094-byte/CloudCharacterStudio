"""Actual Blender CPU color review for the linear COLOR_0 GLB. No inferred PBR maps."""
import argparse,hashlib,json,math,sys
from pathlib import Path
import bpy
from mathutils import Vector
p=argparse.ArgumentParser()
p.add_argument('--input',type=Path,required=True)
p.add_argument('--out',type=Path,required=True)
p.add_argument('--yaw',type=float,default=0)
a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
assert a.input.is_file()
a.out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
bpy.ops.import_scene.gltf(filepath=str(a.input.resolve()))
meshes=[o for o in s.objects if o.type=='MESH']
if not meshes: raise RuntimeError('No imported mesh')
def bounds():
    bpy.context.view_layer.update()
    pts=[o.matrix_world@Vector(c) for o in meshes for c in o.bound_box]
    return Vector(tuple(min(v[i] for v in pts) for i in range(3))),Vector(tuple(max(v[i] for v in pts) for i in range(3)))
root=bpy.data.objects.new('Review normalization only',None);s.collection.objects.link(root)
for o in list(s.objects):
    if o!=root and o.parent is None:
        mw=o.matrix_world.copy();o.parent=root;o.matrix_world=mw
root.rotation_euler.z=math.radians(a.yaw)
lo,hi=bounds();span=max(hi-lo)
if not math.isfinite(span) or span<1e-8: raise RuntimeError('Invalid geometry bounds')
root.scale=(2/span,)*3;lo,hi=bounds();root.location=-(lo+hi)/2
lo,hi=bounds();center=(lo+hi)/2
clay=bpy.data.materials.new('Neutral clay review');clay.use_nodes=True
bs=clay.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(.52,.52,.52,1);bs.inputs['Roughness'].default_value=.75
bpy.context.view_layer.material_override=None
s.view_settings.view_transform='Standard'
s.view_settings.look='None'
for m in bpy.data.materials:
    if m.use_nodes:
        bs=next((node for node in m.node_tree.nodes if node.type=='BSDF_PRINCIPLED'),None)
        if bs:
            bs.inputs['Roughness'].default_value=.82
            bs.inputs['Metallic'].default_value=0
s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=12;s.cycles.use_denoising=True
s.render.resolution_x=s.render.resolution_y=512;s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG'
s.world=bpy.data.worlds.new('Studio');s.world.use_nodes=True;s.world.node_tree.nodes['Background'].inputs[0].default_value=(.18,.18,.18,1);s.world.node_tree.nodes['Background'].inputs[1].default_value=.6
def aim(o,t):o.rotation_euler=(Vector(t)-o.location).to_track_quat('-Z','Y').to_euler()
for n,loc,power,size in [('Key',(-3,-4,5),400,4),('Fill',(3,-2,2),220,3),('Rim',(0,3,4),280,3)]:
    d=bpy.data.lights.new(n,'AREA');d.energy=power;d.shape='DISK';d.size=size
    o=bpy.data.objects.new(n,d);s.collection.objects.link(o);o.location=loc;aim(o,center)
cd=bpy.data.cameras.new('Orthographic');cd.type='ORTHO';cd.ortho_scale=2.65
cam=bpy.data.objects.new('Orthographic',cd);s.collection.objects.link(cam);s.camera=cam
files=[]
for deg in [0,45,90,180,270]:
    t=math.radians(deg);cam.location=center+Vector((4*math.sin(t),-4*math.cos(t),.12));aim(cam,center)
    name=f'color_{deg:03}.png';s.render.filepath=str((a.out/name).resolve());bpy.ops.render.render(write_still=True);files.append(name)
cam.location=center+Vector((0,-.001,4));aim(cam,center)
s.render.filepath=str((a.out/'color_top.png').resolve());bpy.ops.render.render(write_still=True);files.append('color_top.png')
cam.location=center+Vector((2.828,-2.828,.12));aim(cam,center)
bpy.ops.wm.save_as_mainfile(filepath=str((a.out/'review.blend').resolve()))
for o in meshes:o.data.calc_loop_triangles()
(a.out/'review.json').write_text(json.dumps({'status':'RENDERED_NOT_VISUALLY_ACCEPTED','input_sha256':hashlib.sha256(a.input.read_bytes()).hexdigest(),'blender':bpy.app.version_string,'mesh_objects':len(meshes),'triangles':sum(len(o.data.loop_triangles) for o in meshes),'images':files,'orientation':'Camera 000 is -Y; actual front must be checked. No inferred orientation correction.','texture':'VERTEX_COLOR_ONLY','rig':'NOT_DONE'},indent=2))
