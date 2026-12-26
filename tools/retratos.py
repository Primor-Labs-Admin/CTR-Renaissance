# CTR Renaissance - retratos HD: renderiza a cabeça de cada personagem HD (modelo do próprio usuário) no Blender.
# Uso: blender -b -P tools/retratos.py -- <assets_hd> <saida> [personagem ...]
import bpy, sys, os, math, json
from mathutils import Vector
A = sys.argv[sys.argv.index("--") + 1:]
root, out = A[0], A[1]
# yaw (graus) da câmera, escala extra do quadro
WHO = {"crash": (28, 1.0), "cortex": (-24, 1.0), "tiny": (-26, 1.0), "coco": (24, 1.0), "ngin": (-24, 1.0), "dingo": (28, 1.0), "polar": (24, 1.0), "pura": (-20, 1.0),
       "pinstripe": (26, 1.0), "papu": (-22, 1.0), "roo": (24, 1.0), "joe": (-48, 1.35), "tropy": (-22, 1.0), "penta": (22, 1.0), "fake": (-28, 1.0), "capivara": (24, 1.0)}
for name in (A[2:] or WHO):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(root, name, "runtime", name + "_lod0.glb"))
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    mesh = max((o for o in bpy.data.objects if o.type == "MESH" and o.find_armature()), key=lambda o: len(o.data.vertices))
    arm.animation_data_clear()
    bpy.context.view_layer.update()
    # material: the runtime's own maps
    m = bpy.data.materials.new("p"); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    def img(suffix, ext, colour):
        f = os.path.join(root, name, "textures", "%s_%s.%s" % (name, suffix, ext))
        if not os.path.exists(f):
            return None
        n = nt.nodes.new("ShaderNodeTexImage"); n.image = bpy.data.images.load(f)
        n.image.colorspace_settings.name = "sRGB" if colour else "Non-Color"
        return n
    c = img("basecolor", "jpg", True); o = img("orm", "jpg", False); nn = img("normal", "png", False)
    if c: nt.links.new(c.outputs[0], b.inputs["Base Color"])
    if o:
        sp = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(o.outputs[0], sp.inputs[0]); nt.links.new(sp.outputs[1], b.inputs["Roughness"])
    if nn:
        nm = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(nn.outputs[0], nm.inputs[1]); nt.links.new(nm.outputs[0], b.inputs["Normal"])
    mesh.data.materials.clear(); mesh.data.materials.append(m)
    for ob in bpy.data.objects:
        if ob.type == "MESH" and ob is not mesh: ob.hide_render = True
    # box of what the head bones carry
    heads = {"head"} | {x.name for x in arm.data.bones["head"].children_recursive}
    gi = {g.index for g in mesh.vertex_groups if g.name in heads}
    ev = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    P = [mesh.matrix_world @ ev.vertices[v.index].co for v in mesh.data.vertices if sum(g.weight for g in v.groups if g.group in gi) > 0.5]
    lo = Vector([min(p[i] for p in P) for i in range(3)]); hi = Vector([max(p[i] for p in P) for i in range(3)])
    ctr = (lo + hi) / 2
    yaw, k = WHO[name]
    y = math.radians(yaw)
    d = Vector((math.sin(y), -math.cos(y), 0.10)).normalized()  # glTF +Z (front) = Blender -Y
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); bpy.context.collection.objects.link(cam)
    cam.data.type = "PERSP"; cam.data.lens = 85
    R = d.to_track_quat("Z", "Y"); cam.rotation_mode = "QUATERNION"; cam.rotation_quaternion = R
    q = R.inverted(); X = [(q @ (p - ctr)) for p in P]
    w = max(x.x for x in X) - min(x.x for x in X); h = max(x.y for x in X) - min(x.y for x in X)
    mid = R @ Vector(((max(x.x for x in X) + min(x.x for x in X)) / 2, (max(x.y for x in X) + min(x.y for x in X)) / 2, 0))
    size = max(w, h) * 1.06 * k
    cam.location = ctr + mid + d * (size / (36 / 85))
    cam.data.clip_start = 0.01
    def light(az, el, e, col, s):
        l = bpy.data.lights.new("l", "AREA"); l.energy = e * size * size; l.color = col; l.size = s * size
        ob = bpy.data.objects.new("l", l); bpy.context.collection.objects.link(ob)
        a = y + math.radians(az); v = Vector((math.sin(a) * math.cos(math.radians(el)), -math.cos(a) * math.cos(math.radians(el)), math.sin(math.radians(el))))
        ob.location = ctr + v * size * 3; ob.rotation_mode = "QUATERNION"; ob.rotation_quaternion = v.to_track_quat("Z", "Y")
    light(-40, 40, 215, (1, .95, .88), 1.6); light(55, 10, 60, (.75, .85, 1), 2.5); light(160, 35, 330, (1, .9, .75), 1.2)
    sc = bpy.context.scene; sc.camera = cam
    wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (.6, .65, .8, 1); wd.node_tree.nodes["Background"].inputs[1].default_value = 0.38
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 64; sc.cycles.use_denoising = True
    sc.render.film_transparent = True; sc.render.resolution_x = sc.render.resolution_y = 512
    sc.view_settings.view_transform = "Standard"
    sc.render.filepath = os.path.join(out, name + ".png"); bpy.ops.render.render(write_still=True)
