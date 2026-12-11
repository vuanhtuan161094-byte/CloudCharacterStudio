"""Render the R15 Blender actions as transparent PNGs; angles relative to -Y."""
import bpy, math, sys, json, time
from pathlib import Path
from mathutils import Vector
args=sys.argv[sys.argv.index('--')+1:];out=Path(args[0]).resolve();mode=args[1] if len(args)>1 else 'all';out.mkdir(parents=True,exist_ok=True)
base=Path(bpy.data.filepath).parent;meta=json.loads((base/'rig_manifest.json').read_text());s=bpy.context.scene;rig=bpy.data.objects['CHIBI01_R15_Rig'];cam=s.camera
s.render.film_transparent=True;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGBA';s.render.use_persistent_data=True
s.render.resolution_x=s.render.resolution_y=192;s.render.resolution_percentage=100;s.cycles.samples=6;s.cycles.use_denoising=False
s.render.threads_mode='FIXED';s.render.threads=4
s.cycles.max_bounces=3;s.cycles.diffuse_bounces=1;s.cycles.glossy_bounces=1;s.cycles.transparent_max_bounces=2
cam.data.ortho_scale=2.50
center=Vector((0.006,0,-.005))
def camera(deg,elev=12):
    a=math.radians(deg);b=math.radians(elev);cam.location=center+Vector((5.4*math.sin(a)*math.cos(b),-5.4*math.cos(a)*math.cos(b),5.4*math.sin(b)));cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
def render(name,deg,fr,p):
    rig.animation_data.action=bpy.data.actions[name];s.frame_set(fr);camera(deg);s.render.filepath=str(p);t=time.monotonic();bpy.ops.render.render(write_still=True);print('R15_RENDER',name,deg,fr,round(time.monotonic()-t,2),flush=True)
if mode=='test':
    for name,fr in [('Idle',1),('Walk',7),('Run',5),('Attack',10),('Cast',15)]:render(name,315,fr,out/(name+'.png'))
    render('Idle',90,1,out/'Profile_090.png');render('Idle',270,1,out/'Profile_270.png')
else:
    # Render exactly the sampled frames in rig manifest, at fixed camera scale.
    dirs=[0,45,90,135,180,225,270,315] if mode=='all' else [int(x) for x in mode.split(',')]
    for name,info in meta['actions'].items():
        for deg in dirs:
            p=out/name/f'{deg:03}';p.mkdir(parents=True,exist_ok=True)
            for i,fr in enumerate(info['render_frames']):
                target=p/f'{i:02}.png'
                if not target.is_file():render(name,deg,fr,target)
