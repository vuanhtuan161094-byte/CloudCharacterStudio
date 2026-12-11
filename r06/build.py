"""R06 CHIBI-01 hybrid candidate. Fresh isolated AI head/body + authored separate meshes.
No R04/R05 geometry, no automatic art approval, no rig or animation claims.
Coordinates: X lateral, -Y front, Z up. Bare body height 2.0.
"""
import argparse, hashlib, json, math, sys
from pathlib import Path
import bpy, bmesh
from mathutils import Vector, Matrix
from math import sin, cos, pi, sqrt
p=argparse.ArgumentParser(); p.add_argument('--prep',type=Path,required=True);p.add_argument('--ai',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);a.prep=a.prep.resolve();a.ai=a.ai.resolve();a.out=a.out.resolve();a.out.mkdir(parents=True,exist_ok=True)
cal=json.loads((a.prep/'calibration.json').read_text())
bpy.ops.wm.read_factory_settings(use_empty=True);scene=bpy.context.scene
COL={}
for name in ['01_BaseBody','02_Face','03_Hair','04_UpperCostume','05_LowerCostume','06_Armor','07_Ornaments','08_Weapon','90_Studio']:
 c=bpy.data.collections.new(name);scene.collection.children.link(c);COL[name]=c
BODY,FACE,HAIR,UPPER,LOWER,ARMOR,ORN,WEAPON,STUDIO=list(COL.values())
def move(ob,c):
 for old in list(ob.users_collection):old.objects.unlink(ob)
 c.objects.link(ob);return ob

def lin(v):
 v=v/255;return v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4

def rgba(rgb):return (*[lin(v) for v in rgb],1)

def material(name,rgb,metal=0,rough=.65,img=None,em=0):
 m=bpy.data.materials.new(name);m.diffuse_color=rgba(rgb);m.use_nodes=True;n=m.node_tree.nodes;bs=n.get('Principled BSDF');bs.inputs['Base Color'].default_value=rgba(rgb);bs.inputs['Metallic'].default_value=metal;bs.inputs['Roughness'].default_value=rough;bs.inputs['Specular IOR Level'].default_value=.25
 if img:
  tex=n.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(a.prep/img),check_existing=True);tex.extension='EXTEND';m.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color']);m.node_tree.links.new(tex.outputs['Color'],bs.inputs['Emission Color']);bs.inputs['Emission Strength'].default_value=em
 return m
skin=material('Skin | soft painted',[248,221,222],rough=.8)
face_mat=material('Face | 4-view authored projection',[248,221,222],rough=.86,img='head_atlas.png',em=.25)
hair_mat=material('Hair | root-tip UV paint',[220,193,248],rough=.47,img='hair_paint.png',em=.06)
hair_root=material('Hair cap | pearl lavender',[220,204,245],rough=.53)
cloud_mat=material('Robes | vector cloud UV paint',[145,84,221],rough=.68,img='cloud_cloth.png',em=.06)
light_cloth=material('Silk | lavender UV paint',[217,185,249],rough=.66,img='lavender_cloth.png')
plain_cloth=material('Silk | deep violet UV paint',[102,52,178],rough=.68,img='plain_cloth.png')
dark=material('Bodice | dark violet',[49,30,83],rough=.61)
black=material('Armor | charcoal purple',[41,27,65],metal=.13,rough=.44)
gold=material('Trim | antique gold',[223,175,96],metal=.52,rough=.32)
light_gold=material('Trim | pale gold',[248,212,146],metal=.4,rough=.34)
gemmat=material('Gem | faceted amethyst',[143,61,226],metal=.18,rough=.25)
pearl=material('Pearl',[237,221,251],rough=.28)
blade_mat=material('Sword | blue lavender steel',[143,167,246],metal=.42,rough=.27)
clay=material('Review | gray clay',[155,155,155],rough=.8)

def mesh(name,verts,faces,mat,c,uv=None,smooth=True):
 me=bpy.data.meshes.new(name);me.from_pydata(verts,[],faces);me.update();ob=bpy.data.objects.new(name,me);c.objects.link(ob);me.materials.append(mat)
 if uv is not None:
  uvlay=me.uv_layers.new(name='UVMap')
  for loop in me.loops:uvlay.data[loop.index].uv=uv[loop.vertex_index]
 for poly in me.polygons:poly.use_smooth=smooth
 return ob

def normals(ob):
 bm=bmesh.new();bm.from_mesh(ob.data);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(ob.data);bm.free();ob.data.update()

def active(ob):
 bpy.ops.object.select_all(action='DESELECT');ob.select_set(True);bpy.context.view_layer.objects.active=ob

def mod_apply(ob,mod):
 active(ob);bpy.ops.object.modifier_apply(modifier=mod.name)

def thickness(ob,d=.006):
 m=ob.modifiers.new('Fabric real thickness','SOLIDIFY');m.thickness=d;m.offset=0;m.use_even_offset=True;mod_apply(ob,m)

