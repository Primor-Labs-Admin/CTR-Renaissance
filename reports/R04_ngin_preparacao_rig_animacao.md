# R04 — N. Gin: preparação, rig e animação (piloto de kart em tempo real)

Data: 22/12/2026 · Ferramentas: Blender 5.3.1 headless + Python (sem rede, sem auto-rigger externo) · Projeto: CTR Renaissance

## 1. Resumo

O modelo Hi3D do N. Gin (775.750 triângulos, malha única, pose em A, sem armadura) foi limpo, reduzido a 4 LODs, recebeu texturas PBR, esqueleto de 48 juntas, pesos e os 20 clipes padrão. Os GLBs foram exportados no espaço do kart, validados (`ERRORS []`) e reimportados; o `READY` é criado por último, só se a validação passa.

**Kart próprio:** o piloto está sentado no kart do N. Gin, lido de `assets_hd/kart_ngin/runtime/kart_ngin_rig.json` + `kart_ngin_lod1.glb`; `ngin_rig.json` registra `kart_reference.source = "kart_ngin"`. O trabalho foi feito primeiro sobre o `kart01` (provisório) e o assento foi refeito quando o `READY` do kart próprio apareceu:

```
bash blender/scripts/ngin/run_pipeline.sh 08 assets_hd/kart_ngin/runtime/kart_ngin_rig.json
```

Sem o segundo argumento, o script usa o kart próprio se `kart_ngin_rig.json` e o `READY` do kart existirem; senão usa o kart01 e grava "kart01 provisório". Se o kart do N. Gin for reexportado com medidas diferentes, basta repetir o comando acima.

## 2. Arquivos entregues

| Caminho | Conteúdo |
|---|---|
| `assets_hd/ngin/runtime/ngin_lod0.glb` … `ngin_lod3.glb` | Malha com skin, 1 primitiva, mesmo esqueleto de 48 juntas, sem texturas |
| `assets_hd/ngin/runtime/ngin_anims.glb` | Só esqueleto + 20 clipes |
| `assets_hd/ngin/runtime/ngin_view.glb` | LOD0 + texturas embutidas (basecolor 4k, normal 2k, ORM 2k) + 20 clipes |
| `assets_hd/ngin/runtime/ngin_rig.json` | Mesmas chaves do `cortex_rig.json` (conferido por script: nenhuma falta, nenhuma sobra) |
| `assets_hd/ngin/runtime/READY` | Vazio, criado por último |
| `assets_hd/ngin/textures/` | `ngin_basecolor.jpg` (+`_2k`), `ngin_normal.png` (+`_2k`), `ngin_orm.jpg` (+`_2k`), `ngin_fx.jpg` |
| `blender/ngin_prepared.blend` | Coleções MASTER, LOD0..LOD3, RIG, CTRL, REF_KART; 20 ações |
| `blender/scripts/ngin/` | Pipeline completo; `run_pipeline.sh [etapa] [kart_rig.json]` |
| `evidence/ngin/` | Renders de conferência, folhas de contato e mp4 dos 20 clipes |
| `assets_hd/ngin/working/` | Relatórios JSON (limpeza, LODs, pesos, assento, colisões, validação) e bakes |

Intermediários `blender/ngin_{master,lods,rig,skinned,seated,anim}.blend` ficam como estágios do pipeline. Nada de outros personagens, karts ou `source/` foi alterado; nenhum comando git foi usado. Temporários só em `/tmp/ctr-renaissance/ngin/`.

## 3. Geometria

- Original: 775.750 triângulos, 58 ilhas (blocos com costuras), textura base 4096².
- MASTER: 387.757 vértices, **775.574 triângulos**, 1 ilha, 0 arestas de borda, 0 não-manifold. Removidos 3 detritos (93 faces) e 121 faces degeneradas.
- Altura nativa 0,934 (até a ponta do míssil; topo do cabelo ≈ 0,79).
- Escala aplicada: **1,70** → altura em pé **1,5878** (com o míssil; topo do cabelo ≈ 1,34). Menor que a do Cortex (1,80) porque as botas e a mochila são volumosas; com 1,70 as mãos alcançam o volante e os pés cabem no assoalho.

