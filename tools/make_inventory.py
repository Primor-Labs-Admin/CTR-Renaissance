#!/usr/bin/env python3
"""Gera docs/INVENTARIO_MODELOS.json a partir do manifesto do Drive e do estado real das pastas."""
import json, os, hashlib, struct, datetime
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
A = os.path.join(ROOT, "assets_hd")
MAP = {  # arquivo do Drive -> (id local, tipo, piloto)
 "Crash_HD_MASTER.glb": ("crash", "piloto", "Crash"), "Cortex_HD_MASTER.glb": ("cortex", "piloto", "Cortex"),
 "Tiny_Tiger_HD_MASTER.glb": ("tiny", "piloto", "Tiny Tiger"), "Coco_HD_MASTER.glb": ("coco", "piloto", "Coco"),
 "NGin_HD_MASTER.glb": ("ngin", "piloto", "N. Gin"), "Dingodile_HD_MASTER.glb": ("dingo", "piloto", "Dingodile"),
 "Polar_HD_MASTER.glb": ("polar", "piloto", "Polar"), "Pura_HD_MASTER.glb": ("pura", "piloto", "Pura"),
 "Crash_Kart_HD_MASTER.glb": ("kart01", "kart", "Crash"), "Cortex_Kart_HD_MASTER.glb": ("kart_cortex", "kart", "Cortex"),
 "Tiny_Tiger_Kart_HD_MASTER.glb": ("kart_tiny", "kart", "Tiny Tiger"), "Coco_Kart_HD_MASTER.glb": ("kart_coco", "kart", "Coco"),
 "NGin_Kart_HD_MASTER.glb": ("kart_ngin", "kart", "N. Gin"), "Dingodile_Kart_HD_MASTER.glb": ("kart_dingo", "kart", "Dingodile"),
 "Polar_Kart_HD_MASTER.glb": ("kart_polar", "kart", "Polar"), "Pura_Kart_HD_MASTER.glb": ("kart_pura", "kart", "Pura"),
}
def glb_tris(path):
    with open(path, "rb") as f:
        f.read(12); n, _ = struct.unpack("<II", f.read(8)); j = json.loads(f.read(n))
    t = 0
    for m in j.get("meshes", []):
        for p in m["primitives"]:
            if "indices" in p: t += j["accessors"][p["indices"]]["count"] // 3
    return t
man = {}
for line in open(os.path.join(A, "inbox", "MANIFEST_SHA256_R04.txt")):
    h, n = line.split(None, 1); man[n.strip().lstrip("*")] = h
out = []
for fn, (lid, kind, who) in MAP.items():
    rt = os.path.join(A, lid, "runtime"); e = {"arquivo_drive": fn, "sha256": man.get(fn), "id": lid, "tipo": kind, "piloto": who}
    src = os.path.join(A, "inbox", fn)
    e["triangulos_master"] = glb_tris(src) if os.path.exists(src) else None
    e["pronto"] = os.path.exists(os.path.join(rt, "READY"))
    e["lods"] = {}
    for i in range(4):
        p = os.path.join(rt, f"{lid}_lod{i}.glb")
        if os.path.exists(p): e["lods"][f"lod{i}"] = glb_tris(p)
    rig = os.path.join(rt, f"{lid}_rig.json")
    if os.path.exists(rig):
        r = json.load(open(rig))
        if kind == "piloto":
            e["juntas"] = len(r.get("joints", [])); e["escala"] = r.get("character_scale_applied")
            e["kart_de_referencia"] = (r.get("kart_reference") or {}).get("source")
    e["texturas"] = sorted(os.listdir(os.path.join(A, lid, "textures"))) if os.path.isdir(os.path.join(A, lid, "textures")) else []
    e["blend"] = os.path.exists(os.path.join(ROOT, "blender", f"{lid}_prepared.blend"))
    out.append(e)
json.dump({"gerado_em": datetime.datetime.now().isoformat(timespec="seconds"), "modelos": out}, open(os.path.join(ROOT, "docs", "INVENTARIO_MODELOS.json"), "w"), indent=1, ensure_ascii=False)
for e in out: print(f"{e['id']:12s} {e['tipo']:6s} master={e['triangulos_master']} pronto={e['pronto']} lods={list(e['lods'].values())}")
