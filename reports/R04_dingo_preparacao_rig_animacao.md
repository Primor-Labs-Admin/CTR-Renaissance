# R04 — Dingodile: preparação, rig e animação (piloto de kart em tempo real)

Data: 22/12/2026 · Ferramentas: Blender headless + Python (sem rede, sem auto-rigger externo) · Projeto: CTR Renaissance · Brief: `docs/briefs/BRIEF_PILOTO.md`

## 1. Resumo

O modelo HD do Dingodile (malha única, sem armadura) foi limpo, reduzido a 4 LODs, recebeu texturas PBR, esqueleto de 51 juntas (com `jaw`, orelhas e cauda de 6 ossos), pesos e os 20 clipes do padrão. Os GLBs foram exportados no espaço do kart, validados (`ERRORS []`), reimportados e conferidos em render; o `READY` foi criado por último.

**Kart:** sentado no kart próprio, `assets_hd/kart_dingo/runtime/kart_dingo_rig.json` + `kart_dingo_lod1.glb` (o `READY` do kart existia). O `dingo_rig.json` registra `kart_reference.source = "kart_dingo"`. O kart01 foi usado só durante o desenvolvimento. Se o kart mudar, basta refazer assento → animações → export:

```
bash blender/scripts/dingo/run_pipeline.sh 08 assets_hd/kart_dingo/runtime/kart_dingo_rig.json
```

Esse comando foi executado exatamente assim para gerar a entrega final (08→12, com `MP4=1`). Sem o segundo argumento, o padrão é o `kart_dingo` se `rig.json` + `READY` existirem; senão cai no kart01 e grava `"kart01 provisório"`.

## 2. Arquivos entregues

| Caminho | Conteúdo |
|---|---|
| `assets_hd/dingo/runtime/dingo_lod0.glb` … `dingo_lod3.glb` | Malha com skin, 1 primitiva, mesmo esqueleto de 51 juntas, sem materiais/imagens |
| `assets_hd/dingo/runtime/dingo_anims.glb` | Só esqueleto + 20 clipes |
| `assets_hd/dingo/runtime/dingo_view.glb` | LOD0 + texturas embutidas + 20 clipes (para conferência) |
| `assets_hd/dingo/runtime/dingo_rig.json` | Mesmas chaves do `cortex_rig.json` (conferido: diferença de chaves = vazio) |
| `assets_hd/dingo/runtime/READY` | Vazio, criado por último, só se a validação passa |
| `assets_hd/dingo/textures/` | `dingo_basecolor.jpg`, `dingo_normal.png`, `dingo_orm.jpg` (cada um com `_2k`), `dingo_fx.jpg`; extra: `dingo_basecolor_toon.jpg` (+`_2k`) |
| `blender/dingo_prepared.blend` | Malhas MASTER/LODs, armadura, controles, kart de referência e as 20 ações |
| `blender/scripts/dingo/` | Pipeline completo; `run_pipeline.sh [etapa] [kart_rig.json]` |
| `evidence/dingo/` | Renders de conferência, folhas de contato (`anim_*.jpg`) e mp4 dos 20 clipes |
| `assets_hd/dingo/working/` | Relatórios JSON (limpeza, LODs, pesos, assento, colisões, validação) e bakes |
| `reports/R04_dingo_preparacao_rig_animacao.md` | Este relatório |

Intermediários `blender/dingo_{master,lods,rig,skinned,seated,anim}.blend` ficam como estágios do pipeline. Nada em `source/`, nem em scripts/assets de outros personagens ou karts, foi alterado; nenhum comando git foi usado.

## 3. Geometria

| Estágio | Triângulos | Faixa do brief | Observação |
|---|---|---|---|
| MASTER (limpo) | 785.496 | — | 1 ilha, 0 bordas abertas; 1 detrito solto de 214 faces removido |
| LOD0 | 90.000 | 60–100 mil | manifold |
| LOD1 | 40.000 | 25–45 mil | manifold |
| LOD2 | 15.000 | 8–18 mil | manifold |
| LOD3 | 5.600 | 3–6 mil | manifold |

Escala aplicada: 1,70 (altura nativa 0,925 → 1,572 em pé, até a ponta das orelhas). Comparação visual dos LODs: `evidence/dingo/03_lod_compare.jpg`, `03_lod_wire.jpg`.

## 4. Texturas

