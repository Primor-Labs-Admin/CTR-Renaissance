# R04 — Preparação dos karts dos 7 pilotos para tempo real

Data: 2026-12-22 · Blender 5.3.1 headless · mesmo pipeline do kart01 (R01.06), agora parametrizado por kart.

Estado: **os 7 karts estão validados e com `READY`** (cortex, tiny, coco, ngin, dingo, polar, pura).
`assets_hd/kart01/` não foi regravado por este trabalho.

## 1. Saídas (para cada `<id>`)

| Caminho | Conteúdo |
|---|---|
| `assets_hd/kart_<id>/runtime/kart_<id>_lod0..3.glb` | só geometria (POSITION, NORMAL, TANGENT, TEXCOORD_0), material liso `kart_<id>`, nós raiz `body`, `wheel_fl/fr/rl/rr`, `steering_wheel` com rotação/escala identidade e translação = pivô |
| `assets_hd/kart_<id>/runtime/kart_<id>_view.glb` | LOD0 com basecolor + normal + ORM 4K embutidos (~19–20 MB) |
| `assets_hd/kart_<id>/runtime/kart_<id>_rig.json` | mesmas chaves do `kart01_rig.json` (espaço glTF: +Y cima, +Z frente, +X esquerda) |
| `assets_hd/kart_<id>/runtime/READY` | criado só pela validação (`11_validate.py`) |
| `assets_hd/kart_<id>/textures/` | `kart_<id>_basecolor.jpg`, `_normal.png` (OpenGL), `_orm.jpg` (R=AO, G=rugosidade, B=metálico), cada um com `_2k`, e `kart_<id>_fx.jpg` (2k; R=sheen, G=clearcoat) |
| `blender/kart_<id>_prepared.blend` | coleções `MASTER`, `LOD0`..`LOD3`, `SOCKETS`, material com texturas (~50 MB) |
| `evidence/kart_<id>/` | 15 folhas (01 peças … 10 reimportação dos GLBs) |
| `assets_hd/kart_<id>/working/` | intermediários (master/lods `.blend`, bakes `.npy`, JSONs de medidas e validação) |

## 2. O que mudou nos scripts (`blender/scripts/kart/`)

- **Seleção do kart:** variável de ambiente `KART_ID`. Sem ela (ou `KART_ID=kart01`) os caminhos, orçamentos, valores de metal e regras são os do kart01. `KART_ID=cortex blender/scripts/kart/run_all.sh` roda um kart do lote do zero; temporários em `/tmp/ctr-renaissance/kart_<id>/`.
- **`kartcfg.py` (novo):** caminhos, orçamento de triângulos, faixas aceitas na validação, metálico das classes 3–5 e exceções de pintura por kart.
- **`02_split.py`:** nos karts novos o plano de corte das rodas e do volante é procurado (o mais próximo do usado no kart01 em que a peça se solta sem levar nada do corpo). Os 7 karts têm o mesmo desenho, mas malhas diferentes; nas rodas traseiras do cortex, coco e ngin o plano do kart01 não servia.
- **`08_textures.py`:** nos karts novos os matizes da pintura são detectados sozinhos, e um mapa 3D do kart01 (`kart01_prior.npz`, gerado por `make_paint_prior.py`) diz onde ficam as carenagens pintadas e as lentes. Aro pintado = qualquer cor viva dentro do raio do aro.
- **`09_assemble_export.py`:** prende os UVs a [0,1] (ver ngin, seção 6). **`11_validate.py`:** faixas por kart; tolerância do chão 0,008 nos karts novos.
- **`EVID_REV=_r3`** grava as folhas das etapas 03, 05, 06, 10 e 11 com sufixo, para revisões.
- **Não reexecutado:** o pipeline do kart01 não foi rodado de novo depois da parametrização (para não regravar `assets_hd/kart01`); a compatibilidade foi mantida por construção (ramos `LEGACY`), não testada por execução.

## 3. Orçamento de triângulos (novo, veículos)

Faixas pedidas: LOD0 45–80k, LOD1 20–35k, LOD2 6–15k, LOD3 2–5k. Orçamento por peça: LOD0 corpo 54.000 / roda diant. 5.300 / roda tras. 5.700 / volante 2.400; LOD1 22.400 / 2.500 / 2.700 / 1.200; LOD2 9.400 / 1.000 / 1.100 / 500; LOD3 3.200 / 380 / 400 / 190.