| LOD | Triângulos | Vértices no GLB | Tamanho | Faixa pedida |
|---|---|---|---|---|
| LOD0 | 90.000 | 48.677 | 3,9 MB | 60–100k |
| LOD1 | 40.000 | 22.660 | 1,8 MB | 25–45k |
| LOD2 | 15.000 | 9.276 | 0,7 MB | 8–18k |
| LOD3 | 5.600 | 3.912 | 0,3 MB | 3–6k |

Todos os LODs são manifold. Decimação ponderada: rosto, olho humano, olho mecânico, boca e mãos com prioridade máxima; cotovelos, ombros, joelhos e virilha com densidade extra; míssil com prioridade média (silhueta das aletas); mochila sem prioridade (caixa rígida). Comparação em `evidence/ngin/03_lod_compare.jpg`.

## 4. Texturas e materiais

Normal 4k e AO 2k assados do MASTER para o LOD0. ORM e FX gerados por 15 classes separadas por cor e por zonas medidas no modelo:

| Classe | Rugosidade | Metálico | Observação |
|---|---|---|---|
| metal (placa da cabeça, míssil, fivelas, conectores, anéis do punho) | 0,28–0,80 (base 0,44) | 0,92 | rugosidade varia com desgaste; ferrugem reduz o metálico |
| pack (mochila/tanque) | 0,30–0,85 (base 0,50) | 0,90 | chapa fosca e gasta |
| paint (aletas vermelhas, faixas amarelo/preto, detalhes vermelhos) | 0,25–0,75 | 0,55 | metal pintado, clearcoat 0,25 |
| jacket / jacket_trim | 0,80 / 0,65 | 0 | tecido, com sheen |
| leather (arreios, cinto, tiras) | 0,48 | 0 | |
| pants | 0,68 | 0 | |
| rubber (luvas, braçadeiras, mangueiras) | 0,58 | 0 | |
| boot / sole | 0,50 / 0,90 | 0 | |
| skin / hair | 0,50 / 0,45 | 0 | sheen no cabelo |
| eye / teeth | 0,08 / 0,25 | 0 | clearcoat 1,0 / 0,4 |
| lens (olho vermelho) | 0,06 | 0 | clearcoat 1,0 |

**Olho vermelho:** o formato de texturas não tem canal emissivo. Ficou registrado como vidro liso (classe `lens`) e anotado em `ngin_rig.json` → `optional_bones.emissive_note`; ele não brilha no escuro.

Conferido em `05_texturas_pbr_vs_master.jpg` e `05_texturas_canais.jpg`. A primeira versão do metal ficou cromada e classificava sombras do casaco como metal; os valores acima são os corrigidos. Depois da correção reexaminei só o `ngin_view.glb` reimportado (`12_view_glb_reimport.jpg`), onde a placa e o míssil aparecem como aço fosco.

## 5. Esqueleto e pesos

48 juntas (limite 96), no máximo 4 influências por vértice, somas = 1. Conjunto básico com os mesmos nomes do Crash/Cortex. Juntas próprias:

- `missile` (filho de `head`): míssil cravado no lado direito da cabeça.
- `backpack` (filho de `chest`): mochila/tanque.
- `hair`: franja do lado humano (esquerdo); `brow_l`: sobrancelha humana. Não há `brow_r` (o lado direito é placa metálica), nem `hair_l`/`hair_r`.
- Dedos: `thumb`, `index`, `middle`, `ring`, `pinky` (2 ossos cada); os 4 dedos da luva são encostados e misturam pesos pela largura da mão.
- Sem `jaw` nem ossos de olho: boca e olhos são esculpidos na malha única.

### Separação orgânico × rígido

Depois da transferência de pesos para cada LOD, o script repõe 100% de peso nas zonas rígidas e confere. Peso mínimo medido no osso dono, em LOD0, LOD1, LOD2, LOD3 e MASTER:

| Componente | Osso | Peso mínimo |
|---|---|---|
| Míssil (além de 3 cm da base) | `missile` | 1,0 |
| Placa metálica, rosto, cabelo, olhos, dentes | `head` (+ `hair`/`brow_l` na franja e sobrancelha) | 1,0 na família da cabeça |
| Mochila/tanque | `backpack` | 1,0 |
| Braçadeiras, anéis do punho e cabos | `forearm_l` / `forearm_r` | 1,0 |

