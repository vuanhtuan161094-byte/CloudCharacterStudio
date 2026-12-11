"""Native Blender R14: matte, clean, eight-direction 2D sprite source.
Uses R12 existing geometry and the reference-derived side repaint. No generative images.
"""
import bpy, math, sys, argparse, json, hashlib, struct
from pathlib import Path
from mathutils import Vector
p=argparse.ArgumentParser();p.add_argument('--input',type=Path,required=True);p.add_argument('--paint',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);a.out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
bpy.ops.import_scene.gltf(filepath=str(a.input.resolve()))
objs=[o for o in s.objects if o.type=='MESH'];assert len(objs)==6,len(objs)
for o in objs:o.data.calc_loop_triangles()
triangles=sum(len(o.data.loop_triangles) for o in objs);assert triangles==180000,triangles

def geom_receipt():
    h=hashlib.sha256()
    for ob in sorted(objs,key=lambda o:o.name):
        h.update(ob.name.encode());h.update(struct.pack('<16f',*[x for row in ob.matrix_world for x in row]))
        for v in ob.data.vertices:h.update(struct.pack('<3f',*v.co))
        for f in ob.data.polygons:h.update(struct.pack('<I',len(f.vertices)));h.update(struct.pack('<'+'I'*len(f.vertices),*f.vertices))
    return h.hexdigest()
locked=geom_receipt()
pts=[o.matrix_world@Vector(b) for o in objs for b in o.bound_box];lo=Vector(tuple(min(p[i] for p in pts) for i in range(3)));hi=Vector(tuple(max(p[i] for p in pts) for i in range(3)));center=(lo+hi)/2;h=hi.z-lo.z;assert h>0
s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=12;s.cycles.use_denoising=False;s.cycles.max_bounces=3;s.cycles.diffuse_bounces=1;s.cycles.glossy_bounces=1
s.render.threads_mode='FIXED';s.render.threads=6;s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGBA';s.render.film_transparent=True;s.view_settings.view_transform='Standard';s.view_settings.look='None';s.view_settings.exposure=-.05;s.view_settings.gamma=1
s.world=bpy.data.worlds.new('Neutral fill');s.world.use_nodes=True;s.world.node_tree.nodes['Background'].inputs[0].default_value=(.38,.38,.38,1);s.world.node_tree.nodes['Background'].inputs[1].default_value=.23
for name,pos,power,size in [('Soft key',(-2,-3,3),40,4),('Soft fill',(2,-2,2),30,3),('Back fill',(1,3,3),30,4)]:
    l=bpy.data.lights.new(name,'AREA');l.energy=power*h*h/4;l.shape='DISK';l.size=size*h/2;o=bpy.data.objects.new(name,l);s.collection.objects.link(o);o.location=center+Vector(pos)*h/2;o.rotation_euler=(center-o.location).to_track_quat('-Z','Y').to_euler()
cd=bpy.data.cameras.new('Sprite orthographic');cd.type='ORTHO';cam=bpy.data.objects.new('Sprite orthographic',cd);s.collection.objects.link(cam);s.camera=cam;cd.ortho_scale=h*1.12
# Replace complicated PBR with a single diffuse/emission hybrid per material.
# Texture preserves painted form; low diffuse response avoids double shading and specular clutter.
materials={}
for m in bpy.data.materials:
    if not m.use_nodes:continue
    ns=m.node_tree.nodes; old=next((x for x in ns if x.type=='BSDF_PRINCIPLED'),None)
    if old is None:continue
    tex=next((x for x in old.inputs['Base Color'].links if x.from_node.type=='TEX_IMAGE'),None)
    if tex is None:continue
    image=tex.from_node.image
    ns.clear(); t=ns.new('ShaderNodeTexImage');t.image=image;t.interpolation='Linear';t.location=(-500,0);t.label='Reference-derived color atlas'
    bs=ns.new('ShaderNodeBsdfPrincipled');bs.location=(-170,0);bs.inputs['Roughness'].default_value=.85;bs.inputs['Metallic'].default_value=0.;bs.inputs['Specular IOR Level'].default_value=.12;bs.inputs['Emission Strength'].default_value=.64
    # Painted highlights suffice for gold; no physical metallic shine at sprite scale.
    if 'gold' in m.name.lower():bs.inputs['Roughness'].default_value=.69;bs.inputs['Specular IOR Level'].default_value=.18
    elif 'hair' in m.name.lower():bs.inputs['Roughness'].default_value=.80
    out=ns.new('ShaderNodeOutputMaterial');out.location=(180,0);m.node_tree.links.new(t.outputs['Color'],bs.inputs['Base Color']);m.node_tree.links.new(t.outputs['Color'],bs.inputs['Emission Color']);m.node_tree.links.new(bs.outputs[0],out.inputs['Surface']);m.use_backface_culling=False;materials[m.name]=t
assert len(materials)==6,list(materials)
# Use a fixed geometry and light setup for before/after. Only texture changes.
files=[]
def render(name,angle,size,elev=0,samples=12):
    t=math.radians(angle);e=math.radians(elev);cam.location=center+Vector((math.sin(t)*math.cos(e),-math.cos(t)*math.cos(e),math.sin(e)))*h*2.7;cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler();s.render.resolution_x=s.render.resolution_y=size;s.cycles.samples=samples;s.render.filepath=str((a.out/(name+'.png')).resolve());bpy.ops.render.render(write_still=True);files.append(name+'.png')
paint=bpy.data.images.load(str(a.paint.resolve()),check_existing=True);paint.colorspace_settings.name='sRGB';paint.pack()
for t in materials.values():t.image=paint
assert geom_receipt()==locked
cam.location=center+Vector((0,-1,.12))*h*2.7;cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
s.render.resolution_x=s.render.resolution_y=256;s.cycles.samples=16
bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str((a.out/'CHIBI01_R14_sprite.blend').resolve()))
bpy.ops.object.select_all(action='DESELECT')
for ob in objs:ob.select_set(True)
bpy.context.view_layer.objects.active=objs[0]
bpy.ops.export_scene.gltf(filepath=str((a.out/'CHIBI01_R14_sprite.glb').resolve()),export_format='GLB',use_selection=True,export_cameras=False,export_lights=False)
assert geom_receipt()==locked
receipt={'status':'BLENDER_EDITED_CANDIDATE_PENDING_FINAL_RENDER','blender':bpy.app.version_string,'renderer':'Cycles CPU','base':str(a.input.name),'base_sha256':hashlib.sha256(a.input.read_bytes()).hexdigest(),'mesh_objects':len(objs),'triangles':triangles,'geometry_preserved_exactly':True,'geometry_hash':locked,'new_ornament_meshes':0,'texture_sha256':hashlib.sha256(a.paint.read_bytes()).hexdigest(),'review_images':[],'sprite_images':[],'sprite_size':[256,256],'sprite_camera_elevation_deg':12,'rigging':'NOT_DONE','animation':'NOT_DONE'}
(a.out/'blender_receipt.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt,indent=2))
