import bpy, numpy as np
from pathlib import Path
p=Path(r'C:\Programs\Adobe\SDS\WoodSquareFloor\WoodSquareFloor_basecolor.png')
im=bpy.data.images.load(str(p),check_existing=False); im.colorspace_settings.name='sRGB'
w,h=im.size; a=np.empty(w*h*4,np.float32); im.pixels.foreach_get(a); a=a.reshape(h,w,4)[::-1,:,:3]
l=a@np.array([.2126,.7152,.0722],np.float32); m=l<0.18
for yy in [1020,1024,1028,1032,1036]:
    inds=np.where(m[yy])[0]; runs=[]
    if len(inds):
      s=inds[0]; prev=inds[0]
      for x in inds[1:]:
        if x>prev+1: runs.append((s,prev)); s=x
        prev=x
      runs.append((s,prev))
    print(yy,[r for r in runs if r[1]-r[0]>=2])