| Kart | MASTER | LOD0 | LOD1 | LOD2 | LOD3 |
|---|---|---|---|---|---|
| cortex | 1.002.607 | 78.399 | 33.999 | 14.090 | 4.945 |
| tiny | 978.843 | 78.395 | 33.999 | 14.100 | 4.948 |
| coco | 979.014 | 78.398 | 33.996 | 14.099 | 4.950 |
| ngin | 976.099 | 78.399 | 33.997 | 14.099 | 4.949 |
| dingo | 1.002.207 | 77.152 | 33.997 | 14.096 | 4.949 |
| polar | 963.273 | 78.398 | 33.997 | 14.099 | 4.949 |
| pura | 976.730 | 78.398 | 34.000 | 14.095 | 4.948 |

Por peça (body / wheel_fl / wheel_fr / wheel_rl / wheel_rr / steering_wheel):

| Kart | LOD0 | LOD1 | LOD2 | LOD3 |
|---|---|---|---|---|
| cortex | 54000 / 5300 / 5299 / 5700 / 5700 / 2400 | 22400 / 2500 / 2499 / 2700 / 2700 / 1200 | 9393 / 1000 / 999 / 1099 / 1099 / 500 | 3197 / 380 / 379 / 399 / 400 / 190 |
| tiny | 53999 / 5300 / 5300 / 5700 / 5696 / 2400 | 22399 / 2500 / 2500 / 2700 / 2700 / 1200 | 9400 / 1000 / 1000 / 1100 / 1100 / 500 | 3199 / 380 / 380 / 400 / 399 / 190 |
| coco | 53999 / 5300 / 5300 / 5700 / 5699 / 2400 | 22398 / 2500 / 2500 / 2699 / 2699 / 1200 | 9400 / 1000 / 1000 / 1099 / 1100 / 500 | 3200 / 380 / 380 / 400 / 400 / 190 |
| ngin | 53999 / 5300 / 5300 / 5700 / 5700 / 2400 | 22397 / 2500 / 2500 / 2700 / 2700 / 1200 | 9399 / 1000 / 1000 / 1100 / 1100 / 500 | 3199 / 380 / 380 / 400 / 400 / 190 |
| dingo | 54000 / 4702 / 4652 / 5699 / 5699 / 2400 | 22399 / 2500 / 2500 / 2700 / 2698 / 1200 | 9399 / 1000 / 1000 / 1099 / 1098 / 500 | 3200 / 380 / 380 / 400 / 399 / 190 |
| polar | 53999 / 5300 / 5300 / 5700 / 5699 / 2400 | 22398 / 2500 / 2500 / 2700 / 2699 / 1200 | 9400 / 1000 / 1000 / 1100 / 1099 / 500 | 3200 / 380 / 380 / 400 / 399 / 190 |
| pura | 54000 / 5300 / 5299 / 5699 / 5700 / 2400 | 22400 / 2500 / 2500 / 2700 / 2700 / 1200 | 9399 / 1000 / 999 / 1097 / 1100 / 500 | 3200 / 380 / 379 / 399 / 400 / 190 |

No dingo as rodas dianteiras do LOD0 ficaram abaixo do orçamento (4.702 / 4.652) porque a fonte tem rodas com muito menos triângulos que as dos outros karts (~26 mil contra ~70 mil).

## 4. Medidas do rig (espaço glTF, comprimento = 2,0)

Os karts têm o mesmo desenho mas **não as mesmas medidas**: a bitola dianteira varia de 1,027 a 1,081 e o entre-eixos de 1,132 a 1,175. Use sempre o `rig.json` de cada kart.

| Kart | Entre-eixos | Bitola diant. / tras. | Raio roda diant. / tras. | Largura pneu diant. / tras. | Altura (bbox Y) |
|---|---|---|---|---|---|
| cortex | 1,1379 | 1,0811 / 1,0605 | 0,207 / 0,224 | 0,24 / 0,26 | 0,889 |
| tiny | 1,1323 | 1,0428 / 1,0153 | 0,209 / 0,224 | 0,24 / 0,27 | 0,881 |
| coco | 1,1531 | 1,0764 / 1,0528 | 0,207 / 0,226 | 0,24 / 0,26 | 0,887 |
| ngin | 1,1747 | 1,0736 / 1,0430 | 0,208 / 0,230 | 0,24 / 0,26 | 0,890 |
| dingo | 1,1396 | 1,0659 / 1,0344 | 0,206 / 0,226 | 0,23 / 0,26 | 0,891 |
| polar | 1,1553 | 1,0272 / 1,0030 | 0,206 / 0,226 | 0,24 / 0,26 | 0,898 |
| pura | 1,1429 | 1,0376 / 1,0013 | 0,203 / 0,222 | 0,23 / 0,26 | 0,876 |

| Kart | Volante: centro (x, y, z) | Volante: eixo | Raio do aro | Quadril (x, y, z) | Assento y | Encosto | Largura interna | Pedal esq. (x, y, z) | Vão coxa–aro |
|---|---|---|---|---|---|---|---|---|---|
| cortex | 0 / 0,5817 / 0,2504 | 0 / 0,4597 / −0,8881 | 0,1320 | 0 / 0,3764 / −0,1217 | 0,2864 | 33,9° | 0,281 | 0,1450 / 0,2608 / 0,3922 | 0,178 |
| tiny | 0 / 0,5757 / 0,2557 | 0 / 0,4563 / −0,8898 | 0,1296 | 0 / 0,3849 / −0,1126 | 0,2949 | 37,5° | 0,262 | 0,1365 / 0,2722 / 0,3903 | 0,166 |
| coco | 0 / 0,5748 / 0,2430 | 0 / 0,4488 / −0,8936 | 0,1341 | 0 / 0,3815 / −0,1256 | 0,2915 | 35,2° | 0,268 | 0,1332 / 0,2666 / 0,3899 | 0,163 |
| ngin | 0 / 0,5840 / 0,2654 | 0 / 0,4850 / −0,8745 | 0,1302 | 0 / 0,3864 / −0,1243 | 0,2964 | 30,8° | 0,288 | 0,1214 / 0,2558 / 0,3828 | 0,174 |
| dingo | 0 / 0,5793 / 0,2548 | 0 / 0,4690 / −0,8832 | 0,1314 | 0 / 0,3849 / −0,1272 | 0,2949 | 35,0° | 0,267 | 0,1343 / 0,2503 / 0,3687 | 0,168 |
| polar | 0 / 0,5840 / 0,2787 | 0 / 0,4209 / −0,9071 | 0,1292 | 0 / 0,3868 / −0,0978 | 0,2968 | 35,9° | 0,258 | 0,1339 / 0,2647 / 0,4103 | 0,170 |
| pura | 0 / 0,5732 / 0,2699 | 0 / 0,4443 / −0,8959 | 0,1311 | 0 / 0,3660 / −0,1090 | 0,2760 | 34,4° | 0,253 | 0,1295 / 0,2470 / 0,3839 | 0,180 |

O pedal direito é praticamente o espelho do esquerdo (diferença ≤ 0,005 em x). Todos os karts têm pedais no modelo e a coluna do volante descendo pelo centro, como no kart01.

## 5. Materiais

Mesmas 11 classes do kart01, com o metálico reduzido nos karts novos porque o jogo só tem um céu procedural como ambiente:

| Classe | kart01 | karts novos |
|---|---|---|
| 3 — metal claro polido (escapes, blower, borda do aro) | 0,90 | **0,72** |
| 4 — metal fundido (motor) | 0,90 | **0,68** |
| 5 — metal escuro pintado (chassi, suspensão, cubos) | 0,70 | **0,60** |

Rugosidade, clearcoat e sheen não mudaram. Adaptação por pintura:

| Kart | Pintura | Matizes detectados | Exceção em `kartcfg.py` |
|---|---|---|---|
| cortex | vermelho + faixas amarelas | 348°–12°, 36° | — (vermelho longe das carenagens continua "molas/braços") |
| tiny | verde + amarelo | 36°–48°, 72°–120° | — |
| coco | roxo + rosa | 264°–288°, 324° | — |
| ngin | branco/preto + faixas vermelha e amarela | 0°–48° | preto dentro das carenagens = pintura; raio mínimo do aro 0,60 (aros pretos) |
| dingo | amarelo-oliva | 36°–60° | banco de couro marrom forçado a "vinil/couro"; raio mínimo do aro 0,60 |
| polar | azul-petróleo + branco | 180°–192° | — |
| pura | roxo + dourado | 252°–276°, 24°–36° | — |

Painéis e faixas brancos contam como pintura quando caem onde o kart01 tem carenagem.

## 6. Defeitos e limitações

Valem os do kart01 (R01.06, seção 7): LOD3 com rodas e volante facetados e distorção da pintura no bico; leve ondulação das faixas no LOD2; normal map assado para o LOD0 e reutilizado nos outros; basecolor com iluminação embutida; clearcoat/sheen só no `_fx.jpg`; eixo das rodas com inclinação estimada de até ~3° não corrigida. Específicos deste lote:

