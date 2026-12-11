"""Convert authored sRGB vertex paint to the linear glTF color domain; preserve geometry."""
from pathlib import Path
import numpy as np, struct, json, hashlib, trimesh, argparse
parser=argparse.ArgumentParser();parser.add_argument('--out',type=Path,required=True);args=parser.parse_args();P=args.out.resolve()
for name in ['CHIBI01_R09_high_srgb','CHIBI01_R09_detail_srgb']:
    p=P/(name+'.glb');raw=p.read_bytes();size,typ=struct.unpack_from('<II',raw,12);assert typ==0x4e4f534a
    doc=json.loads(raw[20:20+size]);length,typ=struct.unpack_from('<II',raw,20+size);assert typ==0x004e4942
    blob=bytearray(raw[28+size:28+size+length]);prim=doc['meshes'][0]['primitives'][0];col=doc['accessors'][prim['attributes']['COLOR_0']];view=doc['bufferViews'][col['bufferView']]
    color=np.frombuffer(bytes(blob),dtype=np.uint8,count=col['count']*4,offset=view['byteOffset']+col.get('byteOffset',0)).reshape(-1,4).astype(np.float32)/255
    c=color[:,:3];color[:,:3]=np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)
    def append(arr,kind):
        arr=np.asarray(arr,dtype='<f4');off=len(blob);blob.extend(arr.tobytes());vi=len(doc['bufferViews']);doc['bufferViews'].append({'buffer':0,'byteOffset':off,'byteLength':arr.nbytes,'target':34962});ai=len(doc['accessors']);doc['accessors'].append({'bufferView':vi,'byteOffset':0,'componentType':5126,'count':len(arr),'type':kind,'min':arr.min(axis=0).tolist(),'max':arr.max(axis=0).tolist()});return ai
    prim['attributes']['COLOR_0']=append(color,'VEC4')
    if 'NORMAL' not in prim['attributes']:
        m=trimesh.load(p,force='mesh',process=False);prim['attributes']['NORMAL']=append(m.vertex_normals,'VEC3')
    doc['materials']=[{'name':'CHIBI01 R09 | refined vertex paint (source lighting baked)','pbrMetallicRoughness':{'baseColorFactor':[1,1,1,1],'metallicFactor':0,'roughnessFactor':.82},'doubleSided':True}];prim['material']=0
    doc['buffers'][0]['byteLength']=len(blob)
    s=json.dumps(doc,separators=(',',':')).encode();s+=b' '*((-len(s))%4);blob+=b'\0'*((-len(blob))%4)
    out=P/(name.replace('_srgb','')+'.glb');out.write_bytes(struct.pack('<III',0x46546c67,2,12+8+len(s)+8+len(blob))+struct.pack('<II',len(s),0x4e4f534a)+s+struct.pack('<II',len(blob),0x004e4942)+blob)
    m=trimesh.load(out,force='mesh',process=False);assert len(m.vertices)==len(color)
    print(out.name,out.stat().st_size,len(m.vertices),len(m.faces),hashlib.sha256(out.read_bytes()).hexdigest())
