"""CHIBI01 R05: correct source coordinate convention; compare color and geometry.
No reconstruction, shape changes, rigging, or artistic pass claim."""
import argparse, hashlib, json, math, sys
from pathlib import Path
import bpy
from mathutils import Vector, Matrix

p=argparse.ArgumentParser()
p.add_argument('--input',type=Path,required=True)
p.add_argument('--out',type=Path,required=True)
a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
a.out=a.out.resolve(); a.out.mkdir(parents=True,exist_ok=True)
source_sha=hashlib.sha256(a.input.read_bytes()).hexdigest()
assert source_sha=='f6001194de8f346f39b948d415e0db44c353480d44da8247bd28098bf90152d0'
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
bpy.ops.import_scene.gltf(filepath=str(a.input.resolve()))
meshes=[o for o in scene.objects if o.type=='MESH']
assert len(meshes)==1
root=bpy.data.objects.new('R05_SourceOrientation',None); scene.collection.objects.link(root)
for o in list(scene.objects):
    if o!=root and o.parent is None:
        mw=o.matrix_world.copy(); o.parent=root; o.matrix_world=mw
# TripoSR raw source Z is vertical, +X faces camera, +Y is image right.
# glTF importer maps source (X,Y,Z) to (X,-Z,Y).
# Correct imported (x,y,z) to (z,-x,-y), a proper rotation.
root.matrix_world=Matrix(((0,0,1,0),(-1,0,0,0),(0,-1,0,0),(0,0,0,1)))
def bounds():
    bpy.context.view_layer.update()
    pts=[o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    return Vector(tuple(min(v[i] for v in pts) for i in range(3))),Vector(tuple(max(v[i] for v in pts) for i in range(3)))
lo,hi=bounds()
root.scale=(2/max(hi-lo),)*3
lo,hi=bounds()
root.location=(-(lo.x+hi.x)/2,-(lo.y+hi.y)/2,-lo.z)
lo,hi=bounds(); center=(lo+hi)/2
ob=meshes[0]; me=ob.data
me.calc_loop_triangles()
assert len(me.loop_triangles)==144990
src=me.color_attributes[0]
original_name=src.name
def linear(x):
    x=max(0,min(1,x))
    return x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4
corrected=me.color_attributes.new(name='R05_Color',type='FLOAT_COLOR',domain=src.domain)
for s,t in zip(src.data,corrected.data):
    c=s.color
    t.color=(*[linear(v) for v in c[:3]],c[3])
for poly in me.polygons: poly.use_smooth=True
def material(name,attribute=None,emission=False,clay=False):
    m=bpy.data.materials.new(name); m.use_nodes=True
    n=m.node_tree.nodes; n.clear()
    links=m.node_tree.links
    output=n.new('ShaderNodeOutputMaterial')
    if emission:
        sh=n.new('ShaderNodeEmission')
        sh.inputs['Strength'].default_value=1
        target=sh.inputs['Color']
    else:
        sh=n.new('ShaderNodeBsdfPrincipled')
        sh.inputs['Roughness'].default_value=.8
        sh.inputs['Specular IOR Level'].default_value=.12
        target=sh.inputs['Base Color']
    if clay: target.default_value=(.45,.45,.45,1)
    else:
        attr=n.new('ShaderNodeVertexColor'); attr.layer_name=attribute
        links.new(attr.outputs['Color'],target)
    links.new(sh.outputs[0],output.inputs['Surface'])
    return m
raw=material('Raw_vertex_PBR',original_name)
pbr=material('R05_corrected_PBR','R05_Color')
flat=material('R05_corrected_unlit','R05_Color',emission=True)
clay=material('R05_clay',clay=True)
def assign(m):
    me.materials.clear()
    me.materials.append(m)
    for poly in me.polygons: poly.material_index=0
scene.render.engine='CYCLES'; scene.cycles.device='CPU'; scene.cycles.samples=24
scene.cycles.use_denoising=True
scene.render.resolution_x=scene.render.resolution_y=640
scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.render.film_transparent=False
scene.view_settings.view_transform='Standard'
scene.view_settings.look='None'
scene.world=bpy.data.worlds.new('R05_Studio'); scene.world.use_nodes=True
scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.10,.10,.10,1)
scene.world.node_tree.nodes['Background'].inputs[1].default_value=.7
def aim(o,t): o.rotation_euler=(Vector(t)-o.location).to_track_quat('-Z','Y').to_euler()
def area(name,loc,energy,size):
    l=bpy.data.lights.new(name,'AREA'); l.energy=energy; l.shape='DISK'; l.size=size
    o=bpy.data.objects.new(name,l); scene.collection.objects.link(o); o.location=loc; aim(o,center)
area('Key',(-3,-4,4),360,4); area('Fill',(3,-2,3),220,3); area('Rim',(0,3,4),240,3)
cd=bpy.data.cameras.new('ReviewCamera'); cd.type='ORTHO'; cd.ortho_scale=2.4
cam=bpy.data.objects.new('ReviewCamera',cd); scene.collection.objects.link(cam); scene.camera=cam
images=[]
for style,mat,angles in [
    ('raw_pbr',raw,[0,315]),
    ('corrected_pbr',pbr,[0,45,90,180,270,315]),
    ('corrected_unlit',flat,[0,45,90,180,270,315]),
    ('clay',clay,[0,90,180,270])]:
    assign(mat)
    for deg in angles:
        t=math.radians(deg); cam.location=center+Vector((4*math.sin(t),-4*math.cos(t),.05)); aim(cam,center)
        name=f'{style}_{deg:03}.png'
        scene.render.filepath=str(a.out/name); bpy.ops.render.render(write_still=True)
        images.append(name)
assign(pbr)
cam.location=center+Vector((0,-4,.05)); aim(cam,center)
# Save corrected coordinate and material candidate, retaining original vertex attribute in BLEND.
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(a.out/'chibi01_R05_review.blend'))
me.color_attributes.active_color=corrected
bpy.ops.export_scene.gltf(filepath=str(a.out/'chibi01_R05_candidate.glb'),export_format='GLB',export_cameras=False,export_lights=False)
manifest={'source_sha256':source_sha,'orientation':'imported (x,y,z) -> (z,-x,-y)','triangles':len(me.loop_triangles),'vertices':len(me.vertices),'uv_layers':len(me.uv_layers),'original_color_attribute':original_name,'corrected_color_attribute':'R05_Color','color_hypothesis':'TripoSR vertex byte colors interpreted as sRGB then converted to linear; compare raw vs corrected, no automatic acceptance','images':images,'visual_acceptance':'PENDING','rigging':'NOT_DONE','geometry_repair':'NOT_DONE'}
(a.out/'manifest.json').write_text(json.dumps(manifest,indent=2))
