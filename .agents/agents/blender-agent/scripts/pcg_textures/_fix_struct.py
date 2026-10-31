from pathlib import Path
p=Path(r'C:\Programs\Blender\Blender Project\Lab-B\Data\261018-PCG-Textures\SDS-Procedural-v2\reports\structure_metrics.py')
s=p.read_text()
s=s.replace("def asc(a,w=120,h=54):\n    l=gray(a);","def asc(a,w=120,h=54):\n    l=gray(a) if a.ndim==3 else a;")
s=s.replace("print('ASCII SIGMA1 PROC'); print(asc(blur(p,1.2),100,30)); print('ASCII SIGMA1 REF'); print(asc(blur(r,1.2),100,30))","print('ASCII SIGMA1 PROC'); print(asc(blur(gray(p),1.2),100,30)); print('ASCII SIGMA1 REF'); print(asc(blur(gray(r),1.2),100,30))")
p.write_text(s)
