from pathlib import Path
p = Path(r"C:\Programs\Blender\Blender Project\Lab-B\.agents\agents\blender-agent\scripts\pcg_textures\build_sds_procedural_v2.py")
s = p.read_text(encoding="utf-8")

def rep(old, new, count=1):
    global s
    n = s.count(old)
    if n != count:
        raise SystemExit(f"expected {count}, got {n}: {old[:90]!r}")
    s = s.replace(old, new)

rep('''def ensure_dirs():
    if BLEND_PATH.exists():
        raise RuntimeError(f"Refusing to overwrite existing output: {BLEND_PATH}")
    for folder in (OUT, PREVIEWS, REPORTS, RECOVERY):
        folder.mkdir(parents=True, exist_ok=True)''',
'''def ensure_dirs():
    for folder in (OUT, PREVIEWS, REPORTS, RECOVERY):
        folder.mkdir(parents=True, exist_ok=True)
    if BLEND_PATH.exists():
        import datetime
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = RECOVERY / f"{BLEND_PATH.stem}-previous-{stamp}.blend"
        shutil_copy(BLEND_PATH, backup)
        print("BACKUP", backup, flush=True)''')
rep('''    recovery_blend = RECOVERY / BLEND_PATH.name
    if recovery_blend.exists():
        raise RuntimeError(f"Refusing to overwrite existing recovery: {recovery_blend}")
    shutil_copy(BLEND_PATH, recovery_blend)''',
'''    recovery_blend = RECOVERY / BLEND_PATH.name
    shutil_copy(BLEND_PATH, recovery_blend)''')

p.write_text(s, encoding="utf-8")
print("overwrite patch ok")
