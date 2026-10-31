from pathlib import Path
root=Path(r'C:\Programs\Blender\Blender Project\Lab-B\.agents\agents\blender-agent\scripts\pcg_textures')
target=root/'build_sds_procedural_v2.py'
snippet=(root/'_new_builders.py').read_text(encoding='utf-8')
def section(text,start,end=None):
    i=text.index(start)
    j=text.index(end,i) if end else len(text)
    return text[i:j].rstrip()+"\n\n\n"
new={}
for name,next_name in [('wood','blanks'),('blanks','fur'),('fur','feather')]:
    new[name]=section(snippet,f'def build_{name}():',f'def build_{next_name}():')
new['feather']=section(snippet,'def build_feather():',None)
s=target.read_text(encoding='utf-8')
replacements=[]
for name in ['wood','blanks','fur','feather']:
    start=f'def build_{name}():'
    if name=='feather': end='\n\nMATERIALS = ['
    elif name=='wood': end='def build_blanks():'
    elif name=='blanks': end='def build_fur():'
    else: end='def build_feather():'
    i=s.index(start); j=s.index(end,i)
    s=s[:i]+new[name]+s[j:]
target.write_text(s,encoding='utf-8')
print('spliced',target, len(s))