def bevel(ob,width=.005,segments=2):
 m=ob.modifiers.new('Crisp edge bevel','BEVEL');m.width=width;m.segments=segments;mod_apply(ob,m)

def line(name,pts,r,mat,c,closed=False):
 cu=bpy.data.curves.new(name,'CURVE');cu.dimensions='3D';cu.resolution_u=2;cu.bevel_depth=r;cu.bevel_resolution=3;cu.use_fill_caps=True
 sp=cu.splines.new('POLY');sp.points.add(len(pts)-1)
 for q,v in zip(sp.points,pts):q.co=(*v,1)
 sp.use_cyclic_u=closed;ob=bpy.data.objects.new(name,cu);c.objects.link(ob);cu.materials.append(mat);active(ob);bpy.ops.object.convert(target='MESH');return bpy.context.object

def spline(points,t):
 pts=[Vector(x) for x in points];s=min(t*(len(pts)-1),len(pts)-1-1e-8);i=int(s);u=s-i
 p0=pts[max(0,i-1)];p1=pts[i];p2=pts[i+1];p3=pts[min(len(pts)-1,i+2)]
 return .5*((2*p1)+(-p0+p2)*u+(2*p0-5*p1+4*p2-p3)*u*u+(-p0+3*p1-3*p2+p3)*u*u*u)

def interp(values,t):
 if len(values)==1:return values[0]
 s=max(0,min(t,1))*(len(values)-1);i=min(int(s),len(values)-2);u=s-i;return values[i]*(1-u)+values[i+1]*u

def frame(points,t,outward):
 pos=spline(points,t);tan=spline(points,min(1,t+.002))-spline(points,max(0,t-.002));tan.normalize()
 n=Vector(outward);n=n-tan*n.dot(tan)
 if n.length<.01:n=Vector((0,1,0))-tan*tan.y
 if n.length<.01:n=Vector((1,0,0))-tan*tan.x
 n.normalize();w=tan.cross(n).normalized();return pos,tan,w,n

def leaf(name,points,widths,depths,outward=(0,-1,0),mat=hair_mat,c=HAIR,N=36,K=16):
 # Swept lens-like cross section, sharp tapered tips, individual editable locks.
 v=[];uv=[];f=[]
 for i in range(N+1):
  t=i/N;pos,tan,w,n=frame(points,t,outward);ww=max(.001,interp(widths,t));dd=max(.0007,interp(depths,t))
  for j in range(K):
   th=2*pi*j/K;xx=cos(th);yy=sin(th);v.append(pos+w*(ww*xx)+n*(dd*yy*(1-.22*abs(xx))));uv.append((j/K,t))
 for i in range(N):
  for j in range(K):f.append((i*K+j,i*K+(j+1)%K,(i+1)*K+(j+1)%K,(i+1)*K+j))
 f.extend([tuple(reversed(range(K))),tuple(N*K+j for j in range(K))]);ob=mesh(name,v,f,mat,c,uv);normals(ob);return ob

def ribbon(name,points,widths,outward,mat,c,fold=.016,trim=True,N=40,K=16):
 # Real separate thin fabric sheet. Width, twist and folds are independent of color.
 v=[];uv=[];f=[]
 for i in range(N+1):
  t=i/N;pos,tan,w,n=frame(points,t,outward);ww=max(.002,interp(widths,t));tw=.18*sin(pi*t)
  for j in range(K+1):
   u=j/K;q=2*u-1;d=fold*(cos(q*pi*2+.65*t)+.45*sin(q*pi+t*4))*sin(pi*t)**.45
   v.append(pos+w*(q*ww)+n*(d+ww*q*tw));uv.append((u,t))
 for i in range(N):
  for j in range(K):
   k=i*(K+1)+j;f.append((k,k+1,k+K+2,k+K+1))
 ob=mesh(name,v,f,mat,c,uv);thickness(ob,.006)
 if trim:
  for j,label in [(0,'edgeL'),(K,'edgeR')]:line(name+' | '+label,[v[i*(K+1)+j] for i in range(N+1)],.0045,gold,c)
  line(name+' | hem',[v[N*(K+1)+j] for j in range(K+1)],.0045,gold,c)
 return ob

def loft(name,rings,mat,c,K=48,cap=True):
 # rings (z, centerX, centerY, radiusX, radiusY)
 v=[];uv=[];f=[]
 for i,(z,x,y,rx,ry) in enumerate(rings):
  for j in range(K):
   th=2*pi*j/K;v.append((x+rx*cos(th),y+ry*sin(th),z));uv.append((j/K,i/(len(rings)-1)))
 for i in range(len(rings)-1):
  for j in range(K):f.append((i*K+j,i*K+(j+1)%K,(i+1)*K+(j+1)%K,(i+1)*K+j))
 if cap:f.extend([tuple(reversed(range(K))),tuple((len(rings)-1)*K+j for j in range(K))])
 ob=mesh(name,v,f,mat,c,uv);normals(ob);return ob

