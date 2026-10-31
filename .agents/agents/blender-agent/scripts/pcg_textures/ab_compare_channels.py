import bpy, numpy as np, json
from pathlib import Path

ROOT = Path(r"C:\Programs\Blender\Blender Project\Lab-B")
OUT = ROOT / "Data" / "261018-PCG-Textures" / "SDS-Procedural-v1"
CH = OUT / "reports" / "ab_channels"
SDS = Path(r"C:\Programs\Adobe\SDS")
RES = 512

def load(path, non_color=True, resize=None, flip=True):
    img = bpy.data.images.load(str(path), check_existing=False)
    if non_color:
        img.colorspace_settings.name = 'Non-Color'
    w,h = img.size
    px = np.empty(w*h*4, dtype=np.float32)
    img.pixels.foreach_get(px)
    a = px.reshape(h,w,4)[::-1] if flip else px.reshape(h,w,4)
    a = a[...,:3].copy()
    bpy.data.images.remove(img)
    if resize and (w != resize or h != resize):
        f = w // resize
        a = a.reshape(resize,f,resize,f,3).mean(axis=(1,3))
    return a

def srgb_to_linear(c):
    c = np.clip(c,0,1)
    return np.where(c <= 0.04045, c/12.92, ((c+0.055)/1.055)**2.4)

def stats(a):
    a = a[...,0] if a.ndim==3 and a.shape[2]==1 else a
    if a.ndim==2:
        d = np.abs(np.diff(a,axis=0)).mean()+np.abs(np.diff(a,axis=1)).mean()
        return dict(mean=float(a.mean()), std=float(a.std()), p05=float(np.percentile(a,5)), p50=float(np.percentile(a,50)), p95=float(np.percentile(a,95)), grad=float(d))
    return [stats(a[...,i]) for i in range(a.shape[2])]

def peak(a):
    g = a[...,0] if a.ndim==3 else a
    g = g - g.mean()
    F = np.abs(np.fft.fftshift(np.fft.fft2(g)))**2
    cy,cx = np.array(F.shape)//2
    yy,xx = np.mgrid[-cy:F.shape[0]-cy, -cx:F.shape[1]-cx]
    r = np.sqrt((yy/F.shape[0])**2+(xx/F.shape[1])**2)
    F[r<0.01]=0
    idx = np.unravel_index(np.argmax(F), F.shape)
    return dict(fy=float((idx[0]-cy)/F.shape[0]), fx=float((idx[1]-cx)/F.shape[1]), freq=float(r[idx]), power_ratio=float(F[idx]/F.sum()))

def hist(a, bins=32):
    g = a[...,0] if a.ndim==3 else a
    h,_ = np.histogram(np.clip(g,0,1), bins=bins, range=(0,1), density=False)
    return (h/h.sum()).tolist()

def hist_dist(h1,h2):
    return float(np.abs(np.array(h1)-np.array(h2)).sum()/2)

def ascii_map(a, n=28):
    g = a[...,0] if a.ndim==3 else a
    h,w = g.shape
    fh, fw = h//n, w//n
    m = g[:n*fh,:n*fw].reshape(n,fh,n,fw).mean(axis=(1,3))
    lo,hi = np.percentile(m,2), np.percentile(m,98)
    m = np.clip((m-lo)/max(hi-lo,1e-6),0,1)
    chars = " .:-=+*#%@"
    return "\n".join("".join(chars[min(len(chars)-1,int(v*(len(chars)-1)))] for v in row) for row in m)

