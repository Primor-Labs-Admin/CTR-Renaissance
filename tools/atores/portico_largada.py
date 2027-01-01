#!/usr/bin/env python3
"""Entrega 8 — Pórtico de largada HD PBR (startbanner.rcg + texturas PBR 2K).

Lê os 25 ossos e vértices de referência do startbanner.rcg original (mantendo backup
startbanner.rcg.orig para reexecução idempotente) e constrói um pórtico de largada
estilo moderno/Nitro-Fueled:
  - Faixa de corrida xadrez/azul/vermelha com emblema "START" nítido em 2K (frente e verso),
    acompanhando suavemente a ondulação dos 25 ossos clássicos;
  - Treliça metálica superior + barra inferior + suportes laterais com parafusos;
  - 4 refletores/faróis de largada no topo da treliça com aros cromados e lentes iluminadas;
  - Texturas PBR 2K completas (basecolor.jpg, normal.png, orm.jpg) em assets_hd/startbanner/textures/.

Uso: python3 tools/atores/portico_largada.py
"""
import math
from pathlib import Path
import shutil
import struct
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]
ATORES = ROOT / 'assets_hd/atores'
TEX_DIR = ROOT / 'assets_hd/startbanner/textures'


def read_rcg_bones(path):
    b = open(path, 'rb').read()
    assert b[:4] == b'RCG1'
    nv, ni, ng, nref, rough, metal = struct.unpack_from('<4I2f', b, 36)
    dt = np.dtype([('p', '<3f4'), ('n', '<3f4'), ('u', '<2f4'), ('j', '4u1'), ('w', '<4f4')])
    o = 36 + 24 + nv * dt.itemsize + ni * 4
    groups = []
    ref = {}
    for _ in range(ng):
        cnt = struct.unpack_from('<I', b, o)[0]
        o += 4
        pts = []
        for _ in range(cnt):
            vi, qw, x, y, z = struct.unpack_from('<If3f', b, o)
            o += 20
            pts.append((vi, qw))
            ref[vi] = (x, y, z)
        groups.append(pts)
    ref_arr = np.zeros((nref, 3), dtype=np.float32)
    for k, xyz in ref.items():
        if k < nref:
            ref_arr[k] = xyz
    return groups, ref_arr


