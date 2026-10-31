import bpy, numpy as np
from pathlib import Path
p=Path(r'C:\Programs\Adobe\SDS\WoodSquareFloor\WoodSquareFloor_basecolor.png')
im=bpy.data.images.load(str(p),check_existing=False); im.colorspace_settings.name='sRGB'
w,h=im.size; a=np.empty(w*h*4,np.float32); im.pixels.foreach_get(a); a=a.reshape(h,w,4)[::-1,:,:3]
l=a@np.array([.2126,.7152,.0722],np.float32)
# dark seam mask
m=l<0.12
# print long runs/segments for selected rows
for yy in [10,100,200,300,400,500,600,700,800,900,1000,1100,1200,1300,1400,1500,1600,1700,1800,1900,2000,2040]:
    row=m[min(yy,h-1)]
    inds=np.where(row)[0]
    if len(inds)==0: print(yy,'-'); continue
    runs=[]; s=inds[0]; prev=inds[0]
    for x in inds[1:]:
        if x>prev+1: runs.append((s,prev)); s=x
        prev=x
    runs.append((s,prev))
    print(yy, [r for r in runs if r[1]-r[0]>=3])
