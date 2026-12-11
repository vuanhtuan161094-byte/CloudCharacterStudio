"""Render actual native Blender scene with transparent background, fixed scale and angles."""
import bpy,sys,math,argparse
from pathlib import Path
from mathutils import Vector
p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--mode',choices=['review','sprites'],required=True);a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);a.out.mkdir(exist_ok=True,parents=True)
s=bpy.context.scene;obs=[o for o in s.objects if o.type=='MESH'];pts=[o.matrix_world@Vector(c) for o in obs for c in o.bound_box];lo=Vector(tuple(min(x[i] for x in pts) for i in range(3)));hi=Vector(tuple(max(x[i] for x in pts) for i in range(3)));center=(lo+hi)/2;h=hi.z-lo.z;cam=s.camera
if a.mode=='review':angles=[0,90,270,315];size=640;el=0;prefix='review';samples=16
else:angles=list(range(0,360,45));size=256;el=12;prefix='sprite';samples=12
s.render.resolution_x=s.render.resolution_y=size;s.cycles.samples=samples;s.cycles.use_denoising=False
for angle in angles:
    t=math.radians(angle);e=math.radians(el);cam.location=center+Vector((math.sin(t)*math.cos(e),-math.cos(t)*math.cos(e),math.sin(e)))*h*2.7;cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler();s.render.filepath=str((a.out/f'{prefix}_{angle:03}.png').resolve());bpy.ops.render.render(write_still=True)
