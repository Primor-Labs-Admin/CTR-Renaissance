# CTR Renaissance - converts the user's environment GLBs (assets_hd/inbox/ENV_*.glb)
# into scenery props: decimated mesh with the origin at the base centre, plus the
# textures in the layout Ren_Hd_LoadTextureSet expects.
#
#   blender -b -P tools/cenario/converter_props.py -- <in.glb> <name> <out_dir> <tris>
#
# out: <out_dir>/<name>.glb and <out_dir>/<name>/textures/<name>_{basecolor,normal,orm}.{jpg,png}
import bpy, sys, os

argv = sys.argv[sys.argv.index("--") + 1:]
src, name, out_dir, target = argv[0], argv[1], argv[2], int(argv[3])

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
bpy.ops.object.select_all(action="DESELECT")
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
if len(meshes) > 1:
    bpy.ops.object.join()
obj = bpy.context.view_layer.objects.active
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
if tris > target:
    mod = obj.modifiers.new("dec", "DECIMATE")
    mod.ratio = target / tris
    mod.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=mod.name)

# origin: base centre (Blender Z up)
xs = [v.co.x for v in obj.data.vertices]
ys = [v.co.y for v in obj.data.vertices]
zs = [v.co.z for v in obj.data.vertices]
cx, cy, cz = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, min(zs)
for v in obj.data.vertices:
    v.co.x -= cx
    v.co.y -= cy
    v.co.z -= cz
for p in obj.data.polygons:
    p.use_smooth = True

# textures
tex_dir = os.path.join(out_dir, name, "textures")
os.makedirs(tex_dir, exist_ok=True)
mat = obj.active_material
roles = {}
if mat and mat.use_nodes:
    for node in mat.node_tree.nodes:
        if node.type != "BSDF_PRINCIPLED":
            continue
        def upstream_image(sock):
            stack = [l.from_node for l in sock.links]
            while stack:
                n = stack.pop()
                if n.type == "TEX_IMAGE" and n.image:
                    return n.image
                for i in n.inputs:
                    stack.extend(l.from_node for l in i.links)
            return None
        for role, sock in (("basecolor", "Base Color"), ("normal", "Normal"), ("orm", "Roughness")):
            img = upstream_image(node.inputs[sock])
            if img:
                roles[role] = img
for role, img in roles.items():
    ext = "png" if role == "normal" else "jpg"
    path = os.path.join(tex_dir, "%s_%s.%s" % (name, role, ext))
    im = img.copy()
    if max(im.size) > 2048:
        im.scale(2048, 2048)
    im.filepath_raw = path
    im.file_format = "PNG" if ext == "png" else "JPEG"
    im.save()
    print("texture", role, path)

bpy.ops.object.select_all(action="DESELECT")
obj.select_set(True)
bpy.ops.export_scene.gltf(filepath=os.path.join(out_dir, name + ".glb"), use_selection=True, export_format="GLB",
                          export_image_format="NONE", export_materials="PLACEHOLDER", export_tangents=True,
                          export_yup=True)
print("prop", name, "tris", sum(len(p.vertices) - 2 for p in obj.data.polygons),
      "size", max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))
