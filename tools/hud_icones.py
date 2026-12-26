# Desenhos do HUD (feitos por nos): blender -b -P tools/hud_icones.py -- <saida> [nomes...]
# Se existir <Nome>_HD_MASTER.glb do usuario (pasta em $GLBS), o icone sai dele; senao sai do modelo simples daqui.
import bpy, sys, os, math
from mathutils import Vector
A = sys.argv[sys.argv.index('--') + 1:]; OUT = A[0]; so = set(A[1:]); GLBS = os.environ.get('GLBS', '')
os.makedirs(OUT, exist_ok=True)
C = bpy.context
def limpa():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = C.scene; s.render.engine = 'CYCLES'; s.cycles.samples = 48; s.cycles.use_denoising = True
    s.render.film_transparent = True; s.render.resolution_x = s.render.resolution_y = 320
    s.view_settings.view_transform = 'Standard'; s.view_settings.look = 'None'
    w = bpy.data.worlds.new('w'); s.world = w; w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (0.75, 0.86, 1, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 0.65
    for p, e, t, c in (((-4, -5, 6), 520, 3, (1, .95, .85)), ((5, -3, 1), 170, 3, (.7, .85, 1)), ((2, 5, 4), 420, 2, (1, 1, 1))):
        l = bpy.data.lights.new('l', 'AREA'); l.energy = e; l.size = t; l.color = c; o = bpy.data.objects.new('l', l); C.collection.objects.link(o); o.location = p
        o.rotation_euler = (-Vector(p)).to_track_quat('-Z', 'Y').to_euler()
def mat(cor, r=.35, m=0, e=0, a=1, t=0):
    k = bpy.data.materials.new('m'); k.use_nodes = True; b = k.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*cor, 1); b.inputs['Roughness'].default_value = r; b.inputs['Metallic'].default_value = m
    b.inputs['Alpha'].default_value = a
    if t: b.inputs['Transmission Weight'].default_value = t
    if 'Coat Weight' in b.inputs and not m: b.inputs['Coat Weight'].default_value = .4
    if e: b.inputs['Emission Color'].default_value = (*cor, 1); b.inputs['Emission Strength'].default_value = e
    return k
def fim(o, m, liso=True, bev=0):
    o.data.materials.clear(); o.data.materials.append(m)
    if bev:
        d = o.modifiers.new('b', 'BEVEL'); d.width = bev; d.segments = 3
    if liso and hasattr(o.data, 'polygons'):
        for p in o.data.polygons: p.use_smooth = not bev
    return o
def esf(p, r, m, s=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=32, radius=r, location=p); o = C.object; o.scale = s; return fim(o, m)
def cil(p, r, h, m, rot=(0, 0, 0), r2=None, bev=.03, v=48):
    bpy.ops.mesh.primitive_cone_add(vertices=v, radius1=r, radius2=r if r2 is None else r2, depth=h, location=p, rotation=rot); return fim(C.object, m, bev=bev)
def cubo(p, s, m, rot=(0, 0, 0), bev=.05):
    bpy.ops.mesh.primitive_cube_add(size=1, location=p, rotation=rot); o = C.object; o.scale = s; bpy.ops.object.transform_apply(location=False, rotation=False); return fim(o, m, bev=bev)
def toro(p, R, r, m, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=64, minor_segments=16, location=p, rotation=rot); return fim(C.object, m)
def texto(t, p, s, m, rot=(math.pi / 2, 0, 0), ex=.05):
    c = bpy.data.curves.new('t', 'FONT'); c.body = t; c.size = s; c.extrude = ex; c.bevel_depth = .015; c.align_x = 'CENTER'; c.align_y = 'CENTER'; c.offset = .02
    o = bpy.data.objects.new('t', c); C.collection.objects.link(o); o.location = p; o.rotation_euler = rot; c.materials.append(m); return o
def degrade(cores, eixo=2, r=.35, e=0):
    k = mat((1, 1, 1), r, e=e); n = k.node_tree; g = n.nodes.new('ShaderNodeTexCoord'); x = n.nodes.new('ShaderNodeSeparateXYZ'); f = n.nodes.new('ShaderNodeValToRGB')
    n.links.new(g.outputs['Generated'], x.inputs[0]); n.links.new(x.outputs[eixo], f.inputs[0]); b = n.nodes['Principled BSDF']; n.links.new(f.outputs[0], b.inputs['Base Color'])
    if e: n.links.new(f.outputs[0], b.inputs['Emission Color'])
    while len(f.color_ramp.elements) < len(cores): f.color_ramp.elements.new(.5)
    for q, (pos, c) in zip(f.color_ramp.elements, cores): q.position = pos; q.color = (*c, 1)
    return k
def raiz(giro=(0, 0, 0), esc=1, pos=(0, 0, 0)):
    e = bpy.data.objects.new('r', None); C.collection.objects.link(e)
    for o in list(C.scene.objects):
        if o != e and o.type in ('MESH', 'FONT', 'CURVE') and o.parent is None: o.parent = e
    e.rotation_euler = giro; e.scale = (esc,) * 3; e.location = pos; return e
Rm, Y, P, B, V = (.8, .02, .015), (1, .55, .02), (.012, .014, .02), (.95, .95, .95), (.05, .6, .04)
def metal(c=(.75, .78, .82), r=.22): return mat(c, r, 1)
def chama(p, r, h, rot=(0, 0, 0)):
    for k, c, e in ((1, (1, .12, .01), 2), (.68, (1, .5, .02), 4), (.4, (1, .9, .45), 7)):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=24, radius=1, location=p, rotation=rot); o = C.object
        for v in o.data.vertices:
            if v.co.z > 0: f = 1 - v.co.z ** 1.2; v.co.x *= f; v.co.y *= f; v.co.z *= h / r
        o.scale = (r * k,) * 3; o.location = Vector(p) + Vector((0, -.03 * (1 - k) * 10, 0)); fim(o, mat(c, .6, e=e))
def wumpa():
    m = degrade(((0, (.9, .1, .01)), (.35, (1, .3, .01)), (.62, (1, .62, .02)), (.9, (.45, .75, .03))), r=.25); esf((0, 0, 0), 1, m, (.86, .86, 1.02))
    cil((0, 0, 1.05), .07, .3, mat((.2, .1, .03)))
    for a, l in ((-.55, 1), (.5, 1.05), (2.7, .8)):
        o = esf((.42 * math.cos(a) * l * 1.2, .3 * math.sin(a) - .1, 1.12), .5, mat((.06, .42, .02), .4), (1, .42, .1)); o.rotation_euler = (.35, -.35 * math.cos(a), a)
    raiz((.1, .16, 0))
def relogio():
    cil((0, 0, 0), 1, .34, metal((.62, .72, .85)), (math.pi / 2, 0, 0), bev=.08); cil((0, -.17, 0), .8, .06, mat((.97, .98, 1), .3), (math.pi / 2, 0, 0), bev=.01)
    for i in range(12):
        a = i * math.pi / 6; cubo((.66 * math.sin(a), -.22, .66 * math.cos(a)), (.05, .03, .16 if i % 3 == 0 else .09), mat((.05, .12, .25)), (0, a, 0), .005)
    cubo((.17, -.25, .2), (.08, .03, .55), mat(Rm), (0, .7, 0), .01); esf((0, -.25, 0), .09, mat(Rm)); cil((0, 0, 1.16), .14, .3, metal()); cil((0, 0, 1.34), .24, .16, metal((.62, .72, .85)))
    cil((.78, 0, .82), .1, .24, metal(), (0, .75, 0)); raiz((0, 0, .25), .95, (0, 0, -.12))
def caixa(c, borda, txt, tc, s):
    cubo((0, 0, 0), (1.42,) * 3, mat(c, .5), bev=.03); m = mat(borda, .5)
    for x in (-1, 1):
        for y in (-1, 1):
            cubo((x * .68, y * .68, 0), (.24, .24, 1.6), m); cubo((x * .68, 0, y * .68), (.24, 1.6, .24), m); cubo((0, x * .68, y * .68), (1.6, .24, .24), m)
    texto(txt, (0, -.76, 0), s, mat(tc, .4, e=.3)); texto(txt, (.76, 0, 0), s, mat(tc, .4, e=.3), (math.pi / 2, 0, math.pi / 2)); raiz((.34, 0, -.5), .82)
def bomba(p=(0, 0, 0), k=1):
    p = Vector(p); esf(p, k, mat((.02, .024, .035), .16)); cil(p + Vector((.0, 0, 1.0)) * k, .3 * k, .26 * k, metal((.5, .52, .56)))
    for i in range(6): esf(p + Vector((.05 * i * .9, 0, 1.15 + .07 * i)) * k, .07 * k, mat((.55, .4, .2), .8))
    for c, r, e in (((1, .5, .02), .2, 4), ((1, .95, .6), .11, 9)): esf(p + Vector((.28, -.08, 1.62)) * k, r * k, mat(c, e=e))
