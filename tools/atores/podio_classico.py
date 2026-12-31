#!/usr/bin/env python3
"""Reconstrói o pódio clássico de 3 pedestais octogonais com acabamento PBR moderno.

Preserva fielmente a silhueta, posições, alturas e cores icônicas do pódio original
de CTR (1º Ouro, 2º Prata, 3º Bronze, topos de veludo verde-esmeralda, numerais 1/2/3
na face frontal, sem paredes nem arquibancadas fechando o hub), enriquecido com:
  - Colunas octogonais chanfradas com pilastras nos cantos e painéis rebaixados;
  - Rodapé arquitetônico escalonado em grafite acetinado com rebites hexagonais;
  - Frisos intermediários e coroas superiores biseladas em metal polido;
  - Almofada superior em veludo verde-esmeralda com friso metálico embutido;
  - Numerais 3D esculpidos e chanfrados em alto-relevo sobre placas frontais rebitadas;
  - Refletores de piso discretos nos cantos frontais;
  - Conjunto PBR 2K completo (basecolor, normal, orm, fx com sheen/clearcoat).

Uso: python3 tools/atores/podio_classico.py <podium.txt do REN_CAGEDUMP>
"""
from math import cos, sin, pi
from pathlib import Path
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gaiola

ROOT = Path(__file__).resolve().parents[2]
ATORES = ROOT / 'assets_hd/atores'
TEX_DIR = ROOT / 'assets_hd/podium_classico/textures'
TEX_SIZE = 2048

# Atlas 4x2 (8 tiles de 512x512 com margem interna para mipmaps limpos):
# 0: Ouro escovado       1: Prata/Cromo escovado   2: Bronze escovado       3: Veludo esmeralda
# 4: Grafite acetinado   5: Ouro polido (frisos)   6: Prata/Bronze escuro   7: Lente luz quente
TILES = {
    'gold':      (0, 0),
    'silver':    (1, 0),
    'bronze':    (2, 0),
    'velvet':    (3, 0),
    'gunmetal':  (0, 1),
    'gold_hi':   (1, 1),
    'dark_trim': (2, 1),
    'emissive':  (3, 1),
}


def tile_uv(name, u, v):
    tx, ty = TILES[name]
    pad = 0.04
    uu = (tx + pad + np.clip(u, 0.0, 1.0) * (1.0 - 2.0 * pad)) / 4.0
    vv = (ty + pad + np.clip(v, 0.0, 1.0) * (1.0 - 2.0 * pad)) / 2.0
    return uu, vv


