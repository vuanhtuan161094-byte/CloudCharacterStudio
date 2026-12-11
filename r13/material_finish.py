"""Retune material response without changing any source geometry, UV or base color image."""
import argparse,json,struct,hashlib
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('input',type=Path);p.add_argument('output',type=Path);a=p.parse_args();b=a.input.read_bytes();n=struct.unpack_from('<I',b,12)[0];d=json.loads(b[20:20+n]);data=b[28+n:];orig=json.loads(json.dumps(d));
# Preserve diffuse paint. Replace noisy pixel-scale MR values with coherent material response.
params=[(0,.72),(0,.48),(.02,.61),(.12,.47),(.36,.43),(.12,.32)]
for m,(metal,rough) in zip(d['materials'][:6],params):
 pbr=m['pbrMetallicRoughness'];pbr.pop('metallicRoughnessTexture',None);pbr['metallicFactor']=metal;pbr['roughnessFactor']=rough
 for key in ['KHR_materials_clearcoat','KHR_materials_sheen']:
  ext=m.get('extensions',{}).get(key)
  if not ext:continue
  if key.endswith('clearcoat'):ext['clearcoatFactor']*=.5
  else:ext['sheenColorFactor']=[x*.7 for x in ext['sheenColorFactor']]
for k in ['accessors','bufferViews','meshes','nodes','images','textures','samplers']:assert d[k]==orig[k]
d['asset']['generator']+=' | restrained PBR material response';j=json.dumps(d,separators=(',',':')).encode();j+=b' '*((-len(j))%4);a.output.write_bytes(struct.pack('<III',0x46546c67,2,28+len(j)+len(data))+struct.pack('<II',len(j),0x4e4f534a)+j+struct.pack('<II',len(data),0x004e4942)+data)
print('material-only adjustment',a.output,hashlib.sha256(a.output.read_bytes()).hexdigest())