refs = {
 'Brick': {
   'BaseColor': (SDS/'BlueBrick/BlueBrick_basecolor.png', True, 2048),
   'Height': (SDS/'BlueBrick/BlueBrick_height.png', False, 2048),
   'Roughness': (SDS/'BlueBrick/BlueBrick_roughness.png', False, 2048),
   'Metallic': (SDS/'BlueBrick/BlueBrick_metallic.png', False, 2048),
   'AO': (SDS/'BlueBrick/BlueBrick_ambientocclusion.png', False, 2048),
   'Normal': (SDS/'BlueBrick/BlueBrick_normal.png', False, 2048),
 },
 'Wood': {
   'BaseColor': (SDS/'WoodSquareFloor/WoodSquareFloor_basecolor.png', True, 2048),
   'Height': (SDS/'WoodSquareFloor/WoodSquareFloor_height.png', False, 2048),
   'Roughness': (SDS/'WoodSquareFloor/WoodSquareFloor_roughness.png', False, 2048),
   'Metallic': (SDS/'WoodSquareFloor/WoodSquareFloor_metallic.png', False, 2048),
   'AO': (SDS/'WoodSquareFloor/WoodSquareFloor_ambientocclusion.png', False, 2048),
   'Normal': (SDS/'WoodSquareFloor/WoodSquareFloor_normal.png', False, 2048),
 },
 'Blanks': {
   'BaseColor': (SDS/'BlanksInRow/BlanksInRow_basecolor.png', True, 2048),
   'Height': (SDS/'BlanksInRow/BlanksInRow_height.png', False, 2048),
   'Roughness': (SDS/'BlanksInRow/BlanksInRow_roughness.png', False, 2048),
   'Metallic': (SDS/'BlanksInRow/BlanksInRow_metallic.png', False, 2048),
   'AO': (SDS/'BlanksInRow/BlanksInRow_ambientocclusion.png', False, 2048),
   'Normal': (SDS/'BlanksInRow/BlanksInRow_normal.png', False, 2048),
 },
 'Fur': {
   'BaseColor': (SDS/'Fur/Fur_basecolor.png', True, 1024),
   'Height': (SDS/'Fur/Fur_height.png', False, 1024),
   'Roughness': (SDS/'Fur/Fur_roughness.png', False, 1024),
   'Metallic': (SDS/'Fur/Fur_metallic.png', False, 1024),
   'AO': (SDS/'Fur/Fur_ambientocclusion.png', False, 1024),
   'Normal': (SDS/'Fur/Fur_normal.png', False, 1024),
 },
 'FeatherBlue': {
   'BaseColor': (SDS/'Bird/Blue/Blue_basecolor.png', True, 1024),
 },
 'FeatherOrange': {
   'BaseColor': (SDS/'Bird/Orange/Orange_basecolor.png', True, 1024),
 },
 'FeatherWhite': {
   'BaseColor': (SDS/'Bird/White/White_basecolor.png', True, 1024),
 },
}
genmap = {'Brick':'SDS_Gen_Brick','Wood':'SDS_Gen_WoodPlanks','Blanks':'SDS_Gen_Blanks','Fur':'SDS_Gen_Fur','FeatherBlue':'SDS_Gen_Feather','FeatherOrange':'SDS_Gen_Feather','FeatherWhite':'SDS_Gen_Feather'}

report = {}
print_maps = True
for key, chans in refs.items():
    gen = genmap[key]
    report[key] = {}
    for ch,(path,srgb,orig) in chans.items():
        r = load(path, non_color=True, resize=RES)
        if srgb:
            r = srgb_to_linear(r)
        p = load(CH/f'{gen}__{ch}.exr', non_color=True, resize=RES)
        rs, ps = stats(r), stats(p)
        entry = {'ref':rs, 'proc':ps, 'hist_dist':hist_dist(hist(r),hist(p)), 'ref_peak':peak(r), 'proc_peak':peak(p)}
        report[key][ch] = entry
        if ch in ('BaseColor','Height'):
            print(f'\n=== {key} {ch} ===')
            print('ref ', json.dumps(rs))
            print('proc', json.dumps(ps))
            print('peak ref ', json.dumps(entry['ref_peak']))
            print('peak proc', json.dumps(entry['proc_peak']))
            print('hist_dist', entry['hist_dist'])
            print('REF MAP')
            print(ascii_map(r, 26))
            print('PROC MAP')
            print(ascii_map(p, 26))

(OUT/'reports'/'ab_compare.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
print('\nWROTE', OUT/'reports'/'ab_compare.json')
