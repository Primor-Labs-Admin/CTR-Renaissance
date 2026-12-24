# R04 — Pura: preparação, rig e animação (piloto de kart em tempo real)

Data: 22/12/2026 · Ferramentas: Blender 5.3.1 headless + Python (sem rede, sem auto-rigger externo) · Projeto: CTR Renaissance

## 1. Resumo

O modelo Hi3D da Pura (662.702 triângulos, malha em 143 blocos, pose em A, sem armadura) foi limpo, reduzido a 4 LODs, recebeu texturas PBR, esqueleto de 52 juntas, pesos e os 20 clipes padrão. Os GLBs foram exportados já sentados no espaço do kart, validados (`ERRORS []`) e reimportados; o `READY` foi criado por último.

**Kart:** a versão final está sentada no kart próprio (`assets_hd/kart_pura/runtime/kart_pura_rig.json` + `kart_pura_lod1.glb`); `pura_rig.json` registra `kart_reference.source = "kart_pura"`. O desenvolvimento começou no kart01 e foi refeito no kart próprio quando ele ficou pronto. Para refazer só assento + animações + export:

```
bash blender/scripts/pura/run_pipeline.sh 08                    # kart_pura se existir com READY; senão kart01 ("kart01 provisório")
bash blender/scripts/pura/run_pipeline.sh 08 <kart_rig.json>    # outro kart
```

## 2. Arquivos entregues

| Caminho | Conteúdo |
|---|---|
| `assets_hd/pura/runtime/pura_lod0.glb` … `pura_lod3.glb` | Malha com skin, 1 primitiva, mesmo esqueleto de 52 juntas, sem texturas embutidas |
| `assets_hd/pura/runtime/pura_anims.glb` | Só esqueleto + 20 clipes |
| `assets_hd/pura/runtime/pura_view.glb` | LOD0 + texturas embutidas (basecolor 4k, normal 2k, ORM 2k) + 20 clipes |
| `assets_hd/pura/runtime/pura_rig.json` | Mesmas chaves do `cortex_rig.json` (conferido por script: nenhuma chave faltando nem sobrando) |
| `assets_hd/pura/runtime/READY` | Vazio, criado por último, só se a validação passa |
| `assets_hd/pura/textures/` | `pura_basecolor.jpg` (+`_2k`), `pura_normal.png` (+`_2k`), `pura_orm.jpg` (+`_2k`), `pura_fx.jpg` |
| `blender/pura_prepared.blend` | Coleções MASTER, LOD0..LOD3, RIG, CTRL, REF_KART; 20 ações |
| `blender/scripts/pura/` | Pipeline completo 01…12, `run_pipeline.sh [etapa] [kart_rig.json]`, `pura_measures.json` (eixo medido da cauda) |
| `evidence/pura/` | Medidas com grade, comparação de LODs, texturas, esqueleto, amplitude de movimento, folhas de contato e mp4 dos 20 clipes, reimportação |
| `assets_hd/pura/working/` | Relatórios JSON (limpeza, LODs, pesos, assento, colisões, validação) e bakes |

Intermediários `blender/pura_{master,lods,rig,skinned,seated,anim}.blend` ficam como estágios do pipeline. Nada de outros personagens/karts nem de `source/` foi alterado; nenhum comando git foi usado.

Os arquivos `assets_hd/pura/textures/pura_basecolor_toon.jpg` e `_toon_2k.jpg` (22/12 13:33) **não** foram gerados por este pipeline; apareceram durante o trabalho e não foram tocados.

## 3. Geometria

- Original: 662.702 triângulos, 340.257 vértices, 143 blocos com 17.522 arestas de borda (costuras entre blocos).
- MASTER: 330.758 vértices, **661.548 triângulos**, 1 ilha, 0 arestas de borda. Removidos 100 triângulos degenerados e 9 detritos internos (1.044 faces, o maior com 5 mm).
- Escala aplicada: **1,65** → altura em pé **1,5251** (nativa 0,9243, até a ponta das orelhas). Proporções do modelo preservadas (escala uniforme).

| LOD | Triângulos | Vértices no GLB | Tamanho | Faixa pedida |
|---|---|---|---|---|
| LOD0 | 90.000 | 49.100 | 3,9 MB | 60–100k |
| LOD1 | 40.000 | 23.036 | 1,8 MB | 25–45k |
| LOD2 | 15.000 | 9.456 | 0,75 MB | 8–18k |
| LOD3 | 5.600 | 4.105 | 0,33 MB | 3–6k |

