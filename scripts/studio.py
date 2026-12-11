"""Actual Blender geometry and render review. Probe is NOT a character."""
import argparse, json, math, sys, hashlib
from pathlib import Path
import bpy
from mathutils import Vector

p=argparse.ArgumentParser()
p.add_argument('--mode',choices=['probe','character'],required=True)
p.add_argument('--input',type=Path)
p.add_argument('--out',type=Path,required=True)
p.add_argument('--yaw',type=float,default=0)
p.add_argument('--resolution',type=int,default=512,choices=[384,512,640,768,1024])
a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
a.out=a.out.resolve(); a.out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene

def mat(name,color,metal=0,roughness=.6):
    m=bpy.data.materials.new(name); m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(*color,1)
    bs.inputs['Metallic'].default_value=metal
    bs.inputs['Roughness'].default_value=roughness
    return m

def probe():
    for i,c in enumerate([(.58,.42,.88),(.91,.88,.98),(.11,.055,.24)]):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=40,ring_count=24,radius=.37,location=((i-1)*.85,0,.45))
        ob=bpy.context.object; ob.name=f'PROBE_ONLY_Swatch_{i}'
        ob.data.materials.append(mat(ob.name,c))
        for poly in ob.data.polygons: poly.use_smooth=True
    cu=bpy.data.curves.new('PROBE_ONLY_Curve','CURVE')
    cu.dimensions='3D'; cu.bevel_depth=.075; cu.bevel_resolution=5
    s=cu.splines.new('BEZIER'); s.bezier_points.add(3)
    for b,co in zip(s.bezier_points,[(-1.2,.25,.85),(-.5,.25,1.3),(.5,.25,1.02),(1.2,.25,1.35)]):
        b.co=co; b.handle_left_type=b.handle_right_type='AUTO'
    ob=bpy.data.objects.new('PROBE_ONLY_GoldCurve',cu); scene.collection.objects.link(ob)
    cu.materials.append(mat('Gold',(.65,.37,.12),.65,.3))
    bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); bpy.context.view_layer.objects.active=ob
    bpy.ops.object.convert(target='MESH')

def bounds(objects):
    bpy.context.view_layer.update()
    pts=[o.matrix_world @ Vector(c) for o in objects for c in o.bound_box]
    if not pts: raise RuntimeError('No mesh bounds')
    return Vector(tuple(min(v[i] for v in pts) for i in range(3))),Vector(tuple(max(v[i] for v in pts) for i in range(3)))

if a.mode=='probe': probe()
else:
    if not a.input or not a.input.is_file() or a.input.suffix.lower()!='.glb':
        raise RuntimeError('Real GLB required; no fallback character.')
    bpy.ops.import_scene.gltf(filepath=str(a.input.resolve()))
meshes=[o for o in scene.objects if o.type=='MESH']
if not meshes: raise RuntimeError('No mesh objects')
root=bpy.data.objects.new('STUDIO_Normalization',None); scene.collection.objects.link(root)
for o in list(scene.objects):
    if o!=root and o.parent is None and o.type not in {'CAMERA','LIGHT'}:
        mw=o.matrix_world.copy(); o.parent=root; o.matrix_world=mw
root.rotation_euler.z=math.radians(a.yaw)
lo,hi=bounds(meshes)
span=max(hi-lo)
if not math.isfinite(span) or span<1e-8: raise RuntimeError('Invalid extent')
root.scale=(2/span,)*3
lo,hi=bounds(meshes); root.location=(-(lo.x+hi.x)/2,-(lo.y+hi.y)/2,-lo.z)
lo,hi=bounds(meshes); center=(lo+hi)/2
stats=[]
for ob in meshes:
    ob.data.calc_loop_triangles()
    stats.append({'name':ob.name,'vertices':len(ob.data.vertices),'triangles':len(ob.data.loop_triangles),'materials':[s.material.name if s.material else None for s in ob.material_slots],'uv_layers':len(ob.data.uv_layers),'color_attributes':len(ob.data.color_attributes)})
bpy.ops.export_scene.gltf(filepath=str(a.out/'normalized_unrigged.glb'),export_format='GLB',export_cameras=False,export_lights=False)
scene.render.engine='CYCLES'; scene.cycles.device='CPU'; scene.cycles.samples=16
scene.cycles.use_denoising=True
scene.render.resolution_x=scene.render.resolution_y=a.resolution
scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'; scene.render.film_transparent=False
scene.world=bpy.data.worlds.new('NeutralWorld'); scene.world.use_nodes=True
scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.20,.20,.20,1)
scene.world.node_tree.nodes['Background'].inputs[1].default_value=.7
scene.view_settings.view_transform='AgX'
def aim(o,t): o.rotation_euler=(Vector(t)-o.location).to_track_quat('-Z','Y').to_euler()
def area(name,loc,energy,size):
    l=bpy.data.lights.new(name,'AREA'); l.energy=energy; l.shape='DISK'; l.size=size
    o=bpy.data.objects.new(name,l); scene.collection.objects.link(o); o.location=loc; aim(o,center)
area('Key',(-3,-4,5),350,4); area('Fill',(3,-2,3),220,3); area('Rim',(0,3,4),280,3)
camdata=bpy.data.cameras.new('ReviewCamera'); camdata.type='ORTHO'; camdata.ortho_scale=2.65
cam=bpy.data.objects.new('ReviewCamera',camdata); scene.collection.objects.link(cam); scene.camera=cam
clay=mat('Review_Clay',(.55,.55,.55),0,.8)
if a.mode=='probe':
    toon=bpy.data.materials.new('PROBE_ONLY_Toon'); toon.use_nodes=True
    nodes=toon.node_tree.nodes; nodes.clear()
    out=nodes.new('ShaderNodeOutputMaterial'); t=nodes.new('ShaderNodeBsdfToon')
    t.inputs['Color'].default_value=(.48,.23,.76,1); t.inputs['Size'].default_value=.5; t.inputs['Smooth'].default_value=.06
    toon.node_tree.links.new(t.outputs[0],out.inputs['Surface'])
else: toon=None
angles=[0,90,180,270,45,135,225,315] if a.mode=='character' else [0,45]
outputs=[]
for style,override in [('material',None),('clay',clay)]+([('toon_probe',toon)] if toon else []):
    bpy.context.view_layer.material_override=override
    for deg in angles if style=='material' else ([0,90,180,270] if a.mode=='character' else [45]):
        t=math.radians(deg); cam.location=center+Vector((4*math.sin(t),-4*math.cos(t),.15)); aim(cam,center)
        filename=f'{a.mode}_{style}_{deg:03}.png'
        scene.render.filepath=str(a.out/filename); bpy.ops.render.render(write_still=True)
        if not (a.out/filename).is_file(): raise RuntimeError('Missing render '+filename)
        outputs.append(filename)
bpy.context.view_layer.material_override=None
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(a.out/'studio_review.blend'))
manifest={'mode':a.mode,'status':'RENDERED_NOT_VISUALLY_ACCEPTED','is_character':a.mode=='character','blender':bpy.app.version_string,'input_sha256':hashlib.sha256(a.input.read_bytes()).hexdigest() if a.mode=='character' else None,'mesh_objects':stats,'triangles_total':sum(x['triangles'] for x in stats),'images':outputs,'rigging':'NOT_DONE','retopology':'NOT_DONE','character_toon':'NOT_DONE','visual_acceptance':'PENDING_HUMAN_REVIEW','orientation_note':'000 is camera -Y; verify actual front and correct yaw if needed.'}
(a.out/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