def gem(name,center,rx,ry,rz,mat,c):
 x,y,z=center;v=[(x,y,z+rz),(x+rx,y,z),(x,y+ry,z),(x-rx,y,z),(x,y-ry,z),(x,y,z-rz)];f=[]
 for i in range(1,5):j=1+(i%4);f.extend([(0,i,j),(5,j,i)])
 ob=mesh(name,v,f,mat,c,smooth=False);normals(ob);return ob

def plate(name,outline,y,depth,mat,c,rim=True):
 # XZ outline, convex faceted surface with crisp bevel. Front is -Y.
 center=Vector((sum(x for x,z in outline)/len(outline),y-depth*.45,sum(z for x,z in outline)/len(outline)))
 v=[(x,y,z) for x,z in outline]+[(x,y+depth,z) for x,z in outline]+[center];N=len(outline);f=[]
 for i in range(N):j=(i+1)%N;f.extend([(i,j,2*N),(i,N+i,N+j,j)])
 f.append(tuple(N+i for i in reversed(range(N))));ob=mesh(name,v,f,mat,c,smooth=False);normals(ob);bevel(ob,.0025,2)
 if rim:line(name+' | border',[(x,y-.004,z) for x,z in outline],.004,gold,c,True)
 return ob

def import_ai(path,name,c):
 assert path.is_file() and path.stat().st_size>1000,path
 old=set(bpy.data.objects);bpy.ops.import_scene.gltf(filepath=str(path));new=[o for o in bpy.data.objects if o not in old];meshes=[o for o in new if o.type=='MESH'];assert meshes
 bpy.ops.object.select_all(action='DESELECT')
 for o in meshes:o.select_set(True)
 bpy.context.view_layer.objects.active=meshes[0];bpy.ops.object.join();ob=bpy.context.object;mw=ob.matrix_world.copy();ob.parent=None;ob.matrix_world=Matrix.Identity(4)
 # Verified R05 conversion of TripoSR raw source to Blender upright.
 R=Matrix(((0,0,1,0),(-1,0,0,0),(0,-1,0,0),(0,0,0,1)))
 ob.data.transform(R@mw);ob.name=name;move(ob,c)
 for o in new:
  if o.name in bpy.data.objects and o!=ob and o.type!='MESH':bpy.data.objects.remove(o,do_unlink=True)
 normals(ob);return ob

def bounds(ob):
 v=[x.co for x in ob.data.vertices];return Vector(tuple(min(x[i] for x in v) for i in range(3))),Vector(tuple(max(x[i] for x in v) for i in range(3)))

def fit(ob,xw,yd,zlo,zhi):
 lo,hi=bounds(ob);ext=hi-lo;assert min(ext)>1e-6;center=(lo+hi)/2
 for v in ob.data.vertices:
  v.co.x=(v.co.x-center.x)*xw/ext.x;v.co.y=(v.co.y-center.y)*yd/ext.y;v.co.z=zlo+(v.co.z-lo.z)*(zhi-zlo)/ext.z
 ob.data.update()

def setmat(ob,m):
 ob.data.materials.clear();ob.data.materials.append(m)
 for poly in ob.data.polygons:poly.material_index=0;poly.use_smooth=True

body=import_ai(a.ai/'0/mesh.glb','Base | fresh REF03 AI body',BODY)
head=import_ai(a.ai/'1/mesh.glb','Head | fresh REF04 AI head',FACE)
# Full body height from the approved sheet; side silhouette constrains depth.
bh=cal['body'][0]['size'][1];fit(body,2*cal['body'][0]['size'][0]/bh,2*max(cal['body'][1]['size'][0],cal['body'][3]['size'][0])/bh,0,2)
# Separate at collar, no hair/clothing from AI reconstruction.
bm=bmesh.new();bm.from_mesh(body.data);bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),dist=.0001,plane_co=(0,0,1.405),plane_no=(0,0,1),clear_outer=True,clear_inner=False);bm.to_mesh(body.data);bm.free();body.data.update();setmat(body,skin)
# Neck bottom at 1.30; head top at 2.00; skull + jaw are matched to REF03.
head_h=.70;head_x=head_h*cal['head'][0]['size'][0]/cal['head'][0]['size'][1];head_y=head_h*cal['head'][1]['size'][0]/cal['head'][1]['size'][1];fit(head,head_x,head_y,1.30,2.0)
# Constrain the reconstructed head to measured front/right silhouette widths.
# Smooth bounds across rows to retain local AI shape; no global Laplacian smoothing.
vertices=list(head.data.vertices);bins=40;sections=[]
for i in range(bins+1):
 z=1.30+.70*i/bins;vv=[v.co for v in vertices if abs(v.co.z-z)<.7/bins*1.6]
 if not vv:vv=sorted((v.co for v in vertices),key=lambda v:abs(v.z-z))[:30]
 sections.append([min(v.x for v in vv),max(v.x for v in vv),min(v.y for v in vv),max(v.y for v in vv)])