Todos manifold. Decimação ponderada (rosto, olhos, boca, patas, orelhas e costuras UV protegidos): cabeça ~34 % dos triângulos, patas ~14 %, botas ~16 % em todos os LODs (`evidence/pura/03_lod_compare.jpg`).

## 4. Texturas

Normal 4k e AO 2k assados do MASTER para o LOD0. ORM e FX por 14 classes de material, separadas por cor + zona 3D: pelo (rugoso, sheen alto), pele, jaqueta roxa, frisos dourados, couro (luvas/cinto), calça de tecido, almofadas rosa (borracha), bota, sola, metal (zíper, fivelas), olho (clearcoat), dentes, focinho/boca (úmido), garras. Conferido em `05_texturas_pbr_vs_master.jpg` e `05_texturas_canais.jpg`.

## 5. Esqueleto e pesos

52 juntas (limite 96), máx. 4 influências por vértice, somas = 1. Conjunto básico com os nomes do Crash/Cortex, mais:

- **Coluna em 3 ossos:** `spine` → `spine2` → `chest`.
- **Cauda:** `tail_1` … `tail_6`, filha de `pelvis`, ossos de comprimento igual ao longo do eixo medido na malha (0,545 nativo = 0,90 no kart).
- **Orelhas:** `ear_l`, `ear_r`. `hair` = tufo no topo da cabeça. `brow_l`, `brow_r`.
- **Patas:** `thumb`, `index`, `middle`, `ring` (2 ossos cada). O modelo tem 3 dedos + polegar; não há `pinky`.
- Sem `jaw` nem ossos de olhos (boca e olhos esculpidos na malha única).

Pesos: bone heat no LOD0 + regras próprias (cabeça rígida acima do colarinho, orelhas, dedos pela largura da pata, botas rígidas, cauda por parâmetro ao longo do eixo com mistura suave entre ossos e na base). Teste de amplitude em `evidence/pura/07_rom_LOD1.jpg`, incluindo cauda para cima/lado/enrolada e arco das costas.

## 6. Animações

20 clipes com os nomes exatos, 30 fps: `sit_idle` (60), `steer_left/right`, `accel`, `brake`, `drift_left/right`, `jump`, `fall` (poses de 1 quadro, 2 chaves), `turbo` (30), `land` (12), `hit` (20), `spin` (30), `recover` (20), `victory` (60), `defeat` (60), `present` (90), `stand_idle` (60), `stand_victory` (90), `stand_defeat` (60). Loops fecham (verificado na validação).

Próprio da Pura:

- **Cauda com movimento secundário:** cada clipe define uma curva-alvo; um solver FK aponta cada osso para o ponto seguinte. Ondas viajam da base à ponta com atraso, e há inércia nas curvas, freada, turbo, pulo, queda, pouso e batida; a ponta acompanha menos a rotação do corpo.
- **Orelhas** reagem a vento, impacto e humor; a coluna de 3 ossos distribui inclinação e respiração.
- **Alcance dos braços:** se uma mão no volante fica fora de alcance, o ombro daquele lado avança e o peito inclina até o IK fechar. Erro final de IK das mãos ≤ 1,8 mm.
- Em `victory` os punhos sobem ao lado da cabeça e em `stand_victory` os braços abrem para cima e para fora (a cabeça é larga).

Conferi as folhas de contato dos clipes principais (`sit_idle`, `steer_left`, `victory`, `defeat`, `present`, `hit`, os três `stand_*`). Não abri individualmente as folhas finais de `accel`, `brake`, `drift_*`, `turbo`, `jump`, `fall`, `land`, `spin`, `recover`, `steer_right` no kart próprio, nem assisti aos mp4.

## 7. Assento e cauda no kart

Valores (espaço glTF do kart): `character_scale_applied` 1,65; `standing_height` 1,5251; `steering.wheel_center` (0, 0,57322, 0,26989); `wheel_axis_toward_driver` (0, 0,44428, −0,89589); `grip_rest_l/r` (±0,1592, 0,61905, 0,26681); `full_lock_deg` 80; `pelvis_seat_point` (0, 0,36604, −0,07898), isto é, 3 cm à frente do `hip_point` do kart para dar espaço à base da cauda e alcance aos braços.

