import argparse,json,hashlib
from pathlib import Path
import numpy as np,trimesh,vtk
from vtk.util.numpy_support import numpy_to_vtk,numpy_to_vtkIdTypeArray,vtk_to_numpy
from scipy.spatial import cKDTree
p=argparse.ArgumentParser();p.add_argument('--paint',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(exist_ok=True,parents=True)
g=np.load(a.paint);v=g['v'];f=g['f'];rgb=g['rgb']
pts=vtk.vtkPoints();pts.SetData(numpy_to_vtk(v,deep=1));cells=vtk.vtkCellArray();cells.SetData(numpy_to_vtkIdTypeArray(np.arange(0,len(f)*3+1,3,dtype=np.int64),deep=1),numpy_to_vtkIdTypeArray(f.astype(np.int64).ravel(),deep=1));d=vtk.vtkPolyData();d.SetPoints(pts);d.SetPolys(cells);cs=numpy_to_vtk(rgb.astype(np.float32),deep=1);cs.SetName('paint');d.GetPointData().SetScalars(cs)
base=trimesh.Trimesh(v,f,process=False);print('base',len(v),len(f),base.euler_number,flush=True)
res={}
for label,target in [('detail',180000),('light',85000)]:
 # Quadric collapse using shape and paint error, keeping volume. Validate topology independently.
 dec=vtk.vtkQuadricDecimation();dec.SetInputData(d);dec.SetTargetReduction(1-target/len(f));dec.VolumePreservationOn();dec.AttributeErrorMetricOn();dec.ScalarsAttributeOn();dec.SetScalarsWeight(.003);dec.Update();o=dec.GetOutput();vv=vtk_to_numpy(o.GetPoints().GetData()).copy();ff=vtk_to_numpy(o.GetPolys().GetConnectivityArray()).reshape(-1,3).copy();cc=vtk_to_numpy(o.GetPointData().GetScalars()).copy()
 mm=trimesh.Trimesh(vv,ff,process=False)
 if not mm.is_watertight or mm.euler_number!=base.euler_number:
  print('QEM topology mismatch; use topology-preserving decimator',label,mm.is_watertight,mm.euler_number,flush=True)
  dec=vtk.vtkDecimatePro();dec.SetInputData(d);dec.SetTargetReduction(1-target/len(f));dec.PreserveTopologyOn();dec.SplittingOff();dec.BoundaryVertexDeletionOff();dec.SetMaximumError(.0025);dec.Update();o=dec.GetOutput();vv=vtk_to_numpy(o.GetPoints().GetData()).copy();ff=vtk_to_numpy(o.GetPolys().GetConnectivityArray()).reshape(-1,3).copy();cc=vtk_to_numpy(o.GetPointData().GetScalars()).copy();mm=trimesh.Trimesh(vv,ff,process=False);method='VTK DecimatePro PreserveTopology'
 else:method='VTK quadric error decimation with color and volume'
 # Match source topology, otherwise withhold lower mesh.
 if not mm.is_watertight or mm.euler_number!=base.euler_number:
  print('REJECTED',label,len(ff),mm.is_watertight,mm.euler_number,flush=True);continue
 mm.visual.vertex_colors=np.column_stack([np.clip(np.rint(cc),0,255).astype(np.uint8),np.full(len(vv),255,np.uint8)]);file=a.out/('CHIBI01_R09_'+label+'_srgb.glb');mm.export(file)
 tree=cKDTree(vv);dist,_=tree.query(v,k=1,workers=2)
 res[label]=dict(method=method,faces=len(ff),vertices=len(vv),watertight=bool(mm.is_watertight),euler=int(mm.euler_number),volume=float(mm.volume),volume_change_percent=100*(mm.volume/base.volume-1),nearest_vertex_error_p95=float(np.quantile(dist,.95)),degenerate=int((mm.area_faces<1e-12).sum()),sha256=hashlib.sha256(file.read_bytes()).hexdigest());print(label,res[label],flush=True)
(a.out/'lod_manifest.json').write_text(json.dumps(res,indent=2))