Outras regras: cinto e fivela 100% em `pelvis`; o miolo do casaco acima de z=0,40 (conectores das mangueiras, gorjal, alças) segue só `chest`, e a dobra do tronco fica na cintura; botas rígidas em `foot`/`toe`; a base do míssil (primeiros 2 cm) mistura `head` ↔ `missile`.

Exceções, onde uma peça rígida atravessa uma articulação e por isso dobra:

- **Joelheiras:** cobrem o joelho e dobram entre `thigh` e `shin`.
- **Mangueiras do peito:** passam pela faixa de transição `spine`/`chest` (z 0,37–0,40) e flexionam um pouco; são borracha.

Correção feita durante o teste de amplitude: o queixo desce até z≈0,50 (mais baixo do que a primeira medição) e ficava preso ao peito, esticando ao girar a cabeça. Agora queixo e boca são 100% `head` e a pele sob o queixo faz a transição. Teste em `07_rom_LOD1.jpg`.

## 6. Assento e mochila

Espaço glTF do kart (+Y cima, +Z frente, +X esquerda).

- A mochila sobressai 0,09 (nativo) atrás das costas e começa 0,115 acima da pelve; no ponto de quadril do kart ela atravessaria a parte alta do encosto (topo em y = 0,706).
- Solução: pelve **0,10 à frente** do `hip_point` do kart (`PEL_DY = -0.10`) e tronco **mais ereto** (pelve +2° para a frente, em vez dos −6° reclinados do Cortex). `pelvis_seat_point` = (0, 0,3864, −0,0243); o `hip_point` do kart é (0, 0,3864, −0,1243).
- Resultado medido no kart próprio: nenhuma interseção de `backpack` nem de `missile` com o kart em nenhum dos 17 clipes sentados. A mochila fica acima e à frente do topo do encosto (`09_sentado_closeups_sit_idle.jpg`).
- No primeiro assento sobre o kart próprio, `present` encostava a mochila 18 mm no encosto (o clipe reclinava o tronco 7°). Reduzi a reclinação para 1° e avancei a pelve 12 mm nesse clipe; a medição seguinte não acusa mais contato.
- Consequência: ele senta na metade dianteira do assento, perto do volante.

Valores principais: `standing_height` 1,5878; `steering.wheel_center` (0, 0,5840, 0,2654); `wheel_axis_toward_driver` (0, 0,4850, −0,8745); `grip_rest_l/r` (±0,1582, 0,6296, 0,2644); `full_lock_deg` 80; pés em x = ±0,135 (tornozelo em y = 0,339, sobre o assoalho do kart próprio, que é 55 mm mais alto que o do kart01).

## 7. Animações

20 clipes com os nomes exatos, 30 fps, mesma estrutura do `cortex_anims.glb`: `sit_idle` (60), `steer_left/right`, `accel`, `brake`, `drift_left/right`, `jump`, `fall` (poses de 1 quadro, 2 chaves), `turbo` (30), `land` (12), `hit` (20), `spin` (30), `recover` (20), `victory` (60), `defeat` (60), `present` (90), `stand_idle` (60), `stand_victory` (90), `stand_defeat` (60). O validador confere que todos os loops fecham (primeira chave = última).

Adaptações ao N. Gin:

- Movimento secundário: franja (`hair`), míssil e mochila recebem atraso com amplitude pequena. Em `turbo` o míssil trepida (frequências 7–13 ciclos por loop, ±1,6°); em `hit` vibra depois do impacto e a mochila dá um solavanco.
- `present`: a mão direita acena por fora e abaixo do míssil.
- `brake` e `spin`: inclinação para a frente reduzida, porque ele já senta perto do volante (no kart01 o queixo ficava sobre o aro).
- `present`: quase sem reclinar, por causa da mochila (seção 6).
- Canais: rotação em todas as juntas; translação só em `root`, `pelvis`, `brow_l`.

