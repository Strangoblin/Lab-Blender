import bpy, numpy as np, json
from pathlib import Path
SDS=Path(r"C:\Programs\Adobe\SDS")
OUT=Path(r"C:\Programs\Blender\Blender Project\Lab-B\Data\261018-PCG-Textures\SDS-Restoration-v1\reports")
files={
 "BlueBrick":SDS/"BlueBrick"/"BlueBrick_basecolor.png",
 "WoodSquareFloor":SDS/"WoodSquareFloor"/"WoodSquareFloor_basecolor.png",
 "BlanksInRow_A":SDS/"BlanksInRow"/"BlanksInRow_basecolor.png",
 "BlanksInRow_B":SDS/"BlanksInRow"/"BlanksInRow_basecolor2.png",
 "Fur":SDS/"Fur"/"Fur_basecolor.png",
 "Bird_Blue":SDS/"Bird"/"Blue"/"Blue_basecolor.png",
 "Bird_Orange":SDS/"Bird"/"Orange"/"Orange_basecolor.png",
 "Bird_White":SDS/"Bird"/"White"/"White_basecolor.png",
}
res={}
chars=" .:-=+*#%@"
for name,path in files.items():
    img=bpy.data.images.load(str(path))
    w,h=img.size
    v=np.empty(len(img.pixels),dtype=np.float32); img.pixels.foreach_get(v)
    a=v.reshape((h,w,4))[...,:3]
    # downsample for ascii
    rows,cols=18,44
    small=a[::max(1,h//rows),::max(1,w//cols)]
    lum=0.2126*small[...,0]+0.7152*small[...,1]+0.0722*small[...,2]
    lum=(lum-lum.min())/(lum.max()-lum.min()+1e-6)
    art="\n".join("".join(chars[min(len(chars)-1,int(x*len(chars)))] for x in row) for row in lum[::-1])
    flat=a[::16,::16].reshape(-1,3)
    idx=np.linspace(0,len(flat)-1,5).astype(int)
    res[name]={"size":[w,h],"mean":[float(a[...,i].mean()) for i in range(3)],
               "std":[float(a[...,i].std()) for i in range(3)],
               "p05":[float(np.percentile(a[...,i],5)) for i in range(3)],
               "p95":[float(np.percentile(a[...,i],95)) for i in range(3)]}
    print(f"\n=== {name} {w}x{h} mean={['%.3f'%x for x in res[name]['mean']]} std={['%.3f'%x for x in res[name]['std']]}")
    print(art)
    bpy.data.images.remove(img)
(OUT/"basecolor_stats.json").write_text(json.dumps(res,indent=2),encoding="utf-8")