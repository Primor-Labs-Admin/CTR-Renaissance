# R04 — Coco Bandicoot: preparação, rig e animação (piloto de kart em tempo real)

Data: 22/12/2026 · Ferramentas: Blender headless + Python (sem rede, sem auto-rigger externo) · Projeto: CTR Renaissance

## 1. Resumo

O modelo da Coco (538 mil triângulos, 96 ilhas, sem armadura) foi limpo, reduzido a 4 LODs, recebeu texturas PBR, esqueleto de 51 juntas, pesos e os 20 clipes do brief. Os GLBs foram exportados no espaço do kart, validados (`ERRORS []`) e reimportados; o `READY` foi criado por último.

**Kart:** ela está sentada no kart próprio, lido de `assets_hd/kart_coco/runtime/kart_coco_rig.json` + `kart_coco_lod1.glb`. O `coco_rig.json` registra `kart_reference.source = "kart_coco"`. O comando abaixo foi executado de ponta a ponta (08→12) e terminou com `EXIT 0` e `READY`:

```
bash blender/scripts/coco/run_pipeline.sh 08 assets_hd/kart_coco/runtime/kart_coco_rig.json
```

O pipeline completo a partir da etapa 01 não foi executado de uma vez só; as etapas 01–07 foram rodadas uma a uma durante o trabalho.

## 2. Arquivos entregues

| Caminho | Conteúdo |
|---|---|
| `assets_hd/coco/runtime/coco_lod0.glb` … `coco_lod3.glb` | Malha com skin, 1 primitiva, mesmo esqueleto de 51 juntas |
| `assets_hd/coco/runtime/coco_anims.glb` | Só esqueleto + 20 clipes (0,8 MB) |
| `assets_hd/coco/runtime/coco_view.glb` | LOD0 + 3 texturas embutidas + 20 clipes (10 MB) |
| `assets_hd/coco/runtime/coco_rig.json` | Mesmas chaves do `cortex_rig.json` (conferido por script, inclusive nas subseções) |
| `assets_hd/coco/runtime/READY` | Vazio, criado por último, só se a validação passa |
| `assets_hd/coco/textures/` | `coco_basecolor.jpg`, `coco_basecolor_toon.jpg`, `coco_normal.png`, `coco_orm.jpg` (cada um com `_2k`), `coco_fx.jpg` |
| `blender/coco_prepared.blend` | Coleções MASTER, LOD0..LOD3, RIG, CTRL, REF_KART; 20 ações (reaberto e conferido) |
| `blender/scripts/coco/` | Pipeline completo; `run_pipeline.sh [etapa] [kart_rig.json]` |
| `evidence/coco/` | Renders de conferência, folha de contato e mp4 dos 20 clipes |
| `assets_hd/coco/working/` | Relatórios JSON (limpeza, LODs, pesos, assento, colisões, validação) e bakes |

Intermediários `blender/coco_{master,lods,rig,skinned,seated,anim}.blend` ficam como estágios do pipeline. Nada em `source/`, nem em scripts ou assets de outros personagens e karts, foi alterado; nenhum comando git foi usado. Temporários só em `/tmp/ctr-renaissance/coco/`.

## 3. Geometria

- Original: 538.166 triângulos, 96 ilhas, 14.956 arestas de borda.
- MASTER: 267.132 vértices, **534.280 triângulos**, 1 ilha, 0 arestas de borda. Cinco bolhas internas foram removidas (conferi que eram internas).
- Escala aplicada: **1,80** → altura em pé **1,6751** (nativa 0,9306, até o topo do rabo de cavalo).

| LOD | Triângulos | Vértices no GLB | Tamanho | Faixa pedida |
|---|---|---|---|---|
| LOD0 | 90.000 | 48.667 | 3,9 MB | 60–100k |
| LOD1 | 40.000 | 22.593 | 1,8 MB | 25–45k |
| LOD2 | 15.000 | 9.178 | 0,7 MB | 8–18k |
| LOD3 | 5.600 | 3.901 | 0,3 MB | 3–6k |

Todos os LODs são manifold. A decimação usa um fator de importância fixo por LOD e reserva 45–53% dos triângulos para a cabeça (rosto, flor, cabelo); ver `evidence/coco/03_lod_compare.jpg`.

## 4. Texturas

Normal 4k e AO 2k assados do MASTER para o LOD0. ORM e FX gerados por 14 classes de material: pele, cabelo, jeans, camiseta, couro, almofada da luva, lona, borracha, sola, metal, olho, nariz, pétala, plástico. Conferido em `05_texturas_pbr_vs_master.jpg`. As luvas ficaram com rugosidade 0,66 e sem verniz, porque a primeira versão brilhava demais.

## 5. Esqueleto e pesos

51 juntas (limite 96), no máximo 4 influências por vértice, somas = 1 nos 4 LODs. O conjunto básico tem os mesmos nomes do Crash e do Cortex. Opcionais da Coco:

- `hair` → `hair_2` → `hair_3` → `hair_4`: cadeia do rabo de cavalo, da raiz à ponta.
- `bang` = franja; `hair_l` / `hair_r` = mechas laterais com cacho.
- `ear_l` / `ear_r`; `brow_l` / `brow_r`.
- Dedos: `thumb`, `index`, `middle`, `ring` (2 ossos cada). O modelo tem polegar + 3 dedos separados.
- Sem `jaw` nem olhos: boca fechada esculpida e olhos fundidos na malha.

A flor é rígida na cabeça. As alças do macacão seguem o tórax; a influência do ombro nas mangas foi reduzida para a manga não rasgar ao levar os braços ao volante. Teste de amplitude em `07_rom_LOD1.jpg` (inclui poses de volante e do rabo de cavalo para o lado).