def missil(p=(0, 0, 0), k=1):
    g = len(C.scene.objects); ob = set(C.scene.objects)
    cil((0, 0, 0), .42, 1.5, mat((.93, .94, .96), .25)); esf((0, 0, .75), .42, mat(Rm, .2), (1, 1, 1.75)); cil((0, 0, .5), .435, .16, mat(Rm)); cil((0, 0, -.84), .36, .22, metal((.3, .32, .36)), r2=.3)
    for i in range(4):
        a = i * math.pi / 2 + .5; cubo((.55 * math.cos(a), .55 * math.sin(a), -.6), (.5, .09, .55), mat((.03, .45, .06), .3), (0, 0, a), .03)
    chama((0, 0, -1.05), .3, .8, (math.pi, 0, 0))
    e = bpy.data.objects.new('m', None); C.collection.objects.link(e)
    for o in set(C.scene.objects) - ob - {e}: o.parent = e
    e.rotation_euler = (.25, .85, 0); e.scale = (k,) * 3; e.location = p
def pocao(c):
    esf((0, 0, -.25), .82, mat(c, .12, e=.35)); esf((0, 0, -.25), .92, mat((.85, .95, 1), .02, a=.22)); cil((0, 0, .78), .3, .62, mat((.85, .95, 1), .04, a=.45)); toro((0, 0, 1.06), .32, .07, mat((.85, .95, 1), .05))
    cil((0, 0, 1.2), .27, .34, mat((.5, .27, .1), .8), r2=.32)
    for p, r in (((-.3, -.7, -.1), .1), ((.22, -.76, -.4), .14), ((.05, -.78, .1), .07)): esf(p, r, mat(tuple(min(1, x * 1.5 + .25) for x in c), .1, e=.8))
    raiz((.1, .22, 0), .92, (0, 0, -.12))
def escudo(c, c2, nucleo=False):
    esf((0, 0, 0), 1.12, mat(c, .08, e=.28, a=.55)); esf((0, 0, 0), .98, mat(tuple(x * .45 for x in c), .3, a=.5))
    for a in (.25, 1.3, 2.35): toro((0, 0, 0), .9, .045, mat(c2, .3, e=.75), (math.pi / 2 - .35, a, .3))
    esf((-.42, -.98, .52), .2, mat((1, 1, 1), e=1), (1.3, .25, .6)).rotation_euler = (0, -.6, 0)
    if nucleo: esf((0, -.3, 0), .5, mat((.75, .96, 1), e=1.2)); esf((0, -.2, 0), .7, mat((.2, .7, 1), e=.6, a=.5))
    else:
        for i in range(5):
            a = i * 2 * math.pi / 5; cubo((.2 * math.sin(a), -.6, .2 * math.cos(a)), (.2, .12, .42), mat((1, 1, .92), .3, e=.3), (0, a, 0), .03)
def trofeu():
    o = mat((1, .55, .05), .18, 1); cil((0, 0, .45), .38, 1.0, o, r2=.85); cil((0, 0, .98), .9, .12, o); esf((0, 0, -.02), .4, o); cil((0, 0, -.4), .13, .5, o); cil((0, 0, -.75), .55, .22, o, r2=.3); cubo((0, 0, -1.0), (1.2, 1.2, .3), mat((.12, .05, .03), .3))
    for x in (-1, 1): toro((x * .82, 0, .5), .36, .08, o, (math.pi / 2, 0, 0))
    raiz((.05, 0, .25), .95, (0, 0, -.05))
def chave():
    o = mat((1, .55, .05), .18, 1); toro((0, 0, .75), .42, .15, o, (math.pi / 2, 0, 0)); cil((0, 0, -.35), .13, 1.5, o); cil((0, 0, .26), .2, .14, o)
    for z, w in ((-.95, .5), (-.65, .36)): cubo((w / 2 + .05, 0, z), (w, .2, .17), o)
    esf((0, 0, .75), .2, mat(Rm, .1)); raiz((0, .5, .3), 1)
def reliquia():
    k = mat((.05, .25, 1), .12, .35, e=.1); toro((0, 0, .62), .4, .17, k, (math.pi / 2, 0, 0))
    cil((0, 0, -.55), .32, 1.35, k, r2=.15); cil((-.45, 0, .08), .28, .85, k, (0, math.pi / 2, 0), r2=.15); cil((.45, 0, .08), .28, .85, k, (0, -math.pi / 2, 0), r2=.15); esf((0, -.12, .08), .24, mat(Rm, .08, e=.2)); raiz((.05, .12, .35), 1)
def despertador():
    cil((0, 0, 0), 1, .5, mat((.85, .5, .05), .2, 1), (math.pi / 2, 0, 0), bev=.1); cil((0, -.25, 0), .8, .06, mat((1, .97, .85), .3), (math.pi / 2, 0, 0), bev=.01)
    for i in range(12):
        a = i * math.pi / 6; cubo((.64 * math.sin(a), -.3, .64 * math.cos(a)), (.07, .03, .17 if i % 3 == 0 else .1), mat(P), (0, a, 0), .005)
    cubo((0, -.33, .22), (.09, .03, .5), mat(P), (0, 0, 0), .01); cubo((.17, -.33, -.05), (.08, .03, .4), mat(P), (0, 1.9, 0), .01); esf((0, -.33, 0), .09, mat(Rm))
    for x in (-1, 1): esf((x * .62, 0, .98), .36, mat((.85, .5, .05), .2, 1), (1, 1, .75)).rotation_euler = (0, x * .55, 0); cil((x * .6, 0, -.98), .1, .4, metal(), (0, -x * .5, 0))
    cil((0, 0, 1.12), .08, .3, metal()); raiz((0, 0, .3), .9)
def orbe():
    escudo((.03, .3, 1), (.35, .85, 1), True)
def mascara(n):
    f = os.path.join(GLBS, n + '_HD_MASTER.glb')
    bpy.ops.import_scene.gltf(filepath=f); os_ = [o for o in C.scene.objects if o.type == 'MESH']; C.view_layer.update()
    b = [o.matrix_world @ Vector(v) for o in os_ for v in o.bound_box]; lo = Vector([min(v[i] for v in b) for i in range(3)]); hi = Vector([max(v[i] for v in b) for i in range(3)]); k = 2.6 / max(hi - lo)
    e = bpy.data.objects.new('r', None); C.collection.objects.link(e)
    for o in C.scene.objects:
        if o.parent is None and o != e and o.type != 'LIGHT': o.parent = e
    e.scale = (k,) * 3; e.location = -(lo + hi) / 2 * k
def invisivel():
    k = mat((.55, .25, 1), .1, e=.5, a=.42); esf((0, 0, .25), .82, k); cil((0, 0, -.35), .82, 1.15, k, bev=0)
    for i in range(5): a = i * 1.2566 + .3; esf((.52 * math.cos(a), .52 * math.sin(a), -.95), .3, k)
    for x in (-.3, .3): esf((x, -.74, .3), .2, mat((1, 1, 1), e=1.5), (.8, .5, 1.25)); esf((x + .03, -.86, .26), .1, mat((.1, .02, .3)), (.8, .5, 1.2))
    for p in ((.95, -.3, .9), (-1, -.3, .5), (.9, -.3, -.55)): esf(p, .1, mat((1, 1, 1), e=6), (.35, .35, 1.8)); esf(p, .1, mat((1, 1, 1), e=6), (1.8, .35, .35))
def motor():
    cubo((0, 0, -.4), (1.15, .95, .8), mat((.1, .28, .75), .25, .5), bev=.08)
    for x in (-1, 1):
        cubo((x * .5, 0, .22), (.5, 1, .6), metal(), (0, x * .5, 0), .08)
        for y in (-.32, 0, .32): cil((x * .95, y - .05, .1), .11, .8, metal((.85, .8, .7)), (0, x * 1.15, 0)); 
    cil((0, 0, .62), .42, .42, mat((.85, .06, .03), .2, .3)); cil((0, 0, .88), .5, .12, metal()); cil((0, -.52, -.4), .3, .1, metal(), (math.pi / 2, 0, 0)); cil((0, -.6, -.4), .1, .1, mat(Y), (math.pi / 2, 0, 0))
    for x in (-1, 1): chama((x * 1.12, -.05, .35), .17, .55, (0, x * .3, 0))
    raiz((.25, 0, .45), .95)