Folhas de contato examinadas: `sit_idle`, `turbo`, `hit`, `victory`, `defeat`, `present`, `stand_idle`, `stand_victory`, `stand_defeat`, `brake` e `spin` sobre o kart01; `present` de novo sobre o kart próprio. Os demais clipes e todos os mp4 foram gerados, mas não os examinei. As versões finais de `brake`, `spin` e `present` (depois dos ajustes) só foram conferidas pelo teste de colisão, não por imagem.

## 8. Validação

Execução final, sobre o kart próprio:

- `11_validate.py`: `ERRORS []`; os 4 LODs, `ngin_anims.glb` e `ngin_view.glb` têm o mesmo esqueleto; pesos normalizados; sem `JOINTS_1`; sem escalas não unitárias.
- Reimportação do LOD1 + clipes em cena limpa: desvio máximo de 1,4e-6 contra o .blend.
- Repouso exportado × bake: diferença máxima 6e-8.
- Imagens da reimportação (`11_reimport_lod1_anims.jpg`) conferidas: piloto sentado no kart próprio, mãos no volante, mochila livre do encosto.
- `ngin_view.glb` reimportado (`12_view_glb_reimport.jpg`): conferido na execução sobre o kart01; a da execução final foi gerada e não reexaminada.

**Incidente:** numa das execuções o `/tmp` compartilhado encheu, a validação não rodou e o `READY` foi recriado a partir de um `validation_report.json` antigo. Removi esse `READY`, liberei meus temporários e repeti a execução; a validação final é posterior à exportação (conferido pelos horários dos arquivos). O `run_pipeline.sh` agora apaga o relatório de validação junto com o `READY` no início, para isso não se repetir. O log da última execução está em `assets_hd/ngin/working/last_run.log`.

## 9. Defeitos conhecidos

Profundidades do teste de colisão sobre o kart próprio (`working/collision_report.json`); o teste só enxerga até 50 mm, então valores perto de 50 podem ser maiores.

1. **Coxas × laterais do banco:** até ~50 mm na direita (`victory`) e ~45 mm na esquerda (`brake`). Nas imagens laterais as coxas passam rente aos apoios; não isolei quanto é real.
2. **Botas × assoalho/carroceria:** lado direito até ~39 mm (`fall`, `jump`), esquerdo até ~23 mm. A assimetria não foi investigada. Nos close-ups de `sit_idle` as botas apoiam no assoalho sem defeito evidente.
3. **Mão esquerda × volante:** dedos mínimo e anelar esquerdos 32–49 mm em quase todos os clipes; mão direita 15 mm. No kart01 o padrão era o inverso (direita 41 mm), o que sugere falso positivo ligado à geometria do volante, mas não confirmei. Nos close-ups os punhos fecham sobre o aro.
4. **`victory`:** alvo de mão inalcançável por 25 mm (braço curto esticado). Sem efeito visual percebido.
5. **`accel`/`turbo`:** o pé direito fica 13–16 mm aquém do alvo do pedal (perna curta).
6. **Pescoço:** o modelo não tem pescoço modelado; ao inclinar muito a cabeça para trás a pele sob o queixo estica, e para a frente o queixo entra na gola. As animações usam ângulos pequenos.
7. **Joelheiras e mangueiras do peito dobram** (seção 5).
8. **Olho vermelho sem emissivo** (seção 4).
9. **Dedos fundidos:** os 4 dedos dobram como um bloco com mistura suave.
10. **Proporção:** cabeça + míssil + mochila são grandes para o kart e tapam boa parte dele em vista superior e traseira.

## 10. Reprodução

```
bash blender/scripts/ngin/run_pipeline.sh            # tudo, a partir do GLB original
bash blender/scripts/ngin/run_pipeline.sh 08         # só assento + animações + exports
bash blender/scripts/ngin/run_pipeline.sh 08 <kart_rig.json>
```

Ajustes por variável de ambiente nas etapas 08/09: `CHAR_SCALE` (1,70), `PEL_DY` (−0,10), `PEL_DZ`, `PEL_PITCH` (2), `FOOT_X` (0,135), `FOOT_YAW` (5), `FOOT_PITCH` (0), `LEG_EXT` (0,90). O script apaga o `READY` no início e só o recria se a validação passar.