Ombros acima do encosto, mãos no aro, pés no assoalho com o calcanhar apoiado e a ponta inclinada ~23° para cima acompanhando a subida do piso.

**Caminho da cauda:** sai da base das costas para a **esquerda**, por cima da aba lateral do banco, contorna o encosto por fora e sobe ao lado do motor, entre o motor e a roda traseira esquerda, com a ponta enrolada para a frente. Não passa pelo encosto nem pelo motor.

**O que atravessa o quê** (`working/collision_report.json`; o teste mede no máximo 50 mm, então ~50 significa "50 ou mais"):

| Par | Pior caso | Observação |
|---|---|---|
| Coxas × laterais do banco | ~50 mm | Quadril (≈0,48) mais largo que o vão do banco (0,253). Em todos os clipes sentados |
| Botas (pé/ponta) × assoalho/bico | 13–27 mm parado; ~50 mm em `jump`, `hit`, `fall`, `accel`, `turbo` | Botas grandes para o espaço dos pedais |
| Mão esquerda × volante | ~16 mm parado; ~50 mm em `steer_left`/`steer_right`/`defeat` | Parte é a palma grossa em volta do aro; não separei o que é real |
| Cauda (`tail_1`–`tail_3`) × carroceria | 5–28 mm | Só o trecho da base, espremido entre o quadril e a aba do banco |
| Cabeça × volante | 9 mm em `land` | Um quadro |

A cauda não toca a roda traseira em nenhum clipe na versão final.

## 8. Validação

- `11_validate.py`: `ERRORS []`; os 4 LODs, `pura_anims.glb` e `pura_view.glb` têm o mesmo esqueleto; pesos normalizados; sem escalas não unitárias; nomes e contagem de chaves dos 20 clipes conferidos.
- Reimportação do LOD1 + clipes em cena limpa: desvio máximo de 3e-6 em relação ao `.blend`.
- Repouso exportado × bake: diferença máxima 9e-8.
- Clipes em pé: pés no chão na origem (z mínimo 0,001 em `stand_victory` quadro 20).
- `pura_view.glb` reimportado e renderizado (`12_view_glb_reimport.jpg`).

## 9. Defeitos conhecidos

1. **Coxas atravessam as laterais do banco (~50 mm)** em todos os clipes sentados; visível de lado e por trás.
2. **Botas atravessam o assoalho/bico** (13–27 mm parado, mais nos clipes com pés em movimento).
3. **Base da cauda espremida** entre o quadril e a aba do banco (até 28 mm); de perto ela parece afinar ao sair de trás do quadril.
4. **Mãos × volante:** o teste acusa até ~50 mm no esterço total; nas imagens as patas fecham sobre o aro, mas escondem boa parte dele. Com o volante no batente, a mão de baixo fica apertada entre o joelho e o aro.
5. **Axila/ombro com braço erguido:** textura esticada e clara na parte de baixo do braço (`present`, `victory`).
6. **Dedos fundidos sob a luva:** os 3 dedos dobram quase como um bloco; só as pontas separam.
7. **Interior das orelhas** classificado como pelo (a detecção de pele rosa não achou área), e **dentes** com área mínima; diferença de material pouco perceptível.
8. **Bigodes** são geometria fina: ficam serrilhados nos LOD2/LOD3.
9. **Cabeça grande para o kart:** tapa boa parte do kart em vista superior. É proporção do personagem.
10. **Cabeça rígida sobre o colarinho:** em rotações grandes da cabeça o pelo da bochecha entra no colarinho da jaqueta.

## 10. Reprodução

```
bash blender/scripts/pura/run_pipeline.sh            # tudo, a partir do GLB original
bash blender/scripts/pura/run_pipeline.sh 08         # só assento + animações + exports
bash blender/scripts/pura/run_pipeline.sh 08 <kart_rig.json>
```

Ajustes por variável de ambiente (etapas 08/09): `CHAR_SCALE` (1,65), `PEL_DY` (−0,03), `PEL_DZ`, `FOOT_X` (0,125), `FOOT_YAW` (5), `FOOT_PITCH` (0, somado à inclinação automática), `LEG_EXT` (0,90), `TAIL_OFF` (7 pontos de controle x,y,z da cauda sentada, relativos à base). O script apaga o `READY` no início e só o recria se a validação passar. A etapa 03 (LODs) leva mais de 10 minutos; a etapa 09b com mp4, cerca de 10 minutos.
