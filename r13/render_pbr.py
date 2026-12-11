"""Actual offscreen VTK PBR GLB renders with matched lighting/cameras. No fake Blender claim."""
import argparse,math,json,time
from pathlib import Path
import vtk,numpy as np
from vtk.util.numpy_support import numpy_to_vtk
from PIL import Image
p=argparse.ArgumentParser();p.add_argument('--base',type=Path,required=True);p.add_argument('--model',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(exist_ok=True,parents=True)
# Gentle non-directional studio environment; linear RGB texture, no user image.
W,H=256,128;y,x=np.mgrid[0:H,0:W];env=np.zeros((H,W,3),np.float32);env[:]=[.34,.34,.34]
for cx,cy,sx,sy,power,col in [(55,32,26,17,.60,[1,.98,.94]),(180,48,35,20,.40,[.95,.97,1]),(240,30,15,14,.50,[1,.98,1])]:
 d=np.minimum(abs(x-cx),W-abs(x-cx));env+=np.exp(-.5*((d/sx)**2+((y-cy)/sy)**2))[:,:,None]*power*np.array(col,dtype=np.float32)
img=vtk.vtkImageData();img.SetDimensions(W,H,1);img.GetPointData().SetScalars(numpy_to_vtk(env.reshape(-1,3),deep=True));tex=vtk.vtkTexture();tex.SetInputData(img);tex.InterpolateOn();tex.MipmapOn();tex.UseSRGBColorSpaceOff()

def render(tag,path,angles):
 t0=time.time();win=vtk.vtkRenderWindow();win.SetOffScreenRendering(1);win.SetSize(1024,1024);win.SetMultiSamples(4);imp=vtk.vtkGLTFImporter();imp.SetRenderWindow(win);imp.SetFileName(str(path));imp.Update();ren=imp.GetRenderer();ren.SetBackground(.235,.22,.255);ren.UseImageBasedLightingOn();ren.SetEnvironmentTexture(tex);ren.RemoveAllLights();ren.SetAutomaticLightCreation(False)
 for pos,color,intensity in [((-2.5,3.5,5),(1,.99,.98),1.15),((3,1.5,3),(.98,.99,1),.6),((0,3,-4),(1,.99,1),.7)]:
  l=vtk.vtkLight();l.SetLightTypeToSceneLight();l.SetPosition(*pos);l.SetFocalPoint(0,0,0);l.SetColor(*color);l.SetIntensity(intensity);ren.AddLight(l)
 actors=ren.GetActors();actors.InitTraversal();count=actors.GetNumberOfItems();info=[]
 for i in range(count):
  act=actors.GetNextActor();prop=act.GetProperty();prop.SetInterpolationToPBR();info.append({'metallic':prop.GetMetallic(),'roughness':prop.GetRoughness(),'textures':prop.GetNumberOfTextures()})
 bounds=ren.ComputeVisiblePropBounds();print(tag,count,bounds,'props',info[:8],flush=True)
 # source glTF Y up, positive Z front. fixed same center/scale both variants.
 center=(0.,-0.003,0.);cam=ren.GetActiveCamera();cam.ParallelProjectionOn();cam.SetParallelScale(1.135);cam.SetViewUp(0,1,0)
 for angle in angles:
  rad=math.radians(angle);cam.SetPosition(5*math.sin(rad),.0,5*math.cos(rad));cam.SetFocalPoint(*center);ren.ResetCameraClippingRange();win.Render();w=vtk.vtkWindowToImageFilter();w.SetInput(win);w.SetInputBufferTypeToRGB();w.ReadFrontBufferOff();w.Update();o=a.out/f'{tag}_{angle:03}.png';wr=vtk.vtkPNGWriter();wr.SetFileName(str(o));wr.SetInputConnection(w.GetOutputPort());wr.Write();print('rendered',o.name,round(time.time()-t0,1),flush=True)
 win.Finalize();return {'actor_count':count,'bounds':bounds,'properties':info,'renderer':win.GetClassName()}
receipts={'engine':'VTK '+vtk.vtkVersion.GetVTKVersion(),'shading':'PBR metallic/roughness; actual imported GLB texture. VTK may not implement all KHR material extensions.','base':render('R12',a.base,[0,45]),'master':render('R13',a.model,[0,45,90,135,180,270,315])};(a.out/'render_receipt.json').write_text(json.dumps(receipts,indent=2))
