"""Optional Blender CPU review. Authored but NOT executed in R13 environment."""
import bpy, argparse, sys, math
from pathlib import Path
from mathutils import Vector
p=argparse.ArgumentParser();p.add_argument('--input',required=True,type=Path);p.add_argument('--out',required=True,type=Path);a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);a.out.mkdir(exist_ok=True,parents=True)
bpy.ops.wm.read_factory_settings(use_empty=True);scene=bpy.context.scene;bpy.ops.import_scene.gltf(filepath=str(a.input.resolve()));objs=[o for o in scene.objects if o.type=='MESH'];assert objs
pts=[o.matrix_world@Vector(b) for o in objs for b in o.bound_box];lo=Vector(tuple(min(p[i] for p in pts) for i in range(3)));hi=Vector(tuple(max(p[i] for p in pts) for i in range(3)));center=(lo+hi)/2;h=hi.z-lo.z;assert h>0
# GLTF +Z front becomes Blender -Y after native import. No model geometry transformations.
scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=32;scene.cycles.use_denoising=True;scene.render.resolution_x=1024;scene.render.resolution_y=1024;scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG'
scene.world=bpy.data.worlds.new('Neutral studio');scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.24,.24,.24,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.65
scene.view_settings.view_transform='AgX';scene.view_settings.exposure=0
for name,pos,power,size in [('Key',(-1.6,-2.8,2.5),210,3.0),('Fill',(2,-2,1.5),110,2.6),('Rim',(1.0,2.0,2.4),130,2.0)]:
 light=bpy.data.lights.new(name,'AREA');light.energy=power*h*h/4;light.shape='DISK';light.size=size*h/2;obj=bpy.data.objects.new(name,light);scene.collection.objects.link(obj);obj.location=center+Vector(pos)*h/2;obj.rotation_euler=(center-obj.location).to_track_quat('-Z','Y').to_euler()
cd=bpy.data.cameras.new('Orthographic review');cd.type='ORTHO';cd.ortho_scale=h*1.14;cam=bpy.data.objects.new('Review camera',cd);scene.collection.objects.link(cam);scene.camera=cam
for deg in (0,45,90,135,180,270,315):
 t=math.radians(deg);cam.location=center+Vector((math.sin(t),-math.cos(t),.02))*h*2.4;cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler();scene.render.filepath=str((a.out/f'blender_{deg:03}.png').resolve());bpy.ops.render.render(write_still=True)
bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str((a.out/'CHIBI01_R13_review.blend').resolve()))
