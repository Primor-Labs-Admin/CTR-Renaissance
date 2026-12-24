# R02 — Tiny Tiger: preparação, rig e animação (piloto de kart em tempo real)

Data: 22/12/2026 · Ferramentas: Blender 5.3.1 headless + Python (sem rede, sem auto-rigger externo) · Projeto: CTR Renaissance

## 1. Resumo

O modelo Hi3D do Tiny (961 mil triângulos) foi limpo, reduzido a 4 LODs, recebeu texturas PBR, esqueleto de 36 juntas, pesos e os 20 clipes. Os GLBs de runtime foram exportados e conferidos por reimportação; a validação terminou sem erros e o `READY` foi criado por último.

**Kart provisório:** o Tiny está sentado no kart01 (`kart_reference.source = "kart01 provisório"`). Quando existir o kart dele, refaça só assento + animações + export com:

```
bash blender/scripts/tiny/run_pipeline.sh 08 assets_hd/kart_tiny/runtime/kart_tiny_rig.json
```

Esse comando foi testado com o caminho do kart01 (54 s, sem os mp4). Com outro kart ele não foi testado, porque esse kart ainda não existe.

**Escala:** `character_scale_applied = 1.50` (o Crash usa 1,65). Altura em pé 1,393; ombreiras a ±0,46 na pose sentada, contra ±0,62 de meia largura do kart. Ele continua lendo como o grandalhão e os ombros não cobrem as rodas.

## 2. Arquivos entregues

| Caminho | Conteúdo |
|---|---|
| `assets_hd/tiny/runtime/tiny_lod0.glb` … `tiny_lod3.glb` | Malha com skin, 1 primitiva, material `tiny` sem texturas, sem imagens embutidas |
| `assets_hd/tiny/runtime/tiny_anims.glb` | Só esqueleto + skin + 20 clipes; sem malha |
| `assets_hd/tiny/runtime/tiny_view.glb` | LOD0 + texturas embutidas (basecolor 4k, normal 2k, ORM 2k) + 20 clipes |
| `assets_hd/tiny/runtime/tiny_rig.json` | Mesmas chaves do `crash_rig.json`, na mesma ordem |
| `assets_hd/tiny/runtime/READY` | Vazio, criado por último, só se a validação passa |
| `assets_hd/tiny/textures/` | `tiny_basecolor.jpg`, `tiny_normal.png`, `tiny_orm.jpg` (cada um com `_2k`) e `tiny_fx.jpg` |
| `blender/tiny_prepared.blend` | Coleções MASTER, LOD0..LOD3, RIG, CTRL, REF_KART; 20 ações; texto `LEIA-ME` |
| `blender/scripts/tiny/` | Pipeline completo; `run_pipeline.sh [etapa] [kart_rig.json]` |
| `evidence/tiny/` | Renders de conferência e folhas de contato dos 20 clipes |
| `assets_hd/tiny/working/` | Relatórios JSON (limpeza, LODs, pesos, classes, colisões, validação) e bakes |

Os estágios `blender/tiny_{master,lods,rig,skinned,seated,anim}.blend` ficam como intermediários do pipeline.

## 3. Geometria

- Original: 489.039 vértices, 961.406 triângulos, 16.516 arestas de borda, 77 ilhas.
- Depois da solda e limpeza: 961.046 triângulos, 1 ilha, 0 bordas.
- Altura nativa 0,929; olha para −Y no Blender. Pernas curtas (coxa 0,18 e canela 0,22 já na escala 1,5) e braços longos (0,27 + 0,24).

| LOD | Triângulos | Faixa pedida | Manifold |
|---|---|---|---|
| LOD0 | 90.000 | 60–100 mil | sim |
| LOD1 | 40.000 | 25–45 mil | sim |
| LOD2 | 15.000 | 8–18 mil | sim |
| LOD3 | 5.600 | 3–6 mil | sim |

## 4. Texturas

17 classes de material pintadas por região (pelo, pelo curto, mão, tecido, jeans, couro, metal, ombreira, metal da ombreira, bota, sola e outras), cada uma com rugosidade, metal, fuzz e clearcoat próprios. ORM: R = AO, G = rugosidade, B = metal. Normal em convenção OpenGL (+Y). FX: R = fuzz, G = clearcoat.

## 5. Esqueleto (36 juntas, limite 96)

`root, pelvis, spine, chest, neck, head, ear_l/r` e, por lado, `clavicle, pauldron, upperarm, forearm, hand, thumb1, thumb2, fingers1, fingers2, grip, thigh, shin, foot, toe`.

- Todas as juntas obrigatórias têm os nomes do Crash.
- `pauldron_l/r` é filho da clavícula e leva a placa rígida da ombreira com os espinhos. Nas animações ele acompanha uma fração do balanço do braço (20 % no geral, até 50 % com os braços erguidos).
- `fingers1/2` é um bloco único para os quatro dedos, que no modelo vêm colados e já curvados em garra.
- Sem `jaw`, olhos, sobrancelhas ou cabelo: boca, dentes, língua e olhos são fundidos na malha única.

## 6. Pesos

- Máximo de 4 influências por vértice em todos os LODs; somas entre 0,9999998 e 1,0000001; 33 ossos com peso (`root` e os dois `grip` não deformam).
- Peças rígidas por classe de material: ombreiras → `pauldron`, braçadeiras → `forearm`, joelheiras → `shin`, fivela → `pelvis`, sola → `foot`/`toe`.
- Corrigido durante o trabalho: a moldura interna das ombreiras estava presa à cabeça e esticava uma "lona" escura quando o braço subia. Agora a máscara das ombreiras é calculada antes da cabeça.

