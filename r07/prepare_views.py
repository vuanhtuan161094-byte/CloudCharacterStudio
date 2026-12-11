"""Prepare four alpha-masked views of the exact approved REF02."""
import hashlib, json, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import binary_closing, label, binary_fill_holes

def prepare(ref_dir, out_dir):
    ref_dir, out_dir = Path(ref_dir), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((ref_dir/'manifest.json').read_text())
    for name, rec in manifest.items():
        f = ref_dir/rec['filename']
        if hashlib.sha256(f.read_bytes()).hexdigest() != rec['sha256']:
            raise ValueError('Reference mismatch: '+name)
    ref = Image.open(ref_dir/'REF02.webp').convert('RGB')
    assert ref.size == (1920,768)
    records = {}
    images = []
    for name, x0, x1 in [('front',0,550),('right',550,960),('back',960,1520),('left',1520,1920)]:
        rgb = np.array(ref.crop((x0,0,x1,717))).astype(np.float32)
        bg = np.median(np.concatenate([rgb[:,:12],rgb[:,-12:]],axis=1),axis=1)
        delta = np.linalg.norm(rgb-bg[:,None,:],axis=2)
        mask = delta>23
        sat = rgb.max(axis=2)-rgb.min(axis=2)
        mask[690:] &= (sat[690:]>30) | (rgb[690:].mean(axis=2)>bg[690:].mean(axis=1)[:,None]+12)
        mask = binary_closing(mask,iterations=1)
        lab,n=label(mask); counts=np.bincount(lab.ravel()); counts[0]=0
        mask=lab==counts.argmax()
        holes=binary_fill_holes(mask)&~mask
        hl,hn=label(holes); hc=np.bincount(hl.ravel()); hc[0]=0
        mask |= (hl>0)&(hc[hl]<=40)
        yy,xx=np.where(mask)
        assert len(xx)>10000 and yy.max()-yy.min()>650, name
        rgba=Image.fromarray(np.dstack((rgb.astype('uint8'),np.where(mask,255,0).astype('uint8'))))
        center=int(round((xx.min()+xx.max())/2))
        padded=Image.new('RGBA',(768,768),(0,0,0,0))
        padded.paste(rgba,(384-center,24))
        padded.save(out_dir/(name+'.png'))
        images.append(padded)
        records[name]={'crop':[x0,0,x1,717],'bbox':[int(xx.min()),int(yy.min()),int(xx.max()+1),int(yy.max()+1)],'alpha_pixels':int(mask.sum()),'sha256':hashlib.sha256((out_dir/(name+'.png')).read_bytes()).hexdigest()}
    sheet=Image.new('RGB',(1536,420),'#555963'); draw=ImageDraw.Draw(sheet)
    for i,(name,im) in enumerate(zip(records,images)):
        im=im.resize((384,384),Image.Resampling.LANCZOS)
        sheet.paste(im,(384*i,0),im);draw.text((384*i+10,392),name,fill='white')
    sheet.save(out_dir/'input_review.png')
    (out_dir/'inputs.json').write_text(json.dumps({'source':'REF02.webp','source_sha256':manifest['REF02']['sha256'],'views':records,'scale':'1 shared pixel scale; no mirroring or generated new views'},indent=2))
    return records

if __name__=='__main__':
    print(prepare(sys.argv[1],sys.argv[2]))