1. **ngin — UV fora de [0,1] (corrigido):** um canto de face do `body` no LOD3 ficou com u = 1,0012 (5 texels fora do atlas) depois da reprojeção de UV. O exportador agora prende os UVs a [0,1]; o ngin foi reexportado e validado.
2. **Fenda de corte nas rodas traseiras (não corrigido):** em `wheel_rr` do cortex, `wheel_rl` e `wheel_rr` do coco e `wheel_rl` do dingo o corte do cubo ficou sem tampa: sobram laços de aresta aberta (cortex 230 arestas, coco 330 e 306, dingo 200 no MASTER; 154 / 324 / 307 / 193 no LOD0). Ficam no miolo do cubo, do lado de dentro da roda, encostados no toco do eixo do corpo; não aparecem em nenhuma das folhas. Corrigir exige refazer o corte, os LODs e o bake desses três karts.
3. **Fatia do eixo traseiro gira com a roda:** nos mesmos casos uma fatia do flange do eixo (160–830 vértices no MASTER) ficou na roda. No cortex, coco e ngin o plano de corte traseiro está 0,7–1,9 cm para dentro da face interna do pneu (0,5 cm no kart01).
4. **Classificação de materiais:**
   - ngin: a borda das áreas de pintura preta segue os voxels de 2 cm do mapa do kart01 (serrilhado visível só na folha de classes); grelhas escuras dentro das carenagens também viram pintura brilhante.
   - cortex: molas e braços vermelhos colados às carenagens podem ser lidos como pintura.
   - coco e polar: a grade traseira pintada de vermelho é classificada como "metal pintado colorido" (correto, mas diferente do kart01, onde é metal escuro).
   - geral: o mapa de carenagens vem do kart01, e os karts diferem alguns centímetros entre si; nas bordas das carenagens tubos escuros podem virar "plástico".
5. **Aros:** no cortex (`fl`) e polar (`fr`) o raio do aro bateu no limite superior (0,72 do raio da roda; pura `fl` ficou em 0,71), então uma faixa do flanco do pneu junto ao aro pode ficar como metal escuro.
6. **Chão:** o ponto mais baixo fica entre −0,0002 e +0,0046 (pura e polar os mais altos), porque o raio da roda é ajustado por círculo e os pneus não são perfeitamente redondos.
7. **Folha `04_rig_marcadores.jpg` do pura:** na vista dos pedais o cone do marcador do quadril cobre o centro da imagem; é só o render, as medidas estão coerentes com os outros karts.
8. **Dependência do kart01:** `kart01_prior.npz` foi gerado de `assets_hd/kart01/working/` e fica junto dos scripts; só é preciso regerá-lo se a classificação do kart01 mudar.

## 7. Verificação

Validação automática (`11_validate.py`) aprovada nos 7: nomes e transformações dos nós, pivôs iguais ao `rig.json`, atributos presentes e válidos, UV em [0,1], sem imagens nos LODs, 3 imagens no `view`, triângulos dentro das faixas novas, comprimento 2,0, pivô das rodas no centro da banda de rodagem, tamanhos das texturas.

Conferido visualmente:

| Kart | Peças (01, 02) | Rig (04) | Classes (09) | PBR (05) | Articulação (07) | LODs (03) |
|---|---|---|---|---|---|---|
| cortex | sim | sim | sim | sim | sim | vista 3/4 |
| tiny | sim | sim | sim | sim | sim | não |
| coco | sim | sim | sim | sim | sim | não |
| ngin | sim | sim | sim (`_r3`) | sim (`_r3`) | sim (1ª versão) | não |
| dingo | sim | sim | sim (`_r3`) | sim (`_r3`) | sim (1ª versão) | não |
| polar | sim | sim | sim | sim | sim | não |
| pura | sim | sim (ver item 7) | sim | sim | sim | não |

Fora do cortex, as folhas foram vistas reduzidas (montagem a ~50%). As folhas `06`, `08` e `10` e as de LOD (`03`) dos karts que não o cortex foram geradas mas não abertas.

## 8. Regravações depois do primeiro READY

- **ngin:** falhou na primeira validação; reexportado (UV), depois ORM/FX e `view.glb` regravados duas vezes (pintura preta; raio do aro). GLBs de LOD e `rig.json` iguais em geometria e medidas.
- **dingo:** ORM/FX, `view.glb`, `.blend` e os GLBs reexportados duas vezes (banco marrom lido como pintura; aro lido como borracha). Geometria, UVs, normal map, basecolor e `rig.json` não mudaram; o `READY` ficou ausente por ~3 min em cada vez.
- cortex, tiny, coco, polar e pura não foram regravados.

Nesses dois karts as folhas 05–10 válidas são as `_r3`; as anteriores foram apagadas.