def add_box(verts, norms, uvs, tris, x0, x1, y0, y1, z0, z1, u0, u1, v0, v1):
    """Adiciona uma caixa com normais duras e UV mapeado em [u0,u1] x [v0,v1]."""
    faces = [
        # (p0, p1, p2, p3, normal)
        ((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), (0, 0, 1)),   # frente +Z
        ((x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (0, 0, -1)),  # trás -Z
        ((x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0), (0, 1, 0)),   # topo +Y
        ((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), (0, -1, 0)),  # base -Y
        ((x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (1, 0, 0)),   # dir +X
        ((x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0), (-1, 0, 0)),  # esq -X
    ]
    for p0, p1, p2, p3, n in faces:
        base = len(verts)
        verts.extend([p0, p1, p2, p3])
        norms.extend([n, n, n, n])
        uvs.extend([(u0, v1), (u1, v1), (u1, v0), (u0, v0)])
        tris.extend([(base, base + 1, base + 2), (base, base + 2, base + 3)])


def add_cylinder_z(verts, norms, uvs, tris, cx, cy, z0, z1, rad, segs, u0, u1, v0, v1, cap_uv=None):
    """Cilindro com eixo Z (usado para carcaças de refletores e lentes)."""
    base = len(verts)
    for k in range(segs + 1):
        t = k / segs
        a = 2.0 * math.pi * t
        ca, sa = math.cos(a), math.sin(a)
        verts.append((cx + ca * rad, cy + sa * rad, z0))
        norms.append((ca, sa, 0.0))
        uvs.append((u0 + (u1 - u0) * t, v0))
        verts.append((cx + ca * rad, cy + sa * rad, z1))
        norms.append((ca, sa, 0.0))
        uvs.append((u0 + (u1 - u0) * t, v1))
    for k in range(segs):
        p0 = base + 2 * k
        p1 = p0 + 1
        p2 = p0 + 3
        p3 = p0 + 2
        tris.append((p0, p2, p1))
        tris.append((p0, p3, p2))
    # Tampas (+Z e -Z)
    cu0, cu1, cv0, cv1 = cap_uv if cap_uv is not None else (u0, u1, v0, v1)
    for zc, nz, flip in ((z1, 1.0, False), (z0, -1.0, True)):
        ci = len(verts)
        verts.append((cx, cy, zc))
        norms.append((0.0, 0.0, nz))
        uvs.append(((cu0 + cu1) * 0.5, (cv0 + cv1) * 0.5))
        ring = len(verts)
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            ca, sa = math.cos(a), math.sin(a)
            verts.append((cx + ca * rad, cy + sa * rad, zc))
            norms.append((0.0, 0.0, nz))
            uvs.append((cu0 + (cu1 - cu0) * (0.5 + 0.45 * ca), cv0 + (cv1 - cv0) * (0.5 + 0.45 * sa)))
        for k in range(segs):
            k2 = (k + 1) % segs
            if flip:
                tris.append((ci, ring + k2, ring + k))
            else:
                tris.append((ci, ring + k, ring + k2))


def add_banner_cloth(verts, norms, uvs, tris, x0, x1, y0, y1, half_z, nx=32, ny=8):
    """Faixa de tecido subdividida (frente +Z e verso -Z) mapeada na metade superior da textura (V in [0.02, 0.48])."""
    for side in (1.0, -1.0):
        base = len(verts)
        for j in range(ny + 1):
            ty = j / ny
            y = y0 + (y1 - y0) * ty
            v_uv = 0.48 - 0.46 * ty  # topo = 0.02, base = 0.48
            for i in range(nx + 1):
                tx = i / nx
                x = x0 + (x1 - x0) * tx
                u_uv = 0.01 + 0.98 * (tx if side > 0 else 1.0 - tx)
                # Leve ondulação em Z para dar volume real de lona esticada
                z_wave = 3.5 * math.sin(tx * math.pi * 6.0) * math.sin(ty * math.pi)
                verts.append((x, y, side * half_z + z_wave))
                norms.append((0.0, 0.0, side))
                uvs.append((u_uv, v_uv))
        for j in range(ny):
            for i in range(nx):
                p0 = base + j * (nx + 1) + i
                p1 = p0 + 1
                p2 = p0 + (nx + 1) + 1
                p3 = p0 + (nx + 1)
                if side > 0:
                    tris.append((p0, p1, p2))
                    tris.append((p0, p2, p3))
                else:
                    tris.append((p0, p2, p1))
                    tris.append((p0, p3, p2))


def generate_textures():
    """Gera atlas PBR 2K (2048x2048):
      - Metade superior (Y=0..1024): Faixa de corrida (xadrez + listras + emblema START + ilhoses).
      - Metade inferior (Y=1024..2048):
          * Quadrante inf-esq (X=0..1024, Y=1024..2048): Aço escovado gunmetal da treliça com rebites.
          * Faixa inf-dir-topo (X=1024..2048, Y=1024..1536): Cromo polido / anéis dos refletores.
          * Faixa inf-dir-base (X=1024..2048, Y=1536..2048): Lente luminosa quente dos refletores.
    """
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    W = H = 2048
    img = Image.new('RGB', (W, H), (36, 40, 48))
    dr = ImageDraw.Draw(img)
    height_map = np.zeros((H, W), dtype=np.float32)
    rough_map = np.full((H, W), 0.78, dtype=np.float32)
    metal_map = np.zeros((H, W), dtype=np.float32)
    ao_map = np.ones((H, W), dtype=np.float32)

    # --- 1. FAIXA DE CORRIDA (Y = 0..1024) ---
    # Fundo azul-marinho vibrante de corrida com listras diagonais sutis
    dr.rectangle([0, 0, W, 1024], fill=(18, 48, 118))
    for k in range(-6, 18):
        x = k * 160
        dr.polygon([(x, 180), (x + 70, 180), (x - 90, 844), (x - 160, 844)], fill=(24, 64, 148))

    # Faixas xadrez superior (Y=20..190) e inferior (Y=834..1004)
    sq = 85
    for row_y in (20, 105, 834, 919):
        row_idx = 0 if row_y in (20, 834) else 1
        for col in range(W // sq + 1):
            c = (242, 244, 248) if ((col + row_idx) % 2 == 0) else (22, 24, 30)
            dr.rectangle([col * sq, row_y, (col + 1) * sq, row_y + sq], fill=c)

    # Frisos dourado e vermelho de acabamento
    dr.rectangle([0, 0, W, 20], fill=(215, 36, 28))
    dr.rectangle([0, 190, W, 214], fill=(242, 188, 34))
    dr.rectangle([0, 214, W, 236], fill=(215, 36, 28))
    dr.rectangle([0, 788, W, 810], fill=(215, 36, 28))
    dr.rectangle([0, 810, W, 834], fill=(242, 188, 34))
    dr.rectangle([0, 1004, W, 1024], fill=(215, 36, 28))

    # Escudo central vermelho/ouro + texto START nítido
    dr.rounded_rectangle([540, 270, 1508, 754], radius=70, fill=(212, 34, 26), outline=(250, 204, 48), width=18)
    dr.rounded_rectangle([576, 306, 1472, 718], radius=50, fill=(182, 24, 22), outline=(255, 244, 200), width=6)

    font = None
    for fp in (
        '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
        '/usr/share/fonts/TTF/DejaVuSans-Bold.ttf',
        '/usr/share/fonts/noto/NotoSans-Bold.ttf',
    ):
        if Path(fp).exists():
            font = ImageFont.truetype(fp, 240)
            break
    if font is None:
        font = ImageFont.load_default()
    txt = 'START'
    bbox = dr.textbbox((0, 0), txt, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx, ty = (W - tw) // 2 - bbox[0], 512 - th // 2 - bbox[1] - 10
    # Sombra dura + texto branco/dourado
    dr.text((tx + 10, ty + 12), txt, font=font, fill=(40, 10, 12))
    dr.text((tx, ty), txt, font=font, fill=(255, 246, 210))

    # Setas de velocidade laterais (esquerda e direita do escudo)
    for sx in (180, 310, 1738, 1868):
        sgn = 1 if sx < 1024 else -1
        pts = [(sx, 360), (sx + sgn * 80, 512), (sx, 664), (sx - sgn * 50, 664), (sx + sgn * 30, 512), (sx - sgn * 50, 360)]
        dr.polygon(pts, fill=(248, 200, 42))

    # Ilhoses metálicos no topo e base da faixa
    for gx in range(96, W, 128):
        for gy in (44, 980):
            dr.ellipse([gx - 16, gy - 16, gx + 16, gy + 16], fill=(175, 182, 192), outline=(42, 46, 52), width=4)
            dr.ellipse([gx - 7, gy - 7, gx + 7, gy + 7], fill=(28, 30, 34))

    # Micro-relevo de lona tecida na faixa
    yy, xx = np.mgrid[0:1024, 0:W]
    weave = 0.5 * np.sin(xx * 0.9) * np.sin(yy * 0.9) + 0.35 * np.sin(yy * 0.14)
    height_map[:1024, :] = weave * 0.8
    # Relevo nas costuras dos frisos
    for seam_y in (20, 190, 214, 236, 788, 810, 834, 1004):
        height_map[max(0, seam_y - 3):min(1024, seam_y + 4), :] += 1.4
    ao_map[:36, :] *= 0.80
    ao_map[988:1024, :] *= 0.80

    # --- 2. AÇO ESCOVADO GUNMETAL DA TRELIÇA (X=0..1024, Y=1024..2048) ---
    rng = np.random.default_rng(808)
    steel_base = np.full((1024, 1024, 3), [58, 64, 74], dtype=np.float32)
    brush = rng.normal(0.0, 5.5, (1024, 1)) + rng.normal(0.0, 2.5, (1024, 1024))
    steel = np.clip(steel_base + brush[..., None], 28, 115).astype(np.uint8)
    img.paste(Image.fromarray(steel), (0, 1024))
    # Rebites e juntas de chapa no aço
    dr = ImageDraw.Draw(img)
    for ry in range(1088, 2048, 128):
        dr.line([(0, ry), (1024, ry)], fill=(32, 36, 42), width=4)
        for rx in range(64, 1024, 128):
            dr.ellipse([rx - 14, ry - 14, rx + 14, ry + 14], fill=(108, 116, 128), outline=(28, 30, 36), width=3)
            height_map[ry - 14:ry + 15, rx - 14:rx + 15] += 2.2
    height_map[1024:, :1024] += brush * 0.08
    rough_map[1024:, :1024] = 0.36
    metal_map[1024:, :1024] = 0.86

    # --- 3. CROMO POLIDO (X=1024..2048, Y=1024..1536) ---
    dr.rectangle([1024, 1024, 2048, 1536], fill=(214, 222, 232))
    rough_map[1024:1536, 1024:] = 0.16
    metal_map[1024:1536, 1024:] = 0.96

    # --- 4. LENTE DOS REFLETORES DE LARGADA (X=1024..2048, Y=1536..2048) ---
    ly, lx = np.mgrid[0:512, 0:1024]
    cx, cy = 512.0, 256.0
    rr = np.sqrt(((lx - cx) / 480.0) ** 2 + ((ly - cy) / 235.0) ** 2)
    glow = np.clip(1.0 - rr, 0.0, 1.0)
    lens = np.zeros((512, 1024, 3), dtype=np.float32)
    lens[..., 0] = 255.0 * (0.82 + 0.18 * glow)
    lens[..., 1] = 240.0 * (0.68 + 0.32 * (glow ** 0.7))
    lens[..., 2] = 195.0 * (0.45 + 0.55 * (glow ** 0.6))
    # Grade prismática de lente automotiva
    prism = 0.94 + 0.06 * np.sin(lx * 0.35) * np.sin(ly * 0.35)
    lens = np.clip(lens * prism[..., None], 0, 255).astype(np.uint8)
    img.paste(Image.fromarray(lens), (1024, 1536))
    height_map[1536:, 1024:] = prism * 1.2
    rough_map[1536:, 1024:] = 0.12
    metal_map[1536:, 1024:] = 0.05

    # Salvar BaseColor
    img.save(TEX_DIR / 'startbanner_basecolor.jpg', quality=94)

    # Normal Map a partir do height_map
    gy, gx = np.gradient(height_map)
    nx = -gx * 1.6
    ny = gy * 1.6
    nz = np.ones_like(nx)
    nl = np.sqrt(nx * nx + ny * ny + nz * nz)
    n_rgb = np.stack([(nx / nl) * 0.5 + 0.5, (ny / nl) * 0.5 + 0.5, (nz / nl) * 0.5 + 0.5], axis=-1)
    Image.fromarray(np.clip(n_rgb * 255.0, 0, 255).astype(np.uint8)).save(TEX_DIR / 'startbanner_normal.png')

    # ORM (R=AO, G=Roughness, B=Metallic)
    orm = np.stack([ao_map, rough_map, metal_map], axis=-1)
    Image.fromarray(np.clip(orm * 255.0, 0, 255).astype(np.uint8)).save(TEX_DIR / 'startbanner_orm.jpg', quality=93)


def build_gantry_mesh():
    verts, norms, uvs, tris = [], [], [], []
    is_rigid = []

    def mark_rigid(start_idx, rigid_flag):
        is_rigid.extend([rigid_flag] * (len(verts) - start_idx))

    # 1. Faixa de corrida (flexível nos 25 ossos clássicos)
    s0 = len(verts)
    add_banner_cloth(verts, norms, uvs, tris, -886.0, 894.0, -176.0, 184.0, half_z=7.5, nx=36, ny=8)
    mark_rigid(s0, False)

    # 2. Treliça metálica superior (barra superior + inferior + tirantes diagonais)
    s0 = len(verts)
    # Viga principal superior e inferior da treliça
    add_box(verts, norms, uvs, tris, -918.0, 926.0, 184.0, 212.0, -24.0, 24.0, 0.02, 0.48, 0.52, 0.62)
    add_box(verts, norms, uvs, tris, -918.0, 926.0, 232.0, 254.0, -22.0, 22.0, 0.02, 0.48, 0.64, 0.74)
    # Barra estabilizadora inferior sob a faixa
    add_box(verts, norms, uvs, tris, -906.0, 914.0, -196.0, -176.0, -16.0, 16.0, 0.02, 0.48, 0.76, 0.84)
    # Suportes/cabeceiras laterais conectando aos pilares da pista
    add_box(verts, norms, uvs, tris, -924.0, -884.0, -204.0, 260.0, -28.0, 28.0, 0.02, 0.20, 0.52, 0.96)
    add_box(verts, norms, uvs, tris, 892.0, 932.0, -204.0, 260.0, -28.0, 28.0, 0.22, 0.40, 0.52, 0.96)
    # Montantes verticais da treliça superior
    for kx in range(-840, 880, 120):
        add_box(verts, norms, uvs, tris, kx - 8.0, kx + 8.0, 210.0, 234.0, -16.0, 16.0, 0.04, 0.14, 0.86, 0.96)
    mark_rigid(s0, True)

    # 3. 4 Refletores de largada montados na treliça (carcaça + aro cromado + lente luminosa)
    s0 = len(verts)
    for lx in (-570.0, -190.0, 190.0, 570.0):
        # Suporte de fixação
        add_box(verts, norms, uvs, tris, lx - 14.0, lx + 14.0, 250.0, 272.0, -14.0, 14.0, 0.04, 0.14, 0.86, 0.96)
        # Carcaça cilíndrica escura
        add_cylinder_z(verts, norms, uvs, tris, lx, 284.0, -26.0, 26.0, 32.0, 16, 0.02, 0.48, 0.52, 0.72)
        # Aro cromado frontal e traseiro
        add_cylinder_z(verts, norms, uvs, tris, lx, 284.0, 24.0, 31.0, 34.0, 16, 0.52, 0.98, 0.52, 0.72, cap_uv=(0.52, 0.98, 0.76, 0.98))
        add_cylinder_z(verts, norms, uvs, tris, lx, 284.0, -31.0, -24.0, 34.0, 16, 0.52, 0.98, 0.52, 0.72, cap_uv=(0.52, 0.98, 0.76, 0.98))
    mark_rigid(s0, True)

    V = np.asarray(verts, dtype=np.float32)
    N = np.asarray(norms, dtype=np.float32)
    UV = np.asarray(uvs, dtype=np.float32)
    T = np.asarray(tris, dtype=np.uint32)
    rigid = np.asarray(is_rigid, dtype=bool)
    return V, N, UV, T, rigid


def write_rcg1(path, tex_name, V, N, UV, T, W, groups, ref, mat=(0.45, 0.25)):
    J = np.argsort(-W, axis=1)[:, :4]
    w = np.take_along_axis(W, J, 1)
    if w.shape[1] < 4:
        z = 4 - w.shape[1]
        J = np.pad(J, ((0, 0), (0, z)))
        w = np.pad(w, ((0, 0), (0, z)))
    w = w / np.maximum(w.sum(1, keepdims=True), 1e-12)
    with open(path, 'wb') as f:
        f.write(b'RCG1' + tex_name.encode('ascii').ljust(32, b'\0') + struct.pack('<4I2f', len(V), T.size, len(groups), len(ref), *mat))
        arr = np.zeros(len(V), np.dtype([('p', '<3f4'), ('n', '<3f4'), ('u', '<2f4'), ('j', '4u1'), ('w', '<4f4')]))
        arr['p'], arr['n'], arr['u'], arr['j'], arr['w'] = V, N, UV, J.astype(np.uint8), w.astype(np.float32)
        f.write(arr.tobytes())
        f.write(T.astype('<u4').tobytes())
        for g in groups:
            f.write(struct.pack('<I', len(g)))
            for vi, qw in g:
                f.write(struct.pack('<If3f', vi, qw, *ref[vi]))


def main():
    rcg_path = ATORES / 'startbanner.rcg'
    orig_path = ATORES / 'startbanner.rcg.orig'
    if not orig_path.exists():
        shutil.copy2(rcg_path, orig_path)

    groups, ref = read_rcg_bones(orig_path)
    generate_textures()
    V, N, UV, T, rigid = build_gantry_mesh()

    # Pesos nos 25 ossos clássicos ao longo de X (-880..+890):
    # - Faixa: interpola suavemente pelos 25 ossos (ondulação natural do tecido)
    # - Treliça/refletores rígidos: ancorados nos ossos extremos (0 e 24) para permanecerem retos e firmes
    ng = len(groups)
    xs = np.linspace(-880.0, 890.0, ng)
    dx = xs[1] - xs[0]
    W = np.maximum(1.0 - np.abs(V[:, :1] - xs[None, :]) / dx, 0.0) + 1e-6
    t_end = np.clip((V[:, 0] - xs[0]) / (xs[-1] - xs[0]), 0.0, 1.0)
    W_rigid = np.zeros((len(V), ng), dtype=np.float32)
    W_rigid[:, 0] = 1.0 - t_end
    W_rigid[:, ng - 1] = t_end
    W[rigid] = W_rigid[rigid]

    write_rcg1(rcg_path, '@startbanner', V, N, UV, T, W, groups, ref, mat=(0.45, 0.25))
    print(f'startbanner.rcg atualizado: {len(V)} verts, {len(T)} tris, PBR 2K em {TEX_DIR}')


if __name__ == '__main__':
    main()