def refrow(k,t):
 arr=cal['head'][k]['cross_sections'];s=(1-t)*(len(arr)-1);i=int(s);j=min(i+1,len(arr)-1);u=s-i;return [arr[i][l]*(1-u)+arr[j][l]*u for l in (0,1)]
for v in vertices:
 t=max(0,min(1,(v.co.z-1.30)/.70));idx=t*bins;i=min(int(idx),bins-1);u=idx-i;sec=[sections[i][j]*(1-u)+sections[i+1][j]*u for j in range(4)]
 fr=refrow(0,t);sr=refrow(1,t)
 tx0=(fr[0]-.5)*head_x;tx1=(fr[1]-.5)*head_x;ty0=(.5-sr[1])*head_y;ty1=(.5-sr[0])*head_y
 # Moderate, bounded adjustment, not an exact recovered anatomical scan.
 if sec[1]-sec[0]>.025 and tx1-tx0>.02:
  nx=tx0+(v.co.x-sec[0])/(sec[1]-sec[0])*(tx1-tx0);v.co.x=.40*v.co.x+.60*nx
 if sec[3]-sec[2]>.025 and ty1-ty0>.02:
  ny=ty0+(v.co.y-sec[2])/(sec[3]-sec[2])*(ty1-ty0);v.co.y=.45*v.co.y+.55*ny
