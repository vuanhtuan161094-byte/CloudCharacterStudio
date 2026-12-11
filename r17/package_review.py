"""Package native Blender render frames into playback review. No generated in-between frames."""
import json,sys,subprocess,shutil
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
root=Path(sys.argv[1]);src=root/'corrected_frames';meta=json.loads((root/'motion_receipt.json').read_text());stage=root/'video_frames';stage.mkdir(exist_ok=True)
fonts='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf';f=ImageFont.truetype(fonts,17);b=ImageFont.truetype(bold,22);sm=ImageFont.truetype(fonts,13)
# Native frames, played at the captured retargeted 24fps. Repeat each clip twice, clearly labelled.
count=0;seq={}
for name,info in meta['actions'].items():
 files=sorted((src/name).glob('*.png'));assert len(files)==info['frames'],(name,len(files),info['frames']);seq[name]=files
 for rep in range(2):
  for i,p in enumerate(files):
   a=Image.open(p).convert('RGBA');assert a.size==(320,320) and a.getchannel('A').getbbox();im=Image.new('RGB',(640,480),(34,34,41));d=ImageDraw.Draw(im);pic=a.resize((416,416),Image.Resampling.LANCZOS);im.paste(pic,((640-416)//2,38),pic);d.text((16,10),f'R17  |  {name.upper()}  |  CMU {info["source"][:5]}',font=b,fill=(246,239,253));d.text((16,453),f'Blender 4.3.2  /  24 fps  /  frame {i+1:02}/{len(files):02}  /  replay {rep+1}/2',font=sm,fill=(199,193,210));im.save(stage/f'{count:04}.png');count+=1
subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-framerate','24','-i',str(stage/'%04d.png'),'-c:v','libx264','-pix_fmt','yuv420p','-crf','18','-movflags','+faststart',str(root/'CHIBI01_R17_Blender_Motion_Review.mp4')],check=True)
# Simultaneous comparison at 12fps; no interpolation, clips repeat independently.
frames=[];n=max(len(v) for v in seq.values());
for i in range(0,n*2,2):
 im=Image.new('RGB',(960,370),(40,40,47));d=ImageDraw.Draw(im)
 for j,(name,files) in enumerate(seq.items()):
  k=i%len(files);p=Image.open(files[k]).convert('RGBA');im.paste(p,(j*320,28),p);d.text((j*320+12,7),f'{name.upper()}  |  {meta["actions"][name]["source"][:5]}',font=f,fill=(245,240,255));d.text((j*320+12,350),f'{k+1:02}/{len(files):02}  |  actual Blender',font=sm,fill=(207,198,217))
 frames.append(im.quantize(colors=256,method=2))
frames[0].save(root/'R17_mocap_preview.gif',save_all=True,append_images=frames[1:],duration=83,loop=0,disposal=2,optimize=False)
print('PACKAGED',count,'video frames,',len(frames),'GIF frames')