def make_pbr_textures():
    """Gera texturas PBR 2048x2048 (basecolor, normal, orm, fx) com grão metálico e veludo."""
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(42)
    W, H = TEX_SIZE, TEX_SIZE
    tw, th = W // 4, H // 2

    base = np.zeros((H, W, 3), dtype=np.float32)
    nrm = np.zeros((H, W, 3), dtype=np.float32)
    nrm[..., 2] = 1.0
    orm = np.zeros((H, W, 3), dtype=np.float32)  # R=AO, G=Roughness, B=Metallic
    fx = np.zeros((H, W, 3), dtype=np.float32)   # R=sheen, G=clearcoat, B=0

    def brushed_metal(rgb, rough_base, metal_val, clearcoat=0.35, streak_amp=0.06, ao_grad=True):
        # Anisotropic horizontal brushed grain + subtle vertical AO/patina gradient
        row_noise = rng.normal(0.0, 1.0, (th, 1)).astype(np.float32)
        fine = rng.normal(0.0, 1.0, (th, tw)).astype(np.float32)
        # Box blur horizontally for brushed streaks
        k = 21
        cs = np.cumsum(np.pad(fine, ((0, 0), (k, 0)), mode='wrap'), axis=1)
        streaks = (cs[:, k:] - cs[:, :-k]) / np.sqrt(k)
        grain = 0.55 * streaks + 0.45 * row_noise
        grain = np.clip(grain, -2.5, 2.5) / 2.5

        y = np.linspace(0.0, 1.0, th, dtype=np.float32)[:, None]
        x = np.linspace(0.0, 1.0, tw, dtype=np.float32)[None, :]
        # Subtle panel vignette AO near top/bottom edges
        ao = np.ones((th, tw), dtype=np.float32)
        if ao_grad:
            edge = np.minimum(np.minimum(y, 1.0 - y), np.minimum(x, 1.0 - x))
            ao = 0.78 + 0.22 * np.clip(edge / 0.14, 0.0, 1.0)
        # Height for normal map
        hmap = grain * 0.65 + 0.15 * np.sin(y * pi * 2.0) * 0.1
        dh_dx = (np.roll(hmap, -1, axis=1) - np.roll(hmap, 1, axis=1)) * 0.25
        dh_dy = (np.roll(hmap, -1, axis=0) - np.roll(hmap, 1, axis=0)) * 0.95
        nx, ny, nz = -dh_dx, -dh_dy, np.ones_like(hmap)
        ln = np.sqrt(nx * nx + ny * ny + nz * nz)

        col = np.array(rgb, dtype=np.float32)[None, None, :] * (1.0 + grain[..., None] * streak_amp)
        col = np.clip(col, 0.0, 1.0)
        rough = np.clip(rough_base - grain * 0.055, 0.08, 0.95)
        met = np.full((th, tw), metal_val, dtype=np.float32)
        fxt = np.zeros((th, tw, 3), dtype=np.float32)
        fxt[..., 1] = clearcoat
        return col, np.stack([nx / ln, ny / ln, nz / ln], -1), np.stack([ao, rough, met], -1), fxt

    def emerald_velvet():
        # Rich emerald green velvet with subtle radial weave & stitched border feel
        y = np.linspace(-1.0, 1.0, th, dtype=np.float32)[:, None]
        x = np.linspace(-1.0, 1.0, tw, dtype=np.float32)[None, :]
        r = np.sqrt(x * x + y * y)
        weave = (np.sin(x * 160.0) * np.sin(y * 160.0)) * 0.35 + rng.normal(0.0, 0.35, (th, tw)).astype(np.float32)
        # Soft bright emerald center fading slightly deeper toward rim
        radial = np.clip(1.0 - 0.35 * r * r, 0.55, 1.0)
        base_c = np.array([0.04, 0.68, 0.22], dtype=np.float32)[None, None, :]
        deep_c = np.array([0.015, 0.42, 0.13], dtype=np.float32)[None, None, :]
        col = deep_c + (base_c - deep_c) * radial[..., None]
        col = np.clip(col * (1.0 + weave[..., None] * 0.07), 0.0, 1.0)

        hmap = weave * 0.4
        dh_dx = (np.roll(hmap, -1, axis=1) - np.roll(hmap, 1, axis=1)) * 0.6
        dh_dy = (np.roll(hmap, -1, axis=0) - np.roll(hmap, 1, axis=0)) * 0.6
        nx, ny, nz = -dh_dx, -dh_dy, np.ones_like(hmap)
        ln = np.sqrt(nx * nx + ny * ny + nz * nz)

        ao = np.clip(0.84 + 0.16 * (1.0 - r * 0.5), 0.72, 1.0)
        rough = np.clip(0.86 + weave * 0.04, 0.78, 0.95)
        met = np.zeros((th, tw), dtype=np.float32)
        fxt = np.zeros((th, tw, 3), dtype=np.float32)
        fxt[..., 0] = 0.62  # velvet sheen!
        return col, np.stack([nx / ln, ny / ln, nz / ln], -1), np.stack([ao, rough, met], -1), fxt

    specs = {
        'gold':      brushed_metal((0.96, 0.74, 0.18), 0.24, 0.92, clearcoat=0.45, streak_amp=0.07),
        'silver':    brushed_metal((0.80, 0.85, 0.91), 0.22, 0.94, clearcoat=0.45, streak_amp=0.06),
        'bronze':    brushed_metal((0.76, 0.41, 0.19), 0.28, 0.90, clearcoat=0.38, streak_amp=0.07),
        'velvet':    emerald_velvet(),
        'gunmetal':  brushed_metal((0.15, 0.17, 0.21), 0.46, 0.76, clearcoat=0.18, streak_amp=0.05),
        'gold_hi':   brushed_metal((1.00, 0.85, 0.36), 0.15, 0.96, clearcoat=0.65, streak_amp=0.04, ao_grad=False),
        'dark_trim': brushed_metal((0.08, 0.09, 0.12), 0.55, 0.65, clearcoat=0.10, streak_amp=0.04),
        'emissive':  brushed_metal((1.00, 0.93, 0.72), 0.12, 0.05, clearcoat=0.80, streak_amp=0.02, ao_grad=False),
    }

    for name, (col, nm, om, fxt) in specs.items():
        tx, ty = TILES[name]
        x0, y0 = tx * tw, ty * th
        base[y0:y0 + th, x0:x0 + tw] = col
        nrm[y0:y0 + th, x0:x0 + tw] = nm
        orm[y0:y0 + th, x0:x0 + tw] = om
        fx[y0:y0 + th, x0:x0 + tw] = fxt

    Image.fromarray(np.clip(base * 255.0, 0, 255).astype(np.uint8)).save(
        TEX_DIR / 'podium_classico_basecolor.jpg', quality=94)
    # Normal map OpenGL +Y: [-1,1] -> [0,255]
    nrm_u8 = np.clip((nrm * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(nrm_u8).save(TEX_DIR / 'podium_classico_normal.png')
    Image.fromarray(np.clip(orm * 255.0, 0, 255).astype(np.uint8)).save(
        TEX_DIR / 'podium_classico_orm.jpg', quality=94)
    Image.fromarray(np.clip(fx * 255.0, 0, 255).astype(np.uint8)).save(
        TEX_DIR / 'podium_classico_fx.jpg', quality=92)


class MeshBuilder:
    def __init__(self):
        self.v = []
        self.n = []
        self.uv = []
        self.t = []

    def add_quad(self, p0, p1, p2, p3, mat, uv0=(0, 0), uv1=(1, 0), uv2=(1, 1), uv3=(0, 1), smooth_n=None):
        pts = [np.asarray(p, float) for p in (p0, p1, p2, p3)]
        if smooth_n is None:
            e1 = pts[1] - pts[0]
            e2 = pts[2] - pts[0]
            fn = np.cross(e1, e2)
            ln = np.linalg.norm(fn)
            fn = fn / ln if ln > 1e-9 else np.array([0.0, 1.0, 0.0])
            ns = [fn, fn, fn, fn]
        else:
            ns = [np.asarray(x, float) for x in smooth_n]
        base = len(self.v)
        for p, n, (u, v) in zip(pts, ns, (uv0, uv1, uv2, uv3)):
            self.v.append(p)
            self.n.append(n)
            self.uv.append(tile_uv(mat, u, v))
        self.t.append((base, base + 1, base + 2))
        self.t.append((base, base + 2, base + 3))

    def add_tri(self, p0, p1, p2, mat, uv0=(0, 0), uv1=(1, 0), uv2=(0.5, 1), smooth_n=None):
        pts = [np.asarray(p, float) for p in (p0, p1, p2)]
        if smooth_n is None:
            fn = np.cross(pts[1] - pts[0], pts[2] - pts[0])
            ln = np.linalg.norm(fn)
            fn = fn / ln if ln > 1e-9 else np.array([0.0, 1.0, 0.0])
            ns = [fn, fn, fn]
        else:
            ns = [np.asarray(x, float) for x in smooth_n]
        base = len(self.v)
        for p, n, (u, v) in zip(pts, ns, (uv0, uv1, uv2)):
            self.v.append(p)
            self.n.append(n)
            self.uv.append(tile_uv(mat, u, v))
        self.t.append((base, base + 1, base + 2))

    def add_box(self, center, size, mat):
        cx, cy, cz = center
        hx, hy, hz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
        # 6 faces, CCW outward in +Y up right-handed coords
        faces = [
            ((cx - hx, cy - hy, cz + hz), (cx + hx, cy - hy, cz + hz), (cx + hx, cy + hy, cz + hz), (cx - hx, cy + hy, cz + hz)),  # +Z
            ((cx + hx, cy - hy, cz - hz), (cx - hx, cy - hy, cz - hz), (cx - hx, cy + hy, cz - hz), (cx + hx, cy + hy, cz - hz)),  # -Z
            ((cx + hx, cy - hy, cz + hz), (cx + hx, cy - hy, cz - hz), (cx + hx, cy + hy, cz - hz), (cx + hx, cy + hy, cz + hz)),  # +X
            ((cx - hx, cy - hy, cz - hz), (cx - hx, cy - hy, cz + hz), (cx - hx, cy + hy, cz + hz), (cx - hx, cy + hy, cz - hz)),  # -X
            ((cx - hx, cy + hy, cz + hz), (cx + hx, cy + hy, cz + hz), (cx + hx, cy + hy, cz - hz), (cx - hx, cy + hy, cz - hz)),  # +Y
            ((cx - hx, cy - hy, cz - hz), (cx + hx, cy - hy, cz - hz), (cx + hx, cy - hy, cz + hz), (cx - hx, cy - hy, cz + hz)),  # -Y
        ]
        for f in faces:
            self.add_quad(*f, mat)


def oct_chamfer_ring(cx, cz, radius, chamfer=0.14):
    """Retorna 16 pontos (x, z) de um octógono com cantos chanfrados, face frontal plana em +Z."""
    # Vertices do octógono regular com face plana em +Z: ângulos pi/8 + k*pi/4
    corners = []
    for k in range(8):
        a = pi / 8.0 + k * (pi / 4.0)
        corners.append(np.array([cx + radius * sin(a), cz + radius * cos(a)]))
    pts = []
    for k in range(8):
        p_prev = corners[(k - 1) % 8]
        p_curr = corners[k]
        p_next = corners[(k + 1) % 8]
        a = p_curr + (p_prev - p_curr) * chamfer
        b = p_curr + (p_next - p_curr) * chamfer
        pts.append(a)
        pts.append(b)
    return pts


def add_lathe_octagon(mb, cx, cz, profile, mat_per_seg, chamfer=0.13):
    """profile: lista de (y, r); mat_per_seg: lista de materiais de len(profile)-1."""
    rings = [oct_chamfer_ring(cx, cz, r, chamfer) for _, r in profile]
    n = len(rings[0])
    for s in range(len(profile) - 1):
        y0, r0 = profile[s]
        y1, r1 = profile[s + 1]
        mat = mat_per_seg[s]
        ring0, ring1 = rings[s], rings[s + 1]
        for i in range(n):
            j = (i + 1) % n
            p0 = (ring0[i][0], y0, ring0[i][1])
            p1 = (ring0[j][0], y0, ring0[j][1])
            p2 = (ring1[j][0], y1, ring1[j][1])
            p3 = (ring1[i][0], y1, ring1[i][1])
            # In our ring order (a increases clockwise in (sin, cos)): p0 -> p1 goes clockwise viewed from +Y,
            # so outward normal is (p1-p0) x (p3-p0) -> check: at +Z (a=-pi/8 to +pi/8), x increases,
            # p1-p0 = (+x, 0, 0), p3-p0 = (0, +y, 0), cross = (0, 0, +z) = OUTWARD!
            mb.add_quad(p0, p1, p2, p3, mat,
                        uv0=(i / n, 0.0), uv1=((i + 1) / n, 0.0),
                        uv2=((i + 1) / n, 1.0), uv3=(i / n, 1.0))


def add_oct_cap(mb, cx, cz, y, r, mat, top=True, radial_uv=True, chamfer=0.13):
    ring = oct_chamfer_ring(cx, cz, r, chamfer)
    n = len(ring)
    center = (cx, y, cz)
    ny = 1.0 if top else -1.0
    sn = [(0.0, ny, 0.0)] * 3
    for i in range(n):
        j = (i + 1) % n
        pi_ = (ring[i][0], y, ring[i][1])
        pj_ = (ring[j][0], y, ring[j][1])
        if radial_uv:
            ui = 0.5 + 0.48 * (ring[i][0] - cx) / max(r, 1.0)
            vi = 0.5 + 0.48 * (ring[i][1] - cz) / max(r, 1.0)
            uj = 0.5 + 0.48 * (ring[j][0] - cx) / max(r, 1.0)
            vj = 0.5 + 0.48 * (ring[j][1] - cz) / max(r, 1.0)
        else:
            ui, vi, uj, vj = 0.2, 0.2, 0.8, 0.8
        if top:
            # From +Y, ring goes clockwise, so (center, pj, pi) is CCW -> normal +Y!
            mb.add_tri(center, pj_, pi_, mat, uv0=(0.5, 0.5), uv1=(uj, vj), uv2=(ui, vi), smooth_n=sn)
        else:
            mb.add_tri(center, pi_, pj_, mat, uv0=(0.5, 0.5), uv1=(ui, vi), uv2=(uj, vj), smooth_n=sn)


def add_recessed_panels(mb, cx, cz, y_bot, y_top, r_outer, mat_frame, mat_inner, mat_accent):
    """Adiciona molduras laterais rebaixadas nas 8 faces principais do octógono."""
    # Apótema do octógono regular: r_outer * cos(pi/8)
    apothem = r_outer * cos(pi / 8.0)
    side_w = 2.0 * r_outer * sin(pi / 8.0) * 0.62
    h = y_top - y_bot
    if h < 18.0:
        return
    yc = 0.5 * (y_bot + y_top)
    ph = h * 0.68
    for k in range(8):
        # Face normal angle: k * pi/4 (k=0 is +Z front face!)
        ang = k * (pi / 4.0)
        nx, nz = sin(ang), cos(ang)
        tx, tz = cos(ang), -sin(ang)  # tangent along face (rightward looking from outside? Check k=0: t=(1,0)!)
        # Build beveled raised frame around each face
        d0 = apothem + 0.2
        d1 = apothem + 3.2
        hw_o = side_w * 0.5
        hh_o = ph * 0.5
        hw_i = hw_o - 6.5
        hh_i = hh_o - 5.5
        if hw_i <= 4.0 or hh_i <= 4.0:
            continue

        def pt(u, v, d):
            return (cx + nx * d + tx * u, yc + v, cz + nz * d + tz * u)

        # Outer 4 beveled strips around the recessed panel
        outer = [(-hw_o, -hh_o), (hw_o, -hh_o), (hw_o, hh_o), (-hw_o, hh_o)]
        inner = [(-hw_i, -hh_i), (hw_i, -hh_i), (hw_i, hh_i), (-hw_i, hh_i)]
        for e in range(4):
            e2 = (e + 1) % 4
            # Outer slope
            mb.add_quad(pt(*outer[e], d0), pt(*outer[e2], d0), pt(*outer[e2], d1), pt(*outer[e], d1), mat_frame)
            # Front rim
            mb.add_quad(pt(*outer[e], d1), pt(*outer[e2], d1), pt(*inner[e2], d1), pt(*inner[e], d1), mat_accent)
            # Inner bevel back down
            mb.add_quad(pt(*inner[e], d1), pt(*inner[e2], d1), pt(*inner[e2], d0 + 0.6), pt(*inner[e], d0 + 0.6), mat_frame)
        # Inner core plate
        mb.add_quad(pt(*inner[0], d0 + 0.6), pt(*inner[1], d0 + 0.6), pt(*inner[2], d0 + 0.6), pt(*inner[3], d0 + 0.6), mat_inner)


def add_rivet_ring(mb, cx, cz, y, radius, mat, count=16, r_size=3.2):
    for i in range(count):
        a = (i + 0.5) * (2.0 * pi / count)
        # Snap roughly onto octagonal perimeter
        ang_oct = round(a / (pi / 4.0)) * (pi / 4.0)
        da = a - ang_oct
        rr = radius * cos(pi / 8.0) / max(cos(da), 0.75)
        rx = cx + rr * sin(a)
        rz = cz + rr * cos(a)
        mb.add_box((rx, y, rz), (r_size, r_size * 0.65, r_size), mat)


def add_3d_numeral(mb, cx, y_bot, y_top, z_face, digit, mat_face, mat_side, mat_plaque):
    """Constrói numeral 3D em alto-relevo (1, 2 ou 3) chanfrado sobre a face frontal (+Z)."""
    # Desenha o numeral em alta resolução numa grade binária e extruda blocos limpos + chanfro
    W, H = 48, 64
    img = Image.new('L', (W, H), 0)
    dr = ImageDraw.Draw(img)
    # Tenta fonte bold do sistema; fallback para geometria limpa se faltar
    font = None
    for fp in (
        '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
        '/usr/share/fonts/TTF/DejaVuSans-Bold.ttf',
        '/usr/share/fonts/noto/NotoSans-Bold.ttf',
        '/usr/share/fonts/liberation/LiberationSans-Bold.ttf',
    ):
        if Path(fp).exists():
            font = ImageFont.truetype(fp, 56)
            break
    if font is None:
        font = ImageFont.load_default()
    bb = dr.textbbox((0, 0), str(digit), font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    dr.text(((W - tw) // 2 - bb[0], (H - th) // 2 - bb[1]), str(digit), fill=255, font=font)
    mask = np.array(img) > 128

    avail_h = (y_top - y_bot) * 0.76
    scale = min(avail_h / H, 68.0 / W)
    yc = 0.5 * (y_bot + y_top)
    depth = 9.0
    z0 = z_face + 1.5
    z1 = z0 + depth

    # Placa de fundo escura/chanfrada atrás do numeral
    pw = W * scale * 0.68
    ph = H * scale * 0.56
    mb.add_box((cx, yc, z_face + 1.2), (pw * 2.0, ph * 2.0, 2.4), mat_plaque)
    # 4 rebites nos cantos da placa
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.add_box((cx + sx * (pw - 5.0), yc + sy * (ph - 5.0), z_face + 2.8), (4.2, 4.2, 2.6), mat_face)

    # Greedy horizontal run-length meshing for crisp 3D extruded glyph
    for row in range(H):
        col = 0
        while col < W:
            if not mask[row, col]:
                col += 1
                continue
            c0 = col
            while col < W and mask[row, col]:
                col += 1
            c1 = col
            x0 = cx + (c0 - W * 0.5) * scale
            x1 = cx + (c1 - W * 0.5) * scale
            y1_ = yc + (H * 0.5 - row) * scale
            y0_ = yc + (H * 0.5 - (row + 1)) * scale
            # Front face (+Z)
            mb.add_quad((x0, y0_, z1), (x1, y0_, z1), (x1, y1_, z1), (x0, y1_, z1), mat_face)
            # Left side (-X)
            mb.add_quad((x0, y0_, z0), (x0, y0_, z1), (x0, y1_, z1), (x0, y1_, z0), mat_side)
            # Right side (+X)
            mb.add_quad((x1, y0_, z1), (x1, y0_, z0), (x1, y1_, z0), (x1, y1_, z1), mat_side)
            # Top/Bottom edges only where exposed
            if row == 0 or not mask[row - 1, c0:c1].all():
                mb.add_quad((x0, y1_, z1), (x1, y1_, z1), (x1, y1_, z0), (x0, y1_, z0), mat_side)
            if row == H - 1 or not mask[row + 1, c0:c1].all():
                mb.add_quad((x0, y0_, z0), (x1, y0_, z0), (x1, y0_, z1), (x0, y0_, z1), mat_side)


def build_pedestal(mb, cx, cz, radius, y_bot, y_top, metal_main, metal_hi, digit, mid_y=None):
    """Constrói um pedestal octogonal arquitetônico fiel ao clássico."""
    r = radius
    # Perfil vertical: rodapé gunmetal -> colar chanfrado -> fuste -> (friso médio) -> coroa dupla
    profile = [
        (y_bot, r + 10.0),
        (y_bot + 7.0, r + 10.0),
        (y_bot + 11.0, r + 5.0),
        (y_bot + 14.0, r + 5.0),
        (y_bot + 16.5, r),
    ]
    mats = ['gunmetal', 'gunmetal', metal_hi, 'dark_trim']

    if mid_y is not None and (mid_y - y_bot) > 28.0 and (y_top - mid_y) > 24.0:
        profile += [
            (mid_y - 5.0, r),
            (mid_y - 3.0, r + 4.5),
            (mid_y + 3.0, r + 4.5),
            (mid_y + 5.0, r),
        ]
        mats += [metal_main, metal_hi, metal_hi, 'dark_trim']

    profile += [
        (y_top - 11.0, r),
        (y_top - 8.5, r + 5.5),
        (y_top - 2.0, r + 5.5),
        (y_top, r + 1.5),
        (y_top, r - 9.0),
        (y_top - 1.5, r - 10.5),
    ]
    mats += [metal_main, metal_hi, metal_hi, metal_hi, metal_hi, 'dark_trim']

    add_lathe_octagon(mb, cx, cz, profile, mats, chamfer=0.13)

    # Tampo de veludo verde-esmeralda (no exato nível y_top dos pés dos personagens!)
    add_oct_cap(mb, cx, cz, y_top - 0.4, r - 10.5, 'velvet', top=True, radial_uv=True, chamfer=0.13)
    # Friso metálico fino embutido no veludo (como detalhe premium sem alterar a cor verde!)
    ring_o = oct_chamfer_ring(cx, cz, r - 20.0, 0.13)
    ring_i = oct_chamfer_ring(cx, cz, r - 24.0, 0.13)
    n = len(ring_o)
    for i in range(n):
        j = (i + 1) % n
        mb.add_quad(
            (ring_o[j][0], y_top - 0.1, ring_o[j][1]),
            (ring_o[i][0], y_top - 0.1, ring_o[i][1]),
            (ring_i[i][0], y_top - 0.1, ring_i[i][1]),
            (ring_i[j][0], y_top - 0.1, ring_i[j][1]),
            metal_hi,
            smooth_n=[(0, 1, 0)] * 4,
        )

    # Painéis laterais rebaixados nas 8 faces
    if mid_y is not None and (mid_y - y_bot) > 28.0:
        add_recessed_panels(mb, cx, cz, y_bot + 17.0, mid_y - 6.0, r, metal_hi, metal_main, metal_hi)
        add_recessed_panels(mb, cx, cz, mid_y + 6.0, y_top - 12.0, r, metal_hi, metal_main, metal_hi)
    else:
        add_recessed_panels(mb, cx, cz, y_bot + 17.0, y_top - 12.0, r, metal_hi, metal_main, metal_hi)

    # Rebites no rodapé
    add_rivet_ring(mb, cx, cz, y_bot + 12.5, r + 5.5, metal_hi, count=16, r_size=3.6)

    # Numeral 3D esculpido na face frontal (+Z)
    z_front = cz + r * cos(pi / 8.0) + 2.6
    pad_b = 10.0 if (y_top - y_bot) < 60.0 else 16.0
    pad_t = 6.0 if (y_top - y_bot) < 60.0 else 10.0
    add_3d_numeral(mb, cx, y_bot + pad_b, y_top - pad_t, z_front, digit, metal_hi, 'dark_trim', 'gunmetal')


def add_floor_uplight(mb, x, y_floor, z):
    """Refletor de piso compacto e discreto nos cantos frontais."""
    mb.add_box((x, y_floor + 3.0, z), (20.0, 6.0, 16.0), 'gunmetal')
    mb.add_box((x, y_floor + 6.2, z), (14.0, 1.0, 10.0), 'emissive')


def main():
    if len(sys.argv) < 2:
        print('Uso: python3 tools/atores/podio_classico.py <podium.txt do REN_CAGEDUMP>')
        sys.exit(1)

    dump_path = sys.argv[1]
    _, _, F, _ = gaiola.carregar(dump_path)
    ref = F[0]

    print('Gerando texturas PBR 2K em', TEX_DIR)
    make_pbr_textures()

    mb = MeshBuilder()
    # Medidas exatas do pódio clássico de CTR (podium.txt):
    # 1º lugar (centro):  x=0,      R=161.5, y=-128..0   (faixa média y=-64)
    # 2º lugar (esquerda): x=-299.2, R=128.5, y=-128..-43 (faixa média y=-85)
    # 3º lugar (direita):  x=+300.8, R=129.0, y=-128..-85
    build_pedestal(mb, 0.0, 0.0, 161.5, -128.0, 0.0, 'gold', 'gold_hi', 1, mid_y=-64.0)
    build_pedestal(mb, -299.2, 0.0, 128.5, -128.0, -43.0, 'silver', 'silver', 2, mid_y=-85.0)
    build_pedestal(mb, 300.8, 0.0, 129.0, -128.0, -85.0, 'bronze', 'gold_hi', 3, mid_y=None)

    # 4 refletores de piso discretos na frente dos pedestais (sem paredes/estruturas bloqueando o hub)
    for ux, uz in [(-185.0, 155.0), (185.0, 155.0), (-415.0, 125.0), (415.0, 125.0)]:
        add_floor_uplight(mb, ux, -128.0, uz)

    v = np.asarray(mb.v, dtype=np.float32)
    n = np.asarray(mb.n, dtype=np.float32)
    uv = np.asarray(mb.uv, dtype=np.float32)
    t = np.asarray(mb.t, dtype=np.uint32)
    w = np.ones((len(v), 1), dtype=np.float32)
    # Todos os vértices clássicos do pódio vinculados ao único osso rígido (0)
    gr = [[(i, 1.0) for i in range(len(ref))]]

    out_rcg = ATORES / 'podium.rcg'
    gaiola.gravar(str(out_rcg), '@podium_classico', v, n, uv, t, w, gr, ref, (0.30, 0.85))
    print(f'podium.rcg gerado: {len(v)} vertices, {len(t)} triangulos -> {out_rcg}')


if __name__ == '__main__':
    main()
