# Uso: blender -b --factory-startup --python inspect_thumb.py -- <modelo.glb> <saida_prefixo>
import bpy, sys, math, json, bmesh
from mathutils import Vector
src, out = sys.argv[sys.argv.index("--")+1:][:2]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
info = {"file": src, "objects": []}
mn = Vector((1e9,)*3); mx = Vector((-1e9,)*3)
for o in bpy.context.scene.objects:
    d = {"name": o.name, "type": o.type}
    if o.type == "MESH":
        me = o.data
        me.calc_loop_triangles()
        d.update(verts=len(me.vertices), tris=len(me.loop_triangles), uv=[u.name for u in me.uv_layers],
                 mats=[m.name if m else None for m in me.materials], colors=[c.name for c in me.color_attributes])
        bm = bmesh.new(); bm.from_mesh(me)
        # ilhas
        seen=set(); islands=[]
        for v in bm.verts:
            if v.index in seen: continue
            st=[v]; seen.add(v.index); n=0
            while st:
                x=st.pop(); n+=1
                for e in x.link_edges:
                    y=e.other_vert(x)
                    if y.index not in seen: seen.add(y.index); st.append(y)
            islands.append(n)
        islands.sort(reverse=True)
        d["islands"]=len(islands); d["islands_top"]=islands[:25]
        d["degenerate_faces"]=sum(1 for f in bm.faces if f.calc_area()<1e-12)
        d["non_manifold_edges"]=sum(1 for e in bm.edges if not e.is_manifold)
        d["boundary_edges"]=sum(1 for e in bm.edges if e.is_boundary)
        bm.free()
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            mn = Vector(map(min, mn, w)); mx = Vector(map(max, mx, w))
    info["objects"].append(d)
info["bbox_min"]=list(mn); info["bbox_max"]=list(mx); info["size"]=list(mx-mn)
info["images"]=[(i.name, i.size[0], i.size[1]) for i in bpy.data.images]
info["materials"]={}
for m in bpy.data.materials:
    if m.use_nodes:
        info["materials"][m.name]=[(n.type, getattr(getattr(n,'image',None),'name',None)) for n in m.node_tree.nodes]
        b=[n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED']
        if b:
            info["materials"][m.name+"/pbr"]={i.name:(i.is_linked, (list(i.default_value) if hasattr(i.default_value,'__len__') else i.default_value)) for i in b[0].inputs if i.name in("Base Color","Metallic","Roughness","Normal","Alpha")}
info["armatures"]=len(bpy.data.armatures); info["actions"]=len(bpy.data.actions)
json.dump(info, open(out+".json","w"), indent=1, default=str)
# render
c = (mn+mx)/2; r = (mx-mn).length/2
sc = bpy.context.scene
sc.render.engine = 'BLENDER_WORKBENCH'
sc.display.shading.light='STUDIO'; sc.display.shading.color_type='TEXTURE'
sc.render.resolution_x=640; sc.render.resolution_y=640
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera=cam
cam.data.type='ORTHO'; cam.data.ortho_scale=r*2.1; cam.data.clip_end=r*20
views={"front":(0,-1,0),"back":(0,1,0),"left":(-1,0,0),"right":(1,0,0),"top":(0,0,1),"persp":(1,-1,0.6)}
for k,d in views.items():
    d=Vector(d).normalized(); cam.location=c+d*r*5
    cam.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler()
    sc.render.filepath=f"{out}_{k}.png"; bpy.ops.render.render(write_still=True)