## 7. Animações (30 fps, FK bakeado)

20 clipes: `sit_idle, steer_left, steer_right, accel, brake, drift_left, drift_right, turbo, jump, fall, land, hit, spin, recover, victory, defeat, present, stand_idle, stand_victory, stand_defeat`.

- Loops (`sit_idle, turbo, spin, victory, defeat, present, stand_*`): a última chave repete a primeira.
- Poses de 1 quadro (`steer_*, accel, brake, drift_*, jump, fall`): 2 chaves idênticas.
- Canais: rotação em todas as juntas; translação só em `root` e `pelvis`.
- Erro máximo de IK no bake: 0,06 mm.
- Batente do volante: **70°** (`steering.full_lock_deg`), não os 80° do Crash. A 80° a mão de baixo não alcançava a pega.
- Corrigido durante o trabalho: o polo da IK dos cotovelos estava invertido para o braço quase reto do Tiny. A torção do punho no `sit_idle` caiu de cerca de 100° para 7°.
- `stand_*`: pés no chão e centrados na origem (z mínimo 0,0002; centro dos pés em x = 0,000).

## 8. Pose sentada e o que atravessa o quê (kart01)

- Pelve cerca de 2 cm acima da almofada, porque o quadril é mais largo que o banco.
- Mãos nas pegas: osso `grip` a 0,02 mm do ponto de pega do JSON.
- Pés dentro do poço, planta apoiada na face do pedal, inclinados 36° com a biqueira para cima: a bota (0,37) é mais comprida que o poço do kart01 (cerca de 0,30).

Interseções medidas em `sit_idle` (`working/collision_report.json`):

| Parte | Contra | Profundidade |
|---|---|---|
| Biqueira direita | carroceria/pedal | 42 mm (49 mm em `accel` e `turbo`) |
| Biqueira esquerda | carroceria/pedal | 9 mm |
| Pés | parede do poço | 3–6 mm |
| Polegares e dedos | aro do volante | 5–9 mm |
| Coxa direita | carroceria | 48 mm segundo o medidor |

A coxa direita não aparece atravessando nada nos renders e o lado esquerdo, simétrico, não é acusado; trato como provável falso positivo do medidor, mas não confirmei a causa. Em poses extremas há mais contato: dedos e mão no aro em `drift_*` e `spin` (até 44 mm) e tronco na carroceria em `spin`, `victory` e `present` (38–48 mm).

## 9. Validação

- `11_validate.py`: 0 erros. Confere faixas de triângulos, mesmo esqueleto nos 6 GLBs, ≤4 influências, pesos normalizados, ausência de imagens nos LODs, os 20 nomes de clipe, chaves do JSON contra o `crash_rig.json` e pés no chão no `stand_idle`.
- Reimportação dos 4 LODs no Blender: contagens, 36 ossos e ≤4 grupos por vértice conferem.
- LOD1 reimportado com `tiny_anims.glb`, comparado ao `.blend` em 6 poses: desvio máximo abaixo de 0,001 mm.
- `tiny_view.glb` reimportado: 90.000 triângulos, 20 ações, 3 imagens.

Como no Crash, a malha dos GLBs está na pose de ligação em pé (altura 1,393); a pose sentada vem dos clipes e de `seated_rest` no JSON.

## 10. Defeitos conhecidos

1. **Mãos grandes demais para o volante do kart01.** As braçadeiras quase se tocam diante do peito e dedos e polegares entram 5–9 mm no aro.
2. **Biqueira direita atravessa a carroceria/pedal em 42–49 mm**; a esquerda, 9 mm. O poço do kart01 é curto para a bota.
3. **Batente de 70°** em vez de 80°.
4. **Dedos em bloco**: não há dedos individuais; a mão não abre de verdade em `victory` e `present`.
5. **Sem mandíbula nem olhos**: a expressão é fixa (boca aberta com os dentes à mostra).
6. **Torção do punho alta em alguns clipes**: 82–87° em `steer_*` e `victory`, 72° em `present`. A braçadeira é rígida, então a torção se concentra no punho.
7. **Axila com sombra esticada** no `stand_victory` visto de lado.
8. **Listras do pelo dentro da zona da braçadeira** foram classificadas como couro; as garras quase não aparecem no mapa de classes.
9. **Sem mp4** em `evidence/tiny/`: só folhas de contato. O `run_pipeline.sh` gera os vídeos por padrão; rodei com `MP4=0`.

## 11. O que foi conferido olhando imagens

- Comparação dos LODs, mapa de classes e texturas contra o original.
- Esqueleto sobre a malha e folha de amplitude de movimento (`07_rom_LOD1.jpg`): ombreiras rígidas, cotovelos, punhos, joelhos e cabeça.
- Sentado em 6 ângulos e closes de mãos, pés, quadril e ombros (`08_sentado_closeups.jpg`, `08_victory_closeups.jpg`).
- Folhas de contato de `sit_idle, steer_left, accel, brake, drift_left, drift_right, jump, fall, land, hit, recover, turbo, spin, victory, defeat, present` e dos três `stand_*`.
- Reimportação do LOD1 com animações e do `tiny_view.glb`.

Não olhei a folha de `steer_right` (é o espelho de `steer_left`) nem os LOD2/LOD3 animados; esses foram conferidos só por números.
