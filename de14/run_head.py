"""R07 geometry-only inference. Each invocation uses one model in its own process."""
import argparse, hashlib, json, os, subprocess, sys, time
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument('--model',required=True,choices=['2mv','2.1'])
p.add_argument('--upstream',type=Path,required=True)
p.add_argument('--inputs',type=Path,required=True)
p.add_argument('--out',type=Path,required=True)
a=p.parse_args()
a.out.mkdir(parents=True,exist_ok=True)
os.environ.setdefault('PYTORCH_CUDA_ALLOC_CONF','expandable_segments:True')
import torch
import numpy as np
from PIL import Image
if not torch.cuda.is_available():
    raise RuntimeError('CUDA GPU required. No paid fallback.')
gpu=torch.cuda.get_device_properties(0)
if gpu.total_memory/2**30 < (10 if a.model=='2.1' else 6):
    raise RuntimeError('Insufficient GPU memory for selected shape model')
source=a.upstream.resolve()
if a.model=='2mv':
    sys.path.insert(0,str(source))
    from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline
    model_id='tencent/Hunyuan3D-2mv'
    options={'subfolder':'hunyuan3d-dit-v2-mv','variant':'fp16'}
    condition={'front':Image.open(a.inputs/'front.png').convert('RGBA')}
else:
    sys.path.insert(0,str(source/'hy3dshape'))
    from hy3dshape.pipelines import Hunyuan3DDiTFlowMatchingPipeline
    model_id='tencent/Hunyuan3D-2.1'
    # Only fetch shape FP16 weights; skip texture and duplicate precision variants.
    from huggingface_hub import HfApi, snapshot_download
    sub='hunyuan3d-dit-v2-1'
    dest=Path(os.path.expanduser(os.path.join(os.environ.get('HY3DGEN_MODELS','~/.cache/hy3dgen'),model_id)))
    cached=dest/sub
    safe=cached/'model.fp16.safetensors'
    ckpt=cached/'model.fp16.ckpt'
    if not ((cached/'config.yaml').is_file() and (safe.is_file() or ckpt.is_file())):
        info=HfApi().model_info(model_id)
        names={s.rfilename for s in info.siblings}
        selected=sub+'/model.fp16.safetensors' if sub+'/model.fp16.safetensors' in names else sub+'/model.fp16.ckpt'
        assert selected in names, 'Official FP16 shape weights not found'
        snapshot_download(model_id,revision=info.sha,allow_patterns=[sub+'/config.yaml',selected],local_dir=str(dest))
        (a.out/'hub_revision.txt').write_text(info.sha)
    options={'subfolder':sub,'variant':'fp16','use_safetensors':safe.is_file()}
    condition=Image.open(a.inputs/'front.png').convert('RGBA')
t=time.monotonic()
pipe=Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(model_id,device='cuda',dtype=torch.float16,**options)
# Record actual configured image processor output before inference.
processor=pipe.image_processor
processed=processor(condition)
img=processed['image'].detach().cpu()
mask=processed['mask'].detach().cpu()
while img.ndim>3: img=img[0]
while mask.ndim>2: mask=mask[0]
rgb=((img.permute(1,2,0).numpy()+1)*127.5).round().clip(0,255).astype(np.uint8)
alpha=((mask.numpy()+1)*127.5).round().clip(0,255).astype(np.uint8)
Image.fromarray(rgb).save(a.out/'actual_input.png')
Image.fromarray(alpha).save(a.out/'actual_mask.png')
expected=np.asarray(Image.open(a.inputs/'expected_front.png').convert('RGB'))
expected_mask=np.asarray(Image.open(a.inputs/'expected_mask.png').convert('L'))>127
actual_mask=alpha>127
gate={'size':list(rgb.shape[:2]),'processor':type(processor).__name__,'border_ratio':getattr(processor,'border_ratio',None)}
if rgb.shape==expected.shape and actual_mask.shape==expected_mask.shape:
    gate.update(rgb_mae_0_255=float(np.abs(rgb.astype(np.float32)-expected.astype(np.float32)).mean()),mask_iou=float((actual_mask&expected_mask).sum()/max(1,(actual_mask|expected_mask).sum())))
gate['status']='MATCH_DE13' if gate.get('rgb_mae_0_255',100)<=1 and gate.get('mask_iou',0)>=0.995 else 'DIFFERENT_FROM_DE13'
(a.out/'input_gate.json').write_text(json.dumps(gate,indent=2))
print(gate,flush=True)
if a.model=='2mv': assert gate['status']=='MATCH_DE13','Single-view input differs from DE13 approved processing'
chunks=20000 if a.model=='2mv' else 8000
with torch.inference_mode():
    mesh=pipe(image=condition,num_inference_steps=50,octree_resolution=380,num_chunks=chunks,
              generator=torch.Generator(device='cuda').manual_seed(12345),output_type='trimesh')[0]
if mesh is None or len(mesh.vertices)<100 or len(mesh.faces)<100:
    raise RuntimeError('Model did not return a usable mesh')
if not np.isfinite(mesh.vertices).all():
    raise RuntimeError('Non-finite mesh coordinates')
f=a.out/'candidate.glb'
mesh.export(str(f))
if not f.is_file() or f.stat().st_size<1024:
    raise RuntimeError('Missing GLB')
receipt={'status':'GEOMETRY_GENERATED_NOT_ACCEPTED','ai_generated':True,
 'model':model_id,'source_revision':subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip(),
 'gpu':gpu.name,'vram_gib':round(gpu.total_memory/2**30,2),'torch':torch.__version__,
 'peak_allocated_gib':round(torch.cuda.max_memory_allocated()/2**30,2),
 'seconds':round(time.monotonic()-t,1),'seed':12345,'steps':50,'octree':380,
 'input_views':list(condition) if isinstance(condition,dict) else ['front'],
 'num_chunks':chunks,'actual_preprocessor':gate,'front_sha256':hashlib.sha256((a.inputs/'front.png').read_bytes()).hexdigest(),
 'vertices':len(mesh.vertices),'faces':len(mesh.faces),'watertight':bool(mesh.is_watertight),
 'sha256':hashlib.sha256(f.read_bytes()).hexdigest(),
 'texture':'NOT_DONE','rig':'NOT_DONE','visual_acceptance':'PENDING'}
(a.out/'generation.json').write_text(json.dumps(receipt,indent=2))
print(json.dumps(receipt,indent=2))
