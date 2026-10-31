import bpy, numpy as np, json
from pathlib import Path
SDS=Path(r'C:\Programs\Adobe\SDS')
OUT=Path(r'C:\Programs\Blender\Blender Project\Lab-B\Data\261018-PCG-Textures\SDS-Procedural-v1\reports\palette.json')

def load(path, resize=512):
    img=bpy.data.images.load(str(path), check_existing=False)
    img.colorspace_settings.name='Non-Color'
    w,h=img.size
    a=np.empty(w*h*4,dtype=np.float32); img.pixels.foreach_get(a)
    a=a.reshape(h,w,4)[::-1,:,:3]
    bpy.data.images.remove(img)
    f=w//resize
    if f>1: a=a.reshape(resize,f,resize,f,3).mean((1,3))
    return a

def kmeans(px,k=6,iters=25,seed=3):
    rng=np.random.default_rng(seed)
    idx=rng.choice(len(px), k, replace=False)
    c=px[idx].copy()
    for _ in range(iters):
        d=((px[:,None,:]-c[None,:,:])**2).sum(2)
        lab=d.argmin(1)
        for j in range(k):
            m=lab==j
            if m.any(): c[j]=px[m].mean(0)
    d=((px[:,None,:]-c[None,:,:])**2).sum(2); lab=d.argmin(1)
    counts=np.bincount(lab,minlength=k)
    order=np.argsort(-counts)
    return [{'srgb':[round(float(v),4) for v in c[j]],'weight':round(float(counts[j]/len(px)),4)} for j in order]

def lin(c):
    c=np.clip(np.array(c),0,1)
    return np.where(c<=0.04045,c/12.92,((c+0.055)/1.055)**2.4)

files={
 'BlueBrick':SDS/'BlueBrick/BlueBrick_basecolor.png',
 'WoodSquareFloor':SDS/'WoodSquareFloor/WoodSquareFloor_basecolor.png',
 'BlanksInRow_A':SDS/'BlanksInRow/BlanksInRow_basecolor.png',
 'BlanksInRow_B':SDS/'BlanksInRow/BlanksInRow_basecolor2.png',
 'Fur':SDS/'Fur/Fur_basecolor.png',
 'Bird_Blue':SDS/'Bird/Blue/Blue_basecolor.png',
 'Bird_Orange':SDS/'Bird/Orange/Orange_basecolor.png',
 'Bird_White':SDS/'Bird/White/White_basecolor.png',
}
res={}
for name,p in files.items():
    a=load(p,512).reshape(-1,3)
    rng=np.random.default_rng(1)
    sample=a[rng.choice(len(a), min(120000,len(a)), replace=False)]
    pal=kmeans(sample,6,25)
    for e in pal:
        e['linear']=[round(float(v),5) for v in lin(e['srgb'])]
    res[name]=pal
    print('\n',name)
    for e in pal: print(' ',e)
OUT.write_text(json.dumps(res,indent=2),encoding='utf-8')
print('WROTE',OUT)
