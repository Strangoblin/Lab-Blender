"""Technical topology/UV plot from audited coordinates, not an asset edit."""
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
import json, math, os

REPO=Path(__file__).resolve().parents[6]
REPORTS=(REPO/'Data/261018-PCG-Plants/reports').resolve()
OUT=Path(os.environ.get('PCGPT_RARA_REPORT_DIR',str(REPORTS/'foliage-cluster-research-20261018'))).expanduser()
OUT=(OUT if OUT.is_absolute() else REPO/OUT).resolve()
if not REPORTS.is_relative_to(REPO) or not OUT.is_relative_to(REPORTS) or OUT==REPORTS:
    raise ValueError('PCGPT_RARA_REPORT_DIR must be below Data/261018-PCG-Plants/reports')
PNG=Path(os.environ.get('PCGPT_RARA_PNG_PATH','rara-component-topology.png')).expanduser()
PNG=(PNG if PNG.is_absolute() else OUT/PNG).resolve()
if not PNG.is_relative_to(REPORTS) or PNG.suffix.lower()!='.png':
    raise ValueError('PCGPT_RARA_PNG_PATH must name a .png below the repository report directory')
if PNG.exists() or PNG.is_symlink():
    raise FileExistsError(f'Refusing to replace existing PNG: {PNG}')
if not PNG.parent.is_dir():
    raise FileNotFoundError(f'Create the new PNG parent directory explicitly first: {PNG.parent}')
data=json.loads((OUT/'rara-tree-geometry.json').read_text(encoding='utf-8'))
targets=[('蒙德树01',7,4),('蒙德树01',12,10),('归离原A银杏树叶',4,2),('枫丹松树01.001',12,12),('枫丹松树01.001',8,8),('mesh_45.001',8,6),('沉玉谷树 l1面片',5,4),('沉玉谷树 l4面片',5,4)]
font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',19)
small=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',16)
im=Image.new('RGB',(1600,1100),'#f6f6f2')
draw=ImageDraw.Draw(im)
draw.text((20,10),'RARA 原文件连通部件拓扑：左为正交三视图，右为源 UV（色块区分三角面）',fill='#202625',font=font)
colors=['#9bc9b1','#a6c8e4','#e2c493','#d5b2c9','#b8b2d9','#d9d6a3','#a8d1ce','#c2d3a4']

def project(point,view):
    x,y,z=point
    if view==0:return (x,y,z)
    if view==1:return (x,z,-y)
    return (y,z,x)

def panel(points,faces,box,view):
    proj=[project(p,view) for p in points]
    xmin,xmax=min(v[0] for v in proj),max(v[0] for v in proj)
    ymin,ymax=min(v[1] for v in proj),max(v[1] for v in proj)
    x0,y0,x1,y1=box
    fac=min((x1-x0-12)/(xmax-xmin or 1),(y1-y0-12)/(ymax-ymin or 1))
    cx,cy=(xmin+xmax)/2,(ymin+ymax)/2
    xy=[((x0+x1)/2+(p[0]-cx)*fac,(y0+y1)/2-(p[1]-cy)*fac) for p in proj]
    for i,face in sorted(enumerate(faces),key=lambda t:sum(proj[v][2] for v in t[1])/len(t[1])):
        draw.polygon([xy[v] for v in face],fill=colors[i%len(colors)],outline='#254a45',width=2)
    for i,p in enumerate(xy):
        draw.ellipse((p[0]-3,p[1]-3,p[0]+3,p[1]+3),fill='#142b29')
        draw.text((p[0]+2,p[1]+1),str(i),font=small,fill='#142b29')

for idx,(name,nv,nf) in enumerate(targets):
    x=(idx%2)*800;y=52+(idx//2)*260
    rep=next(r for r in data['meshes'][name]['representatives'] if len(r['vertices'])==nv and len(r['faces'])==nf)
    draw.rounded_rectangle((x+10,y,x+790,y+250),radius=8,fill='white',outline='#c9d0cb')
    draw.text((x+22,y+9),f'{name}  /  {nv} 顶点 · {nf} 三角面',font=font,fill='#203a31')
    for v,label in enumerate(['XY','XZ','YZ']):
        draw.text((x+25+v*178,y+40),label,font=small,fill='#53645b')
        panel(rep['vertices'],rep['faces'],(x+20+v*178,y+64,x+190+v*178,y+235),v)
    flat=[uv for face in rep['uv_faces'] for uv in face]
    if flat:
        lo=[min(p[i] for p in flat) for i in (0,1)];hi=[max(p[i] for p in flat) for i in (0,1)]
        dx,dy=hi[0]-lo[0],hi[1]-lo[1]
        fac=min(180/(dx or 1),170/(dy or 1))
        draw.text((x+580,y+40),'UV 局部',font=small,fill='#53645b')
        for i,face in enumerate(rep['uv_faces']):
            uv=[(x+670+(u-(lo[0]+hi[0])/2)*fac,y+150-(v-(lo[1]+hi[1])/2)*fac) for u,v in face]
            draw.polygon(uv,fill=colors[i%len(colors)],outline='#254a45',width=2)
with PNG.open('xb') as output:
    im.save(output,format='PNG')
print(PNG)
