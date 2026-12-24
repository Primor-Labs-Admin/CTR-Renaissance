"""Configuração por kart (Python puro: usado pelo Blender e pelo Python do sistema).
Seleção: variável de ambiente KART_ID. Sem ela (ou KART_ID=kart01) reproduz o kart01 original, sem mudanças.
  KART_ID=cortex  ->  assets_hd/kart_cortex/..., prefixo de arquivos 'kart_cortex', temporários em /tmp/opencode/kart_cortex/
"""
import os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
KART_ID = os.environ.get('KART_ID', 'kart01')
LEGACY = KART_ID == 'kart01'
NAME = 'kart01' if LEGACY else 'kart_' + KART_ID
SRC_GLB = os.path.join(ROOT, 'assets_hd/kart01/original/GLB0.glb') if LEGACY else os.path.join(ROOT, f'assets_hd/{NAME}/original/{NAME}_hi3d_original.glb')
WORK = os.path.join(ROOT, f'assets_hd/{NAME}/working')
RUNTIME = os.path.join(ROOT, f'assets_hd/{NAME}/runtime')
TEX = os.path.join(ROOT, f'assets_hd/{NAME}/textures')
EVID = os.path.join(ROOT, f'evidence/{NAME}')
BLEND_DIR = os.path.join(ROOT, 'blender')
TMP = '/tmp/opencode/kart' if LEGACY else f'/tmp/opencode/{NAME}'
# sufixo opcional para regravar evidências revisadas com nome novo (ex.: EVID_REV=_r2 -> 05_pbr_lod0_r2.jpg)
REV = os.environ.get('EVID_REV', '')
def ev(name):
    b, e = os.path.splitext(name); return os.path.join(EVID, b + REV + e)

# ---------------------------------------------------------------- orçamento de triângulos (por peça) e faixas aceitas (total)
if LEGACY:
    BUDGET = {
        'LOD0': {'body': 62000, 'wheel_f': 6200, 'wheel_r': 6800, 'steering_wheel': 3000},
        'LOD1': {'body': 25000, 'wheel_f': 2800, 'wheel_r': 3000, 'steering_wheel': 1400},
        'LOD2': {'body': 9500,  'wheel_f': 1000, 'wheel_r': 1100, 'steering_wheel': 500},
        'LOD3': {'body': 3800,  'wheel_f': 430,  'wheel_r': 450,  'steering_wheel': 220},
    }
    RANGES = {'lod0': (80000, 100000), 'lod1': (30000, 45000), 'lod2': (10000, 18000), 'lod3': (3000, 6000)}
    METAL = {3: 0.90, 4: 0.90, 5: 0.70}
else:
    # orçamento de veículos R04: LOD0 45-80k (~78k), LOD1 20-35k (~34k), LOD2 6-15k (~14k), LOD3 2-5k (~5k)
    BUDGET = {
        'LOD0': {'body': 54000, 'wheel_f': 5300, 'wheel_r': 5700, 'steering_wheel': 2400},
        'LOD1': {'body': 22400, 'wheel_f': 2500, 'wheel_r': 2700, 'steering_wheel': 1200},
        'LOD2': {'body': 9400,  'wheel_f': 1000, 'wheel_r': 1100, 'steering_wheel': 500},
        'LOD3': {'body': 3200,  'wheel_f': 380,  'wheel_r': 400,  'steering_wheel': 190},
    }
    RANGES = {'lod0': (45000, 80000), 'lod1': (20000, 35000), 'lod2': (6000, 15000), 'lod3': (2000, 5000)}
    # o jogo só tem um céu procedural simples como ambiente: metais menos metálicos para não ficarem pretos
    METAL = {3: 0.72, 4: 0.68, 5: 0.60}

# ---------------------------------------------------------------- pintura de cada kart (para a classificação de materiais)
# Os matizes da pintura são detectados sozinhos em 08_textures.py; aqui ficam só as exceções vistas nas folhas de
# conferência. hue_bins (opcional) força as faixas de 12° de matiz consideradas pintura.
PAINT = {
    # ngin: carenagens brancas E pretas (preto dentro das carenagens também é pintura); aros pretos (sem cor para medir o raio)
    'ngin': {'dark_paint': True, 'rim_min_ratio': 0.60},
    # dingo: banco de couro marrom, de matiz vizinho ao amarelo-oliva da pintura; aros oliva escuros, pouco saturados
    'dingo': {'seat_any_color': True, 'rim_min_ratio': 0.60},
}.get(KART_ID, {})
