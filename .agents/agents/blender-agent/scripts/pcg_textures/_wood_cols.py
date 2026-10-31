import bpy, numpy as np
from pathlib import Path
p=Path(r'C:\Programs\Adobe\SDS\WoodSquareFloor\WoodSquareFloor_basecolor.png')
im=bpy.data.images.load(str(p),check_existing=False); im.colorspace_settings.name='sRGB'
w,h=im.size; a=np.empty(w*h*4,np.float32); im.pixels.foreach_get(a); a=a.reshape(h,w,4)[::-1,:,:3]
l=a@np.array([.2126,.7152,.0722],np.float32); m=l<0.18
for xx in [5,100,250,400,550,700,800,950,1100,1250,1400,1550,1700,1900,2040]:
    col=m[:,min(xx,w-1)]; inds=np.where(col)[0]
    if len(inds)==0: print(xx,'-'); continue
    runs=[]; s=inds[0]; prev=inds[0]
    for y in inds[1:]:
        if y>prev+1: runs.append((s,prev)); s=y
        prev=y
    runs.append((s,prev))
    print(xx,[r for r in runs if r[1]-r[0]>=4])