Normal (4k) e AO bakeados do MASTER para o LOD0; basecolor derivada da textura original; ORM e FX gerados por 14 classes de material (pelo, barriga, escamas, couro, friso, tecido, bota, sola, metal, olho, dentes, focinho, garra, cabelo). O brilho de couro/escamas/botas foi reduzido depois de uma primeira versão brilhante demais; as texturas no disco são da versão final (`05_texturas_canais.jpg`, `05_texturas_pbr_vs_master.jpg`).

## 5. Esqueleto e pesos

51 juntas (limite 96), ≤4 influências por vértice, somas = 1 nos quatro LODs.

- **Base:** root, pelvis, spine, chest, neck, head, clavículas, braços, mãos, `grip_l/r`, pernas, pés, `toe`.
- **Dedos:** o modelo tem polegar + 3 dedos → `thumb`, `index`, `middle`, `pinky` (2 falanges cada). Sem `ring`.
- **Rosto:** `jaw`, `brow_l/r`, `ear_l/r`. Sem ossos de olho (olhos fundidos na malha) e sem `hair`.
- **Mandíbula (`jaw`):** a boca do modelo é aberta, com cavidade e dentes reais. Pivô atrás do canto da boca; pesos por função harmônica ao redor da linha da boca, de modo que o focinho superior fica na cabeça e a mandíbula inferior + dentes de baixo no `jaw`. Rotação positiva no eixo esquerda–direita abre. Usada em `turbo`, `hit`, `victory`, `present`, `stand_victory` etc.
- **Focinho:** longo, 100% `head`; nas poses sentadas a cabeça foi posicionada para o focinho não encostar no volante (em `land` ainda há contato leve da mandíbula, ver seção 9).
- **Orelhas:** `ear_l/r` com transição suave na base; movimento secundário leve nos clipes.
- **Cauda:** `tail_1 … tail_6`, cadeia filha de `pelvis`, pesos em faixas ao longo do comprimento.
- **Placas de escamas dos ombros:** tratadas como ombreira rígida (peso constante 80% clavícula / 20% braço). Com pesos suaves elas esticavam em "asa" quando o braço subia.
- **Massa corporal:** tronco largo; transição ombro/peito suavizada. Por causa do deltoide volumoso, os clipes não levantam o braço acima do ombro.

Evidências: `06_esqueleto.jpg`, `07_rom_LOD1.jpg`.

## 6. Pose sentada e CAUDA

Pelve em (0; 0,405; −0,087) no espaço glTF do kart; mãos nos pontos de pega do volante; pés a ±0,175 abertos 14°.

**Solução da cauda:** a cauda nasce atrás da pelve, sai pela lateral **esquerda** do banco, passa sobre o sidepod e **por cima da roda traseira esquerda**, com a ponta livre atrás da roda — nunca pelo meio, onde ficam encosto e motor. Ela é definida por 6 pontos de passagem no espaço do kart (`TAIL_WP` em `09_anims.py`, ajustável por variável de ambiente) e cada clipe soma um movimento secundário (balanço, atraso em curvas/derrapagens, chicote em `hit`/`spin`/`land`). Em pé, a cauda usa a pose original (curva para a esquerda, perto do chão) e é levantada quando a pelve desce, para não afundar no piso.

**O que ainda atravessa** (medido em `assets_hd/dingo/working/collision_report.json`, interseção de triângulos em 8 quadros por clipe):

- **Raiz da cauda × banco** (`tail_1`, `tail_2`, um pouco de `tail_3`): atravessa o canto inferior esquerdo do encosto/aba do banco em **todos** os clipes sentados (até 259 pares de triângulos; profundidade ≥ 50 mm, que é o limite do medidor). É inevitável sem recortar o banco: a cauda sai do corpo exatamente onde está o encosto. Fica escondida pelo quadril de frente; visível de trás/esquerda.
- **Cauda × roda traseira esquerda e × motor:** 0 pares de triângulos em todos os clipes. O medidor de profundidade acusa `wheel_rl:tail_3` (até 49 mm), mas é falso positivo do critério "atrás da face mais próxima": não há interseção de triângulos e o close confirma a folga.
- A roda traseira não tem suspensão/esterço no teste; se o jogo mover muito a roda para cima, a folga da cauda (alguns centímetros) pode não bastar.

Evidência: `evidence/dingo/08_sentado_closeups.jpg` (linhas `cauda_*`).

## 7. Animações