def turbo():
    for x in (-.45, .45):
        cil((x, 0, -.55), .36, 1.0, metal((.8, .82, .86))); toro((x, 0, -.05), .36, .07, mat((.95, .55, .05), .2, 1)); toro((x, 0, -.75), .36, .05, metal((.3, .32, .36))); chama((x, 0, .08), .33, 1.25)
    cubo((0, 0, -.6), (.6, .3, .35), mat((.08, .2, .6), .3), bev=.05); raiz((.2, .62, 0), .98, (-.1, 0, -.1))
def caveira():
    k = mat((.96, .95, .9), .4); esf((0, 0, .2), .92, k, (1, .9, .88)); cubo((0, -.12, -.62), (.95, .9, .6), k, bev=.18)
    for x in (-.36, .36): esf((x, -.72, .12), .28, mat(P, .8), (1, .5, 1.1))
    esf((0, -.84, -.24), .12, mat(P, .8), (.8, .5, 1.2))
    for x in (-.24, 0, .24): cubo((x, -.58, -.74), (.04, .06, .34), mat(P), bev=.005)
def coracao():
    c = bpy.data.curves.new('h', 'CURVE'); c.dimensions = '2D'; c.fill_mode = 'BOTH'; c.extrude = .3; c.bevel_depth = .05; c.bevel_resolution = 6; s = c.splines.new('POLY'); n = 64; s.points.add(n - 1); s.use_cyclic_u = True
    for i in range(n):
        t = -i * 2 * math.pi / n; s.points[i].co = (.058 * 16 * math.sin(t) ** 3, .058 * (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)) + .1, 0, 1)
    o = bpy.data.objects.new('h', c); C.collection.objects.link(o); c.materials.append(mat((.9, .02, .05), .15)); o.rotation_euler = (math.pi / 2, 0, .25)
def cristal():
    k = mat((.55, .08, .95), .08, e=.35)
    for h, z in ((1.0, .1), (-.0, 0)):
        pass
    o = cil((0, 0, -.72), .02, .95, k, r2=.62, bev=0, v=6); o2 = cil((0, 0, .1), .62, .7, k, bev=0, v=6); o3 = cil((0, 0, .85), .62, .8, k, r2=.02, bev=0, v=6)
    for x in (o, o2, o3):
        for p in x.data.polygons: p.use_smooth = False
    raiz((.12, .2, .3), .98)
F = {'wumpa': wumpa, 'relogio': relogio, 'caixa_tempo': lambda: caixa((.95, .62, .02), (.8, .42, .01), '1', (.75, .03, .02), 1.3), 'caveira': caveira, 'coracao': coracao, 'cristal': cristal,
     'turbo': turbo, 'bomba': lambda: (bomba(k=.85), raiz(pos=(-.05, 0, -.3))), 'missil': lambda: missil((-.05, 0, .08), .86), 'tnt': lambda: caixa((.72, .02, .02), (.5, .01, .01), 'TNT', (1, .85, .1), .66), 'nitro': lambda: caixa((.03, .55, .05), (.02, .33, .03), 'NITRO', (1, 1, .9), .43),
     'pocao_verde': lambda: pocao((.05, .8, .05)), 'pocao_vermelha': lambda: pocao((.9, .03, .02)), 'escudo_verde': lambda: escudo((.05, .85, .1), (.6, 1, .5)), 'escudo_azul': lambda: escudo((.05, .35, 1), (.5, .85, 1)),
     'aku': lambda: mascara('AkuAku'), 'uka': lambda: mascara('UkaUka'), 'despertador': despertador, 'orbe': orbe, 'bomba3': lambda: (bomba((-.62, .4, .2), .52), bomba((.62, .4, .2), .52), bomba((0, -.5, -.55), .58)),
     'missil3': lambda: (missil((-.5, .6, .5), .55), missil((.42, 0, .02), .55), missil((-.38, -.6, -.55), .55)), 'invisivel': invisivel, 'motor': motor, 'trofeu': trofeu, 'chave': chave, 'reliquia': reliquia}
for n, f in F.items():
    if so and n not in so: continue
    limpa(); f(); cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; cam.ortho_scale = 3.0; o = bpy.data.objects.new('c', cam); C.collection.objects.link(o); o.location = (0, -10, 1.2); o.rotation_euler = (math.pi / 2 - .12, 0, 0)
    C.scene.camera = o; C.scene.render.filepath = os.path.join(OUT, n + '.png'); bpy.ops.render.render(write_still=True)
