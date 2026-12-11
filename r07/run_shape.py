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
    condition={k:Image.open(a.inputs/(k+'.png')).convert('RGBA') for k in ['front','back','left','right']}
else:
    sys.path.insert(0,str(source/'hy3dshape'))
    from hy3dshape.pipelines import Hunyuan3DDiTFlowMatchingPipeline
    model_id='tencent/Hunyuan3D-2.1'
    options={}
    condition=Image.open(a.inputs/'front.png').convert('RGBA')
t=time.monotonic()
pipe=Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(model_id,device='cuda',dtype=torch.float16,**options)
with torch.inference_mode():
    mesh=pipe(image=condition,num_inference_steps=50,octree_resolution=380,num_chunks=20000,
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
 'vertices':len(mesh.vertices),'faces':len(mesh.faces),'watertight':bool(mesh.is_watertight),
 'sha256':hashlib.sha256(f.read_bytes()).hexdigest(),
 'texture':'NOT_DONE','rig':'NOT_DONE','visual_acceptance':'PENDING'}
(a.out/'generation.json').write_text(json.dumps(receipt,indent=2))
print(json.dumps(receipt,indent=2))
