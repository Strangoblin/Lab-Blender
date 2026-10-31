"""Acquire reference archives for local inspection; never launch their scripts.

External files remain in Data/261006-PCG/sources and are not imported
into the authored prototype file by this tool. License/source facts are recorded
separately from measured geometry quality.
"""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path,PurePosixPath
import urllib.request
import zipfile

ROOT=next(p for p in Path(__file__).resolve().parents if (p/"AGENTS.md").is_file())
BASE=ROOT/"Data/261006-PCG/sources"
ALLOWED={".blend",".obj",".mtl",".glb",".gltf",".bin",".png",".jpg",".jpeg",".webp",".txt",".md"}

def acquire(url,name,page,license_note,limit_mb=100):
    if not name.replace("_","").replace("-","").isalnum():raise ValueError("Use an isolated simple asset name")
    dest=BASE/name
    if dest.exists():raise FileExistsError(f"Refusing to replace prior acquisition {dest}")
    request=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 (architecture reference inspection)"})
    with urllib.request.urlopen(request,timeout=45) as response:
        raw=response.read(limit_mb*1024*1024+1)
        metadata={"requested_url":url,"final_url":response.url,"content_type":response.headers.get("Content-Type"),"source_page":page,
                  "license_note":license_note,"retrieved_at_utc":datetime.now(timezone.utc).isoformat(),
                  "bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"classification":"inspection_only"}
    if len(raw)>limit_mb*1024*1024:raise ValueError("Reference exceeds configured byte limit")
    if not raw.startswith(b"PK"):raise ValueError("Server did not return a ZIP archive")
    dest.mkdir(parents=True)
    archive=dest/"source.zip";archive.write_bytes(raw)
    with zipfile.ZipFile(archive) as z:
        metadata["archive_entries"]=[{"name":i.filename,"bytes":i.file_size} for i in z.infolist()]
        expanded=sum(i.file_size for i in z.infolist())
        if expanded>limit_mb*10*1024*1024:raise ValueError("Expanded archive exceeds limit")
        extracted=[]
        for info in z.infolist():
            if info.is_dir():continue
            rel=PurePosixPath(info.filename.replace("\\","/"))
            if rel.is_absolute() or ".." in rel.parts or any(":" in p for p in rel.parts):raise ValueError("Archive has escaping path")
            if rel.suffix.lower() not in ALLOWED:continue
            target=(dest/"extracted"/Path(*rel.parts)).resolve()
            if not target.is_relative_to(dest.resolve()):raise ValueError("Escaping extraction target")
            target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(z.read(info))
            extracted.append(str(target.relative_to(ROOT)))
        metadata["extracted_files"]=extracted
    (dest/"acquisition.json").write_text(json.dumps(metadata,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"asset":name,"bytes":len(raw),"extracted":len(extracted),"metadata":str(dest/"acquisition.json")}))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--url",required=True);p.add_argument("--name",required=True);p.add_argument("--page",required=True)
    p.add_argument("--license-note",required=True);p.add_argument("--limit-mb",type=int,default=100)
    a=p.parse_args();acquire(a.url,a.name,a.page,a.license_note,a.limit_mb)

if __name__=="__main__":main()
