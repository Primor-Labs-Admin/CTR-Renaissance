# Luz indireta por vértice (Blender Cycles, na CPU). Uso: blender -b -P mundo_luz.py -- entrada.npz saida.npz [amostras]
# Soma o céu direto (com oclusão) e um rebote do sol; o sol direto fica com o mapa de sombra do jogo.
import bpy, sys
import numpy as np
a = sys.argv[sys.argv.index("--") + 1:]
D = np.load(a[0])
S = int(a[2]) if len(a) > 2 else 48
bpy.ops.wm.read_factory_settings(use_empty=True)
P, F, N = D["p"], D["f"], D["n"]
K = 0.01  # Blender likes metres
to = lambda v: np.stack([v[:, 0], -v[:, 2], v[:, 1]], 1)
m = bpy.data.meshes.new("m")
m.vertices.add(len(P)); m.vertices.foreach_set("co", (to(P) * K).astype(np.float32).ravel())
m.loops.add(F.size); m.loops.foreach_set("vertex_index", F.astype(np.int32).ravel())
m.polygons.add(len(F)); m.polygons.foreach_set("loop_start", np.arange(0, F.size, 3, dtype=np.int32))
m.update(); 
m.polygons.foreach_set("use_smooth", np.ones(len(F), bool))
alb = m.attributes.new("alb", "FLOAT_COLOR", "POINT")
alb.data.foreach_set("color", np.c_[np.clip(D["alb"], 0, 0.85), np.ones(len(P))].astype(np.float32).ravel())
out = m.color_attributes.new("luz", "FLOAT_COLOR", "POINT")
m.color_attributes.active_color = out
m.normals_split_custom_set_from_vertices(to(N).astype(np.float32))
o = bpy.data.objects.new("m", m); bpy.context.collection.objects.link(o)
mt = bpy.data.materials.new("x"); mt.use_nodes = True
nt = mt.node_tree
bs = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = "alb"
nt.links.new(at.outputs["Color"], bs.inputs["Base Color"]); bs.inputs["Roughness"].default_value = 1.0
m.materials.append(mt)
w = bpy.data.worlds.new("w"); bpy.context.scene.world = w; w.use_nodes = True
t = w.node_tree; bg = next(n for n in t.nodes if n.type == "BACKGROUND")
# simple sky: violet-blue above, warm at the horizon, blue sea light from below
geo = t.nodes.new("ShaderNodeTexCoord"); sep = t.nodes.new("ShaderNodeSeparateXYZ"); rm = t.nodes.new("ShaderNodeValToRGB"); mp = t.nodes.new("ShaderNodeMapRange")
mp.inputs["From Min"].default_value = -1; mp.inputs["From Max"].default_value = 1
t.links.new(geo.outputs["Generated"], sep.inputs[0]); t.links.new(sep.outputs["Z"], mp.inputs["Value"]); t.links.new(mp.outputs[0], rm.inputs[0]); t.links.new(rm.outputs[0], bg.inputs[0])
e = rm.color_ramp.elements
e[0].position, e[0].color = 0.0, (0.10, 0.20, 0.30, 1)
e[1].position, e[1].color = 1.0, (0.42, 0.56, 1.05, 1)
for p, c in ((0.49, (0.22, 0.26, 0.36, 1)), (0.51, (0.95, 0.70, 0.62, 1)), (0.62, (0.66, 0.60, 0.92, 1))):
    x = e.new(p); x.color = c
sc = bpy.context.scene
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = S; sc.cycles.max_bounces = 3; sc.cycles.use_denoising = False
sc.render.threads_mode = "FIXED"; sc.render.threads = 8
bpy.context.view_layer.objects.active = o; o.select_set(True)
sc.render.bake.target = "VERTEX_COLORS"


def bake(pf):
    bpy.ops.object.bake(type="DIFFUSE", pass_filter=pf, target="VERTEX_COLORS")
    r = np.zeros(len(P) * 4, np.float32); m.color_attributes["luz"].data.foreach_get("color", r)
    return r.reshape(-1, 4)[:, :3].copy()


sky = bake({"DIRECT"})
l = bpy.data.lights.new("s", "SUN"); l.energy = 4.6 * 0.75; l.color = (1.0, 0.78, 0.52); l.angle = 0.03
so = bpy.data.objects.new("s", l); bpy.context.collection.objects.link(so)
from mathutils import Vector
s = D["sun"]; so.rotation_euler = Vector((-s[0], s[2], -s[1])).to_track_quat("-Z", "Y").to_euler()
bounce = bake({"INDIRECT"})
g = sky + bounce
# average over the neighbours: Monte Carlo grain out, contact shadows stay
key = np.round(P / 0.5).astype(np.int64)
_, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.reshape(-1)
E = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1); E = np.unique(E, axis=0)
for _ in range(3):
    acc, c = g * 2.0, np.full(len(P), 2.0)
    for j in range(3):
        acc[:, j] += np.bincount(E[:, 0], g[E[:, 1], j], len(P)) + np.bincount(E[:, 1], g[E[:, 0], j], len(P))
    c += np.bincount(E.reshape(-1), minlength=len(P)); g = acc / c[:, None]
ref = np.percentile(sky.max(1), 90)
ao = np.clip(sky.max(1) / max(ref, 1e-3), 0, 1) ** 0.5
print("luz: céu %.3f rebote %.3f p95 %.3f" % (sky.mean(), bounce.mean(), np.percentile(g, 95)))
np.savez(a[1], gi=np.concatenate([np.sqrt(np.clip(g, 0, 2) / 2), ao[:, None]], 1).astype(np.float32))
