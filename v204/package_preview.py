from pathlib import Path
from PIL import Image,ImageDraw
import base64,json,hashlib,zipfile
P=Path(__file__).resolve().parent
st=json.loads((P/'static.json').read_text());mo=json.loads((P/'motion.json').read_text());src=json.loads((P/'source.json').read_text())
paths=[v['path'] for v in st['directions'].values()]+['portrait/000.png','portrait/315.png']+[f['path'] for a in mo.values() for f in a['frames']]
assert len(paths)==64 and len(set(paths))==64
bounds={}
for f in paths:
 im=Image.open(P/f);assert im.mode=='RGBA' and im.size==((1024,1024) if f.startswith('portrait') else (256,256));b=im.getchannel('A').getbbox();assert b and b[0]>0 and b[1]>0 and b[2]<im.width and b[3]<im.height,(f,b);bounds[f]=b
# GIF compares real source frames side by side without image synthesis or interpolation.
W,H=900,356; frames=[]; items=list(mo.items()); names={'Walk':'WALK','Run':'RUN','Sword':'SWORD'}
for i in range(max(len(a['frames']) for a in mo.values())):
 canvas=Image.new('RGB',(W,H),(25,30,43));draw=ImageDraw.Draw(canvas)
 for j,(k,a) in enumerate(items):
  f=a['frames'][min(i,len(a['frames'])-1)];im=Image.open(P/f['path']).convert('RGBA');im=im.resize((256,256),Image.Resampling.LANCZOS)
  x=j*300+150;y=280;canvas.paste(im,(round(x-f['pivot'][0]),round(y-f['pivot'][1])),im);draw.ellipse((x-18,y-5,x+18,y+5),outline=(117,130,147));draw.text((j*300+15,16),names[k]+' / 315 deg',fill=(231,213,175));draw.text((j*300+15,H-32),f"Frame {f['source_frame']:02} | CMU 24 fps -> 12 fps",fill=(183,191,207))
 frames.append(canvas)
frames[0].save(P/'V204_motion_preview.gif',save_all=True,append_images=frames[1:],duration=83,loop=0,disposal=2)
# Compact browser demo uses embedded PNGs for portability. Images remain original Blender outputs.
images={f:'data:image/png;base64,'+base64.b64encode((P/f).read_bytes()).decode() for f in paths}
data=json.dumps({'static':st,'motion':mo,'images':images},ensure_ascii=False,separators=(',',':'))
html=(P/'preview_template.html').read_text();assert html.count('__DATA__')==1;(P/'CHIBI01_V204_Hybrid_Preview.html').write_text(html.replace('__DATA__',data),encoding='utf-8')
manifest={**src,'static_views':8,'portrait_views':2,'motion_counts':{k:len(a['frames']) for k,a in mo.items()},'all_alpha_nonempty_nonclipped':True,'png_sha256':{f:hashlib.sha256((P/f).read_bytes()).hexdigest() for f in paths},'loop_approved':False,'art_approved':False,'runtime_integrated':False,'notes':['Camera is pilot true-isometric elevation, not confirmed game camera','Animation samples only azimuth 315','No geometry, skinning or action modification','Cloth intersections, fused donor head and shoulder gaps remain','High-resolution views expose source defects; no image generation','Root displacement compressed in combat browser preview for readability']}
(P/'manifest.json').write_text(json.dumps(manifest,indent=2));
with zipfile.ZipFile(P/'CHIBI01_V204_Review_Assets.zip','w',zipfile.ZIP_DEFLATED,compresslevel=5) as z:
 for f in paths+['static.json','motion.json','manifest.json','V204_motion_preview.gif','V204_directions.jpg','V204_motion_contact.jpg']:
  z.write(P/f,f)
print('Validated',len(paths),'native PNGs; GIF, self-contained HTML, ZIP ready')