20 clipes, 30 fps, nomes exatos do brief. Loops (`sit_idle`, `turbo`, `spin`, `victory`, `defeat`, `present`, `stand_idle`, `stand_victory`, `stand_defeat`) têm a última chave igual à primeira; poses de 1 quadro (`steer_left/right`, `accel`, `brake`, `drift_left/right`, `jump`, `fall`) têm 2 chaves idênticas; `land`, `hit`, `recover` são transições.

Clipes `stand_*`: pés no chão na origem (vértice mais baixo dos pés em z = 0,0001 em todos os quadros amostrados; cauda sempre ≥ 0,05 acima do piso).

Erro máximo de IK (mão × ponto de pega): 0,032.

## 8. `dingo_rig.json`

Mesmas chaves do `cortex_rig.json`. Diferenças de conteúdo: `joint_count` 51; `optional_bones` declara `jaw`, `ear_l/r`, `brow_l/r`, `tail` (lista dos 6 ossos), `fingers` = thumb/index/middle/pinky, com notas sobre mandíbula, cauda e placas dos ombros; `kart_reference.source = "kart_dingo"`.

## 9. Validação

- `11_validate.py`: `ERRORS []`. Todos os GLBs com 51 juntas e mesmo esqueleto; LODs com 1 malha/1 primitiva, atributos POSITION/NORMAL/TANGENT/TEXCOORD_0/JOINTS_0/WEIGHTS_0, soma de pesos 1 ± 2e-7, sem materiais; `dingo_anims.glb` com 20 animações, sem malha, sem escalas ≠ 1.
- Reimportação do LOD1 + animações: escala 1, 51 ossos, 4 grupos/vértice no máximo; desvio máximo da malha deformada contra o blend: 2,3e-6. Render conferido: `11_reimport_lod1_anims.jpg`, `12_view_glb_reimport.jpg`.
- Diferença de pose de repouso entre bake e export: 6e-8.

**O que eu olhei de fato:** closes da pose sentada; folhas de contato de `sit_idle`, `steer_left`, `brake`, `hit`, `spin`, `victory`, `defeat`, `stand_idle`, `stand_victory`, `stand_defeat`; closes de `victory` e `present`; os dois renders de reimportação. **Não olhei** as folhas de `steer_right`, `accel`, `drift_left/right`, `turbo`, `jump`, `fall`, `land`, `recover` (só os números de colisão) nem assisti aos mp4.

## 10. Defeitos conhecidos

1. Raiz da cauda atravessa o canto inferior esquerdo do banco em todos os clipes sentados (seção 6).
2. Quadril e coxas mais largos que o banco: coxas atravessam as abas laterais (até ~45 mm de profundidade medida); em `turbo` a lombar também toca o encosto (34 pares).
3. Botas grandes no assoalho estreito: pés/pontas dos pés atravessam a carroceria junto ao bico (até ~100 pares; profundidade medida até 49 mm em `hit`).
4. Mãos × volante: interpenetração de ~11–14 mm na pega normal; maior em `steer_right`, `drift_right`, `hit` e `spin` (até ~47 mm). Em `brake`, `defeat` e `spin` o antebraço esquerdo encosta no volante.
5. Canelas encostam no volante em `jump`/`fall`/`spin`; mandíbula toca o volante em `land` (29 pares).
6. Alvo de mão não alcançado por até 3,2 cm em algumas poses (braços curtos para o volante girado).
7. Braços não sobem acima do ombro em `victory`/`present`/`stand_victory` (limitação escolhida por causa do deltoide/placas).
8. `hand_mask` do `03_lods.py` inclui a ponta da cauda (preserva mais triângulos ali; inócuo).
9. O kart aparece branco nos renders de conferência (o blend de referência não carrega as texturas do kart).
10. A profundidade de penetração do `09c_collide.py` satura em 50 mm e gera falsos positivos em peças próximas; a contagem de pares de triângulos é a medida confiável.

## 11. Reprodução

```
bash blender/scripts/dingo/run_pipeline.sh                 # tudo (01→12)
bash blender/scripts/dingo/run_pipeline.sh 08 <kart_rig.json>   # só assento + animações + export
```

Variáveis opcionais (08/09): `CHAR_SCALE` (1.70), `PEL_DY` (−0.04), `PEL_DZ` (0.02), `FOOT_X` (0.175), `FOOT_YAW` (14), `LEG_EXT` (0.96), `TAIL_WP` (pontos da cauda), `MP4=1` (gera os mp4).
