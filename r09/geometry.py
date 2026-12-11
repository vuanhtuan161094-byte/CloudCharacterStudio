import argparse, hashlib,json,time
from pathlib import Path
import numpy as np, trimesh,vtk
from vtk.util.numpy_support import numpy_to_vtk,numpy_to_vtkIdTypeArray,vtk_to_numpy
p=argparse.ArgumentParser();p.add_argument('--input',required=True,type=Path);p.add_argument('--out',required=True,type=Path);a=p.parse_args();a.out.mkdir(exist_ok=True,parents=True)
m=trimesh.load(a.input,force='mesh',process=False)
v=np.array(m.vertices);f=np.array(m.faces);rgb=np.array(m.visual.vertex_colors[:,:3]);
def poly(v,f,c):
 pts=vtk.vtkPoints();pts.SetData(numpy_to_vtk(v.astype(np.float32),deep=1));cells=vtk.vtkCellArray();cells.SetData(numpy_to_vtkIdTypeArray(np.arange(0,len(f)*3+1,3,dtype=np.int64),deep=1),numpy_to_vtkIdTypeArray(f.astype(np.int64).ravel(),deep=1));d=vtk.vtkPolyData();d.SetPoints(pts);d.SetPolys(cells);cs=numpy_to_vtk(c.astype(np.float32),deep=1);cs.SetName('paint');d.GetPointData().SetScalars(cs);return d
def arr(d):
 return vtk_to_numpy(d.GetPoints().GetData()).copy(),vtk_to_numpy(d.GetPolys().GetConnectivityArray()).reshape(-1,3).copy(),vtk_to_numpy(d.GetPointData().GetScalars()).copy()
def stats(v,f):
 m=trimesh.Trimesh(v,f,process=False);return dict(vertices=len(v),faces=len(f),watertight=bool(m.is_watertight),euler=int(m.euler_number),volume=float(m.volume),degenerate=int((m.area_faces<1e-12).sum()))
print('source',stats(v,f),flush=True)
d=poly(v,f,rgb)
s=vtk.vtkWindowedSincPolyDataFilter();s.SetInputData(d);s.SetNumberOfIterations(18);s.SetPassBand(.12);s.FeatureEdgeSmoothingOff();s.BoundarySmoothingOff();s.NonManifoldSmoothingOff();s.NormalizeCoordinatesOn();s.Update();sv,sf,sc=arr(s.GetOutput());assert np.array_equal(f,sf)
# Bound smoothing to 0.28% of original figure height.
delta=sv-v;dd=np.linalg.norm(delta,axis=1);cap=.0055;sv=v+delta*np.minimum(1,cap/np.maximum(dd,1e-9))[:,None]; print('displacement',np.quantile(np.linalg.norm(sv-v,axis=1),[.5,.9,.99,1]),flush=True)
np.savez_compressed(a.out/'geometry.npz',v=sv.astype(np.float32),f=f.astype(np.int32),rgb=rgb)
print('smooth',stats(sv,f),flush=True)