head.data.update();normals(head);setmat(head,face_mat)
# Assign atlas by face facing direction. Front facial features use front projection;
# rear skull and ears use corresponding views. No duplicated front on back.
lo,hi=bounds(head);ext=hi-lo;uv=head.data.uv_layers.new(name='REF04_4view_projection')
for poly in head.data.polygons:
 n=poly.normal;cy=poly.center.y
 if cy<-.05 and n.y<.15:view=0
 elif n.y<-.35:view=0
 elif n.y>.60:view=2
 else:view=1 if n.x<0 else 3
 for li in poly.loop_indices:
  v=head.data.vertices[head.data.loops[li].vertex_index].co
  if view==0:u=(v.x-lo.x)/ext.x
  elif view==1:u=(hi.y-v.y)/ext.y
  elif view==2:u=(hi.x-v.x)/ext.x
  else:u=(v.y-lo.y)/ext.y
  w=(v.z-lo.z)/ext.z;u=max(.003,min(.997,u));w=max(.003,min(.997,w));uv.data[li].uv=((view%2+u)*.5,1-(view//2+1-w)*.5)
head.data.uv_layers.active=uv
# ---- Hair cap and separate swept locks (REF05) ----
v=[];uvs=[];fs=[];N=24;K=64
for i in range(N+1):
 t=i/N
 for j in range(K):
  th=2*pi*j/K;limit=1.60+.48*sin(th);phi=.005+(limit-.005)*t
  v.append((.294*sin(phi)*cos(th),.035+.293*sin(phi)*sin(th),1.765+.325*cos(phi)));uvs.append((j/K,t))
for i in range(N):
 for j in range(K):fs.append((i*K+j,i*K+(j+1)%K,(i+1)*K+(j+1)%K,(i+1)*K+j))
cap=mesh('Hair | fitted scalloped cap',v,fs,hair_root,HAIR,uvs);thickness(cap,.008)
# Front bangs, asymmetrical coverage of character's left eye (+X).
for i in range(5):
 leaf(f'Hair | swept fringe L {i+1:02}',[(-.065+i*.022,-.08+i*.006,2.052-i*.012),(.07+i*.025,-.237-i*.007,1.985-i*.045),(.22+i*.016,-.302+i*.006,1.83-i*.035),(.345+i*.008,-.22+i*.018,1.72-i*.016),(.405-i*.012,-.105+i*.025,1.79-i*.022)],[.042,.070,.080,.055,.001],[.026,.043,.046,.025,.001])
for i in range(3):
 leaf(f'Hair | swept fringe R {i+1:02}',[(-.07+i*.025,-.11,2.055-i*.018),(-.18-i*.035,-.23+i*.018,1.99-i*.04),(-.30-i*.024,-.267+i*.018,1.81-i*.04),(-.285-i*.035,-.22+i*.018,1.66-i*.03)],[.035,.067,.063,.001],[.022,.039,.030,.001])
leaf('Hair | right temple S curl',[(-.245,-.18,1.84),(-.34,-.215,1.65),(-.23,-.23,1.47),(-.32,-.23,1.39),(-.39,-.15,1.45)],[.05,.065,.052,.042,.001],[.029,.037,.032,.020,.001])
leaf('Hair | left temple swept tip',[(.235,-.09,1.92),(.34,-.09,1.72),(.30,-.075,1.57),(.42,.02,1.54)],[.04,.07,.055,.001],[.026,.045,.03,.001])
# Long rear locks, layered, broad roots taper into sharp curls. Separate front/back clearance.
for s in [-1,1]:
 for i in range(4):
  x=.045+.055*i;y=.22-.018*i;z=1.99-.018*i
  pts=[(s*x,y,z),(s*(x+.035),.28+.018*i,1.78),(s*(.13+.073*i),.32+.012*i,1.51-.025*i),(s*(.19+.09*i),.35+.012*i,1.25+.025*i),(s*(.13+.12*i),.40-.02*i,1.10+.07*i),(s*(.18+.12*i),.39-.03*i,1.18+.075*i)]
  leaf(f'Hair | back ribbon {s:+d}-{i}',pts,[.045,.08,.095,.085,.05,.001],[.029,.045,.044,.035,.02,.001],(0,1,0))
 for i in range(2):
  leaf(f'Hair | side flare {s:+d}-{i}',[(s*(.21+i*.028),.05,1.88),(s*(.28+i*.03),.13,1.64),(s*(.36+i*.06),.16,1.44),(s*(.52+i*.05),.16,1.47),(s*(.53+i*.06),.14,1.55)],[.045,.08,.067,.043,.001],[.025,.035,.03,.023,.001],(s*.4,1,0))
leaf('Hair | central rear lock',[(0,.25,2.03),(0,.34,1.81),(-.055,.38,1.55),(.02,.40,1.27),(.12,.39,1.14)],[.06,.095,.10,.075,.001],[.04,.055,.05,.04,.001],(0,1,0))
# High bun: ellipsoidal core plus sculpted overlapping wrapped segments.
loft('Hair | high bun core',[(2.015,0,.10,.085,.08),(2.055,0,.11,.125,.11),(2.14,0,.12,.15,.132),(2.235,0,.13,.12,.11),(2.29,0,.13,.035,.035),(2.30,0,.13,.003,.003)],hair_root,HAIR)
for i in range(7):
 th=2*pi*i/7;pts=[(.075*cos(th),.11+.065*sin(th),2.045),(.142*cos(th+.22),.12+.126*sin(th+.22),2.115),(.135*cos(th+.6),.13+.10*sin(th+.6),2.205),(.025*cos(th+.85),.13+.03*sin(th+.85),2.295)]
 leaf(f'Hair | bun wrap {i+1}',pts,[.035,.058,.055,.001],[.022,.028,.025,.001],(cos(th),sin(th),.15))
# ---- Tailored upper garment, collar, articulated openings (REF06A) ----
loft('Costume | fitted bodice',[(.955,0,.015,.19,.116),(1.035,0,.004,.146,.105),(1.115,0,0,.139,.102),(1.20,0,-.018,.165,.137),(1.28,0,-.014,.183,.148),(1.355,0,.005,.151,.11),(1.393,0,.01,.095,.085)],dark,UPPER,cap=False)
loft('Costume | high collar',[(1.37,0,0,.095,.085),(1.405,0,0,.094,.084),(1.445,0,0,.081,.072)],black,UPPER,cap=False)
for z,rx,ry in [(1.375,.095,.085),(1.445,.081,.072)]:line('Collar | gold rim',[(rx*cos(t*2*pi/64),ry*sin(t*2*pi/64),z) for t in range(64)],.004,gold,ORN,True)
# Sculpted chest overlay with leaf-shaped boundaries, black fitted fabric under it.
for s in [-1,1]:
 leaf(f'Bodice | violet shaped panel {s}',[(s*.025,-.142,1.20),(s*.080,-.168,1.245),(s*.132,-.14,1.28),(s*.148,-.095,1.315)],[.008,.060,.048,.001],[.006,.020,.015,.001],(0,-1,0),plain_cloth,UPPER,N=24)
 line(f'Bodice | decorative V {s}',[(0,-.144,1.08),(s*.045,-.154,1.13),(s*.096,-.156,1.185),(s*.125,-.156,1.245),(s*.148,-.122,1.31)],.006,gold,ORN)
 line(f'Bodice | gold side seam {s}',[(s*.095,-.082,1.035),(s*.135,-.106,1.12),(s*.168,-.09,1.22)],.004,gold,ORN)
gem('Collar | amethyst clasp',(0,-.087,1.399),.027,.011,.032,gemmat,ORN)
# Sleeves with flared open cuffs. Deliberate asymmetrical lower folds; mesh walls.
for s in [-1,1]:
 pts=[(s*.143,.005,1.342),(s*.23,.003,1.255),(s*.34,.006,1.145),(s*.445,.012,1.043)]
 v=[];uvs=[];fs=[];N=34;K=48
 for i in range(N+1):
  t=i/N;pos,tan,w,n=frame(pts,t,(0,-1,0));r=interp([.064,.076,.09,.145],t)
  for j in range(K):
   th=2*pi*j/K;point=pos+w*(r*cos(th)*(1+.055*sin(th*3+2*t)))+n*(r*.75*sin(th));point.z-=.15*t**2.3*max(0,-w.z*cos(th))/.75;point+=tan*(.025*t**2*sin(th*2));v.append(point);uvs.append((j/K,t))
 for i in range(N):
  for j in range(K):fs.append((i*K+j,i*K+(j+1)%K,(i+1)*K+(j+1)%K,(i+1)*K+j))
 ob=mesh(f'Sleeve | outer cloud silk {s}',v,fs,cloud_mat,UPPER,uvs);thickness(ob,.007);line(f'Sleeve | gold open cuff {s}',v[N*K:(N+1)*K],.005,gold,ORN,True)
 leaf(f'Sleeve | fitted inner sleeve {s}',[(s*.16,.002,1.32),(s*.27,.002,1.22),(s*.36,.003,1.135),(s*.425,.006,1.062)],[.054,.052,.048,.042],[.054,.051,.046,.041],(0,-1,0),light_cloth,UPPER,N=26)
 # Shoulder shell front and posterior plates are separate and can later be rigged.
 outline=[(s*x,z) for x,z in [( .135,1.345),(.181,1.405),(.235,1.363),(.258,1.291),(.206,1.262),(.145,1.290)]]
 plate(f'Armor | shoulder front {s}',outline,-.101,.044,black,ARMOR)
 outline2=[(s*x,z) for x,z in [(.144,1.345),(.196,1.395),(.25,1.34),(.25,1.28),(.18,1.275)]]
 plate(f'Armor | shoulder back {s}',outline2,.075,.025,black,ARMOR)
 gem(f'Armor | shoulder gem {s}',(s*.198,-.13,1.335),.026,.012,.028,gemmat,ARMOR)
 # wrist cuff using loft around local arm axis, trimmed as separate plate
 plate(f'Armor | wrist guard {s}',[(s*.377,1.115),(s*.419,1.132),(s*.458,1.066),(s*.417,1.035),(s*.389,1.064)],-.048,.028,black,ARMOR)
# ---- Waist and lower clothing (REF06B) ----
loft('Waist | fitted sash',[(.963,0,.005,.185,.119),(1.00,0,.002,.164,.113),(1.052,0,.002,.155,.109)],plain_cloth,LOWER,cap=False)
for z,rx,ry in [(.971,.183,.12),(1.052,.155,.109)]:line('Waist | gold seam',[(rx*cos(t*2*pi/64),ry*sin(t*2*pi/64),z) for t in range(64)],.004,gold,ORN,True)
# Short opaque underskirt leaves central front legs visible. Independent panels overlap.
loft('Skirt | short inner garment',[(.785,0,.007,.215,.132),(.855,0,.007,.202,.133),(.964,0,.005,.19,.118)],light_cloth,LOWER,cap=False)
for s in [-1,1]:
 # Petal-shaped hip panels
 for i in range(2):
  ribbon(f'Skirt | upper overlapping petal {s}-{i}',[(s*.075,-.107+i*.045,1.005-i*.032),(s*.18,-.132+i*.035,.915-i*.026),(s*.265,-.09+i*.035,.825-i*.032)],[.075,.115,.002],(0,-1,0),plain_cloth,LOWER,fold=.009,trim=True,N=28)
 # Outer curved cloud panels with a curling rising tip. Front and back remain separate.
 ribbon(f'Skirt | outer cloud sweep {s}',[(s*.14,.075,.995),(s*.235,.09,.83),(s*.37,.115,.63),(s*.58,.12,.44),(s*.66,.09,.31),(s*.72,.04,.43),(s*.71,.02,.52)],[.070,.115,.168,.205,.165,.095,.002],(0,-1,0),cloud_mat,LOWER,fold=.028,trim=True,N=60)
 ribbon(f'Skirt | rear layered cloud {s}',[(s*.105,.127,.985),(s*.18,.18,.76),(s*.32,.23,.52),(s*.49,.25,.34),(s*.60,.235,.40)],[.07,.13,.18,.16,.002],(0,1,0),plain_cloth,LOWER,fold=.024,trim=True,N=46)
 ribbon(f'Skirt | front lavender ribbon {s}',[(s*.048,-.134,1.00),(s*.12,-.164,.83),(s*.215,-.173,.60),(s*.24,-.13,.39),(s*.30,-.075,.26)],[.045,.09,.094,.067,.002],(0,-1,0),light_cloth,LOWER,fold=.014,trim=True,N=46)
 ribbon(f'Skirt | inner rear lavender leaf {s}',[(s*.055,.126,.974),(s*.13,.17,.73),(s*.15,.22,.42),(s*.22,.18,.20)],[.06,.105,.12,.002],(0,1,0),light_cloth,LOWER,fold=.018,trim=False,N=40)
 # Waist bow with tapered sculpted lobes, distinct central jewel.
 leaf(f'Waist | bow lobe {s}',[(0,-.145,1.025),(s*.072,-.19,1.063),(s*.13,-.168,1.05),(s*.108,-.15,1.008),(0,-.15,1.015)],[.008,.040,.047,.035,.002],[.006,.018,.025,.018,.002],(0,-1,0),light_cloth,ORN,N=28)
 ribbon(f'Waist | bow tail {s}',[(s*.017,-.17,1.01),(s*.068,-.18,.92),(s*.12,-.17,.84)],[.025,.04,.002],(0,-1,0),light_cloth,ORN,fold=.008,trim=True,N=24)
plate('Waist | faceted gold clasp',[(0,1.084),(.054,1.03),(0,.977),(-.054,1.03)],-.195,.025,gold,ORN,False);gem('Waist | central gemstone',(0,-.216,1.03),.032,.017,.039,gemmat,ORN)
# ---- Boots and metal greaves ----
for s in [-1,1]:
 x=s*.151
 loft(f'Boot | sole {s}',[(.008,x,-.045,.100,.134),(.040,x,-.045,.104,.137),(.062,x,-.044,.097,.131)],gold,ARMOR)
 loft(f'Boot | shaped violet leather {s}',[(.047,x,-.045,.101,.132),(.105,x,-.055,.100,.13),(.165,x,-.005,.076,.085),(.245,x,.006,.077,.075),(.34,x,.012,.083,.079),(.46,x,.008,.092,.087),(.50,x,.004,.095,.09)],black,ARMOR)
 outline=[(x,.56),(x+.073,.485),(x+.072,.405),(x+.037,.32),(x,.275),(x-.037,.32),(x-.072,.405),(x-.073,.485)]
 plate(f'Boot | shin armor {s}',outline,-.082,.030,black,ARMOR)
 gem(f'Boot | knee gem {s}',(x,-.111,.477),.042,.018,.052,gemmat,ARMOR)
 line(f'Boot | gold chevron {s}',[(x-.075,-.10,.34),(x,-.119,.30),(x+.075,-.10,.34)],.006,gold,ARMOR)
 plate(f'Boot | ankle shield {s}',[(x,.225),(x+.052,.17),(x,.10),(x-.052,.17)],-.094,.025,gold,ARMOR,False);gem(f'Boot | ankle gem {s}',(x,-.118,.169),.024,.014,.029,gemmat,ARMOR)
# ---- Head ornament (REF07), fitted to bun, not fused with hair ----
plate('Crown | black gold pointed headpiece',[(-.13,2.075),(-.12,2.20),(-.045,2.30),(.012,2.385),(.075,2.28),(.10,2.13),(.06,2.065)],-.055,.035,black,ORN)
line('Crown | gold flame curl',[(-.074,-.068,2.12),(-.101,-.079,2.165),(-.042,-.083,2.14),(-.025,-.087,2.215),(.012,-.087,2.26),(.004,-.089,2.19),(.045,-.084,2.15),(.068,-.074,2.185)],.010,gold,ORN)
gem('Crown | flame center',(-.024,-.084,2.155),.032,.014,.043,light_gold,ORN)
bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=20,radius=.035,location=(.115,-.04,2.15));o=bpy.context.object;o.name='Crown | pearl';move(o,ORN);setmat(o,pearl)
for i in range(2):
 ribbon(f'Crown | rear ribbon {i}',[(.05,.17,2.10),(.18,.22,2.09-i*.02),(.28,.22,2.14-i*.05)],[.032,.048,.002],(0,1,0),plain_cloth,ORN,fold=.007,trim=False,N=28)
# ---- Separate weapon asset (REF07); not held in modeling pose ----
# Blade diamond cross-section. Sword origin is at grip center, independent of body.
v=[];f=[];rings=[(-.99,.001,.001),(-.88,.036,.012),(-.24,.052,.018),(-.16,.044,.018)]
for z,w,d in rings:v.extend([(-w,0,z),(0,-d,z),(w,0,z),(0,d,z)])
for i in range(len(rings)-1):
 for j in range(4):f.append((4*i+j,4*i+(j+1)%4,4*(i+1)+(j+1)%4,4*(i+1)+j))
f.extend([(3,2,1,0),(12,13,14,15)]);o=mesh('Sword | diamond steel blade',v,f,blade_mat,WEAPON,smooth=False);normals(o)
loft('Sword | violet grip',[(-.16,0,0,.032,.024),(.13,0,0,.028,.023)],dark,WEAPON,K=24)
for i in range(6):
 z=-.14+i*.045;line(f'Sword | grip wrap {i}',[(.033*cos(t*2*pi/32),.026*sin(t*2*pi/32),z+.013*t/32) for t in range(33)],.0035,gemmat,WEAPON)
for s in [-1,1]:
 plate(f'Sword | guard wing {s}',[(0,-.13),(s*.075,-.11),(s*.14,-.045),(s*.125,-.14),(s*.095,-.19),(s*.04,-.19)],-.025,.045,gold,WEAPON,False)
gem('Sword | guard crystal',(0,-.044,-.145),.041,.022,.057,gemmat,WEAPON);gem('Sword | pommel',(0,0,.155),.036,.026,.057,gold,WEAPON)
# Export independently, no artifact from R05 is read.
def export_objects(path,objects):
 bpy.ops.object.select_all(action='DESELECT')
 for ob in objects:ob.hide_set(False);ob.select_set(True)
 if objects:bpy.context.view_layer.objects.active=objects[0]
 bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',use_selection=True,export_cameras=False,export_lights=False,export_apply=True)
weapon=list(WEAPON.objects);export_objects(a.out/'CHIBI01_sword_R06.glb',weapon)
for o in weapon:o.hide_render=True;o.hide_set(True)
character=[o for c in [BODY,FACE,HAIR,UPPER,LOWER,ARMOR,ORN] for o in c.objects if o.type=='MESH']
export_objects(a.out/'CHIBI01_R06_candidate.glb',character)
# ---- Studio and actual multi-angle evidence ----
scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=24;scene.cycles.use_denoising=True
scene.render.image_settings.file_format='PNG';scene.render.film_transparent=False;scene.render.resolution_percentage=100;scene.render.resolution_x=768;scene.render.resolution_y=896
scene.world=bpy.data.worlds.new('Studio | neutral lavender gray');scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.16,.145,.18,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.65
scene.view_settings.view_transform='Standard';scene.view_settings.look='None';scene.view_settings.exposure=0

def aim(o,t):o.rotation_euler=(Vector(t)-o.location).to_track_quat('-Z','Y').to_euler()

def light(name,loc,power,size):
 d=bpy.data.lights.new(name,'AREA');d.energy=power;d.shape='DISK';d.size=size;o=bpy.data.objects.new(name,d);STUDIO.objects.link(o);o.location=loc;aim(o,(0,0,1.15))
light('Key',(-3,-4,5),380,4);light('Fill',(3,-2,3),180,3);light('Rim',(0,3,4),220,3)
cd=bpy.data.cameras.new('Review orthographic');cd.type='ORTHO';cd.ortho_scale=2.70;cam=bpy.data.objects.new('Review orthographic',cd);STUDIO.objects.link(cam);scene.camera=cam
images=[]
def render(name,deg,target=(0,0,1.19),scale=2.70,clay_mode=False):
 t=math.radians(deg);cd.ortho_scale=scale;cam.location=Vector(target)+Vector((4*sin(t),-4*cos(t),.035));aim(cam,target);bpy.context.view_layer.material_override=clay if clay_mode else None;scene.render.filepath=str(a.out/(name+'.png'));bpy.ops.render.render(write_still=True);images.append(name+'.png')
for deg in [0,45,90,180,270,315]:render(f'character_color_{deg:03}',deg)
for deg in [0,90,180,270]:render(f'character_clay_{deg:03}',deg,clay_mode=True)
render('face_color_000',0,(0,-.025,1.87),1.05);render('face_color_315',315,(0,-.025,1.87),1.05)
# Component-only renders allow independent review; preserve assembled visibility after.
for ob in character:ob.hide_render=ob not in list(BODY.objects)+list(FACE.objects)
render('base_head_clay_000',0,(0,0,1.0),2.40,True);render('base_head_clay_090',90,(0,0,1.0),2.40,True)
for ob in character:ob.hide_render=ob not in list(HAIR.objects)
render('hair_clay_180',180,(0,0,1.72),1.75,True)
for ob in character:ob.hide_render=True
for ob in weapon:ob.hide_render=False;ob.hide_set(False)
render('weapon_color_000',0,(0,0,-.40),1.45)
for ob in weapon:ob.hide_render=True;ob.hide_set(True)
for ob in character:ob.hide_render=False;ob.hide_set(False)
bpy.context.view_layer.material_override=None;cd.ortho_scale=2.70;cam.location=(2.83,-2.83,1.225);aim(cam,(0,0,1.19))
bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(a.out/'CHIBI01_R06_candidate.blend'))
counts={}
for k,c in COL.items():
 if c==STUDIO:continue
 meshes=[o for o in c.objects if o.type=='MESH'];tri=0;vert=0
 for o in meshes:o.data.calc_loop_triangles();tri+=len(o.data.loop_triangles);vert+=len(o.data.vertices)
 counts[k]={'objects':len(meshes),'triangles':tri,'vertices':vert,'uv_meshes':sum(bool(o.data.uv_layers) for o in meshes)}
receipt={'status':'REAL_HYBRID_CANDIDATE_NOT_ARTISTICALLY_ACCEPTED','character':'CHIBI-01','blender':bpy.app.version_string,'input_refs':cal['source_refs'],'ai_sources':{str(i):hashlib.sha256((a.ai/str(i)/'mesh.glb').read_bytes()).hexdigest() for i in (0,1)},'method':cal['multiview_note'],'components':counts,'images':images,'source_R05_used':False,'rigging':'NOT_DONE','retopology':'NOT_DONE','visual_acceptance':'PENDING','known_limits':['AI head/body fit is approximate','Projection seams and clothing intersections require visual review','No learned multi-view model executed','No runtime deformation validation','No final game triangle budget claimed']}
(a.out/'manifest.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(counts,indent=2))