## 6. Animações

20 clipes, 30 fps: `sit_idle` (60), `steer_left/right`, `accel`, `brake`, `drift_left/right`, `jump`, `fall` (poses de 1 quadro), `turbo` (30), `land` (12), `hit` (20), `spin` (30), `recover` (20), `victory` (60), `defeat` (60), `present` (90), `stand_idle` (60), `stand_victory` (90), `stand_defeat` (60). Erro máximo de IK: 4e-5.

- **Rabo de cavalo:** movimento secundário já gravado nos clipes: pêndulo amortecido que segue a cabeça, mais um desvio que levanta a cadeia quando ela chegaria ao encosto ou ao motor. O teste de interseção não acusa nenhum osso de cabelo contra o kart em nenhum dos 17 clipes sentados.
- **Adaptações à Coco:** no `hit` o tronco vai primeiro para a frente (atrás há o encosto e o rabo de cavalo); em `present` ela se inclina para a câmera; em `victory` os alvos das mãos foram baixados para ficarem ao alcance; `turbo` e `accel` inclinam menos a cabeça para trás.
- **Assento:** pelve 2 cm à frente do ponto do assento e pernas a 80% da extensão, com os pés inclinados −12°, porque os tênis grandes batiam nos pedais.
- **`stand_*`:** ponto mais baixo da malha em z = 0,001 em todos os quadros amostrados; pés centrados em x ≈ −0,007, y ≈ −0,04 (medido no LOD3).

Conferi as folhas de contato dos 20 clipes. Os mp4 foram gerados, mas não os assisti (só os quadros das folhas).

## 7. `coco_rig.json`

Mesmas chaves do `cortex_rig.json`. Em `optional_bones` entram `ear_l/r`, `hair_2..4`, `bang` e as notas `finger_note`, `hair_note`, `jaw_eyes_note`.

Valores principais (espaço glTF do kart): `standing_height` 1,6751; `steering.wheel_center` (0, 0,5748, 0,2430); `wheel_axis_toward_driver` (0, 0,4488, −0,8936); `grip_radius` 0,1341; `grip_rest_l/r` (±0,1659, 0,6233, 0,2385); `full_lock_deg` 80; `pelvis_seat_point` (0, 0,3815, −0,1056).

## 8. Validação

- `11_validate.py`: `ERRORS []`; os 4 LODs têm o mesmo esqueleto; reimportação do LOD1 + clipes difere do .blend em no máximo 2,5e-6.
- Repouso exportado × bake: diferença máxima 6e-8.
- `coco_view.glb` reimportado e renderizado (`12_view_glb_reimport.jpg`): texturas e clipes corretos.
- `coco_prepared.blend` reaberto: 8 coleções e 20 ações presentes.

## 9. Defeitos conhecidos

1. **Quadris e coxas entram nos apoios laterais do banco.** O teste mede até ~50 mm (pelve e coxas) em vários clipes sentados; os quadris são mais largos que o vão do banco (0,268). Visível de perto por trás.
2. **Tênis × assoalho e pedais:** pontas dos pés até ~48 mm e pés ~14–24 mm dentro do assoalho/pedais, conforme o clipe.
3. **Mão direita × volante:** o teste acusa 47 mm no indicador e 34 mm no polegar direitos em repouso, contra 4–8 mm na mão esquerda. O ajuste do polegar direito ficou diferente do esquerdo; não investiguei a causa. Nas imagens os dois punhos fecham sobre o aro sem defeito evidente.
4. **Canela direita × volante:** o teste acusa 42–50 mm na canela direita na maioria dos clipes sentados (`sit_idle`, `steer_right`, `turbo`, `fall`, `land`, `hit`, `spin`, `recover`, `victory`, `present`), contra 1–15 mm na esquerda. A assimetria é a mesma da mão direita (item 3) e não foi investigada; não separei quanto é penetração real e quanto é artefato do teste. Nos close-ups (`09_sentada_closeups.jpg`) não vi a perna atravessando o volante.
5. **Rabo de cavalo:** o desvio do kart é uma correção de ângulo por quadro, não física; em `victory` ele levanta até 11° e pode parecer rígido. Fora do kart de referência (outro encosto) ele não é recalculado em tempo real.
6. **Cabelo na nuca:** parte do crânio atrás foi classificada como cabelo no mapa de materiais (brilho de cabelo sobre pelo).
7. **Sobrancelhas sem classe de material própria** (herdam a da região onde estão).
8. **Cabeça grande em relação ao kart:** tapa boa parte do kart em vista traseira. É proporção da personagem.
9. **Expressão facial fixa:** sem `jaw` nem olhos; a expressividade vem de sobrancelhas, orelhas, cabeça e cabelo.

## 10. Reprodução

```
bash blender/scripts/coco/run_pipeline.sh            # tudo, a partir do GLB original
bash blender/scripts/coco/run_pipeline.sh 08         # só assento + animações + exports (kart_coco se existir com READY)
bash blender/scripts/coco/run_pipeline.sh 08 <kart_rig.json>
```

Ajustes finos por variável de ambiente nas etapas 08/09: `CHAR_SCALE` (1,80), `PEL_DY` (−0,02), `PEL_DZ`, `FOOT_X` (0,105), `FOOT_YAW` (5), `FOOT_PITCH` (−12), `LEG_EXT` (0,80). Na etapa 07: `SH_LAM` (12), `SH_RAD` (0,06). O script apaga o `READY` no início e só o recria se a validação passar.
