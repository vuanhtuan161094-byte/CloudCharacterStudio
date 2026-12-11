"""Pack actual Blender PNGs into deterministic sheets and animation previews."""
from pathlib import Path
import json, hashlib, zipfile, math, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
p=Path(sys.argv[1] if len(sys.argv)>1 else '/mnt/data/R15_animation');meta=json.loads((p/'rig_manifest.json').read_text());dirs=[0,45,90,135,180,225,270,315];names=list(meta['actions']);S=192
atlas=p/'atlases';atlas.mkdir(exist_ok=True);gifs=p/'previews';gifs.mkdir(exist_ok=True)
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',14)
bold=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',16)
allimgs={};stats={};clipped=[]
for name in names:
    im=Image.new('RGBA',(8*S,8*S));unique={};bboxes=[]
    for i,d in enumerate(dirs):
        seq=[];hashes=set()
        for j in range(8):
            f=p/'frames'/name/f'{d:03}'/f'{j:02}.png';a=Image.open(f);assert a.mode=='RGBA' and a.size==(S,S),(f,a.mode,a.size)
            b=a.getchannel('A').getbbox();assert b and b[0]>0 and b[1]>0 and b[2]<S and b[3]<S,(f,b)
            bboxes.append(b);hashes.add(hashlib.sha256(a.tobytes()).hexdigest());im.paste(a,(j*S,i*S));seq.append(a.copy())
        unique[f'{d:03}']=len(hashes);allimgs[(name,d)]=seq
    im.save(atlas/(name+'.png'),optimize=True)
    # Preview GIF uses opaque studio background for reliable GIF playback.
    seq=[]
    for a in allimgs[(name,315)]:
        bg=Image.new('RGBA',a.size,'#2e2b36');bg.alpha_composite(a);seq.append(bg.convert('RGB'))
    seq[0].save(gifs/(name+'.gif'),save_all=True,append_images=seq[1:],duration=meta['actions'][name]['playback_ms'],loop=0,disposal=2,optimize=False)
    stats[name]={'atlas':f'atlases/{name}.png','atlas_size':[8*S,8*S],'unique_rendered_frames_by_direction':unique,'nontransparent_bbox_range':[int(min(x[0] for x in bboxes)),int(min(x[1] for x in bboxes)),int(max(x[2] for x in bboxes)),int(max(x[3] for x in bboxes))]}
# Overview: five animation previews at their own timing, synchronized display only.
label={'Idle':'IDLE','Walk':'WALK','Run':'RUN','Attack':'ATTACK','Cast':'CAST'}
frames=[];dt=80;total=2400
for ms in range(0,total,dt):
    bg=Image.new('RGBA',(5*S,240),'#2e2b36');draw=ImageDraw.Draw(bg)
    for i,name in enumerate(names):
        info=meta['actions'][name];idx=(ms//info['playback_ms'])%8
        if not info['loop']:
            cycle=8*info['playback_ms']+500;idx=min(7,(ms%cycle)//info['playback_ms'])
        bg.alpha_composite(allimgs[(name,315)][idx],(i*S,32));draw.text((i*S+12,9),label[name],font=bold,fill='#f3ecff')
    frames.append(bg.convert('RGB'))
frames[0].save(p/'R15_animation_preview.gif',save_all=True,append_images=frames[1:],duration=dt,loop=0,disposal=2,optimize=False)
# Frame contact sheet using the same render pixels.
contact=Image.new('RGB',(8*S,5*(S+24)),'#2e2b36');draw=ImageDraw.Draw(contact)
for i,name in enumerate(names):
    draw.text((8,i*(S+24)+4),label[name],font=font,fill='white')
    for j,a in enumerate(allimgs[(name,315)]):contact.paste(a,(j*S,i*(S+24)+24),a)
contact.save(p/'R15_motion_frames.jpg',quality=95)
# Eight-view run / attack inspection, four sampled frames per direction.
contact=Image.new('RGB',(8*160,2*185),'#2e2b36');draw=ImageDraw.Draw(contact)
for i,name in enumerate(['Run','Attack']):
    for j,d in enumerate(dirs):
        a=allimgs[(name,d)][2 if i==0 else 3].resize((160,160),Image.Resampling.LANCZOS);contact.paste(a,(j*160,i*185+20),a);draw.text((j*160+6,i*185+2),f'{name} {d:03}',font=font,fill='white')
contact.save(p/'R15_direction_review.jpg',quality=94)
# Close profile before/after is a fixed-size sprite comparison, not an image edit.
meta['render']={'engine':'Blender Cycles CPU','samples':6,'cell_size':[S,S],'atlas_grid':[8,8],'directions_camera_degrees':dirs,'camera_elevation_deg':12,'camera_ortho_scale':2.5,'approx_ground_pivot_pixels':[96,171],'pivot_note':'Same camera target and orthographic scale. Approximate origin/ground pivot, not per-frame sole contact. Root bob and foot slides may remain.','frames_total':320,'transparent_rgba':True,'clipped_frames':0,'direction_note':'Camera azimuth around character, 000 is -Y facing front. Map game direction to rows when integrating.'}
for name,v in stats.items():meta['actions'][name].update(v)
meta['blend_sha256']=hashlib.sha256((p/'CHIBI01_R15_rig.blend').read_bytes()).hexdigest();meta['source_R14_sha256']='fc9e75b700a6b855744a5e7cc4602fffc86d3f777c31594d8255830ccddbfc86';meta['status']='BLENDER_RIG_AND_STATIC_SAMPLED_ANIMATION_PROTOTYPE_NOT_FINAL_ART_ACCEPTANCE';meta['limits']+=['Animation in place; no IK or exact foot contact','No VFX, weapon or facial animation','6-sample Cycles review; fine noise possible','360-degree profile has original AI defects; depth-only correction is conservative']
(p/'manifest.json').write_text(json.dumps(meta,indent=2));
(p/'README.txt').write_text('CHIBI-01 R15 / Blender 4.3.2 Cycles CPU\n320 transparent PNGs; 5 actions x 8 camera directions x 8 frames.\nEach atlas 1536x1536: columns frame 0..7, rows 000/045/090/135/180/225/270/315.\n192x192 per frame, approximate fixed pivot (96,171), duration and loop in manifest.json.\nAttack is a basic unarmed swing; Cast is a hand gesture, no VFX.\nPrototype only, no runtime integration or acceptance. Respect Hunyuan license.\n',encoding='utf-8')
with zipfile.ZipFile(p/'CHIBI01_R15_sprite_pack.zip','w',zipfile.ZIP_DEFLATED,compresslevel=4) as z:
    for folder in ['frames','atlases','previews']:
        for f in sorted((p/folder).rglob('*')):
            if f.is_file():z.write(f,f.relative_to(p))
    for f in ['manifest.json','README.txt','R15_animation_preview.gif','R15_direction_review.jpg','R15_motion_frames.jpg']:z.write(p/f,f)
print('Total:',len(list((p/'frames').rglob('*.png'))),'PNG, atlas',len(list(atlas.glob('*.png'))),'zip bytes',(p/'CHIBI01_R15_sprite_pack.zip').stat().st_size)
print('unique counts:',{k:v['unique_rendered_frames_by_direction'] for k,v in stats.items()});print('sha256',meta['blend_sha256'])
