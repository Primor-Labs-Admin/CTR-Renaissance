# R04 — Polar: preparação, rig e animação (piloto de kart em tempo real)

Data: 22/12/2026 · Ferramentas: Blender 5.3.1 headless + Python (sem rede, sem auto-rigger externo) · Projeto: CTR Renaissance

## 1. Resumo

O modelo Hi3D do Polar (filhote de urso polar, 629 mil triângulos, malha única, pose em A, sem armadura) foi limpo, reduzido a 4 LODs, recebeu texturas PBR, esqueleto de 46 juntas, pesos e os 20 clipes com os mesmos nomes do Crash/Cortex. Os GLBs foram exportados já sentados no espaço do kart, validados (`ERRORS []`), reimportados, e o `READY` foi criado por último.

**Kart:** a versão final está sentada no kart próprio, `assets_hd/kart_polar/runtime/kart_polar_rig.json` (+ `kart_polar_lod1.glb` como geometria de referência). O `polar_rig.json` registra `kart_reference.source = "kart_polar"`. Para refazer só assento + animações + export:

```
bash blender/scripts/polar/run_pipeline.sh 08 assets_hd/kart_polar/runtime/kart_polar_rig.json
```

Sem o 2º argumento o script usa o `kart_polar` se o `rig.json` e o `READY` dele existirem, e o `kart01` caso contrário. O pipeline 08→12 foi executado inteiro duas vezes: primeiro com o kart01 (provisório), depois com o `kart_polar` (resultado entregue).

## 2. Arquivos entregues

| Caminho | Conteúdo |
|---|---|
| `assets_hd/polar/runtime/polar_lod0.glb` … `polar_lod3.glb` | Malha com skin, 1 primitiva, mesmo esqueleto de 46 juntas, sem texturas |
| `assets_hd/polar/runtime/polar_anims.glb` | Só esqueleto + 20 clipes |
| `assets_hd/polar/runtime/polar_view.glb` | LOD0 + texturas embutidas (basecolor 4k, normal 2k, ORM 2k) + 20 clipes |
| `assets_hd/polar/runtime/polar_rig.json` | Mesmas chaves do `cortex_rig.json` (diferenças na seção 7) |
| `assets_hd/polar/runtime/READY` | Vazio, criado por último, só se a validação passa |
| `assets_hd/polar/textures/` | `polar_basecolor.jpg` (+`_2k`), `polar_normal.png` (+`_2k`), `polar_orm.jpg` (+`_2k`), `polar_fx.jpg` |
| `blender/polar_prepared.blend` | Coleções MASTER, LOD0..LOD3, RIG, CTRL, REF_KART; 20 ações |
| `blender/scripts/polar/` | Pipeline completo; `run_pipeline.sh [etapa] [kart_rig.json]` |
| `evidence/polar/` | Renders de conferência, folhas de contato e mp4 dos 20 clipes |
| `assets_hd/polar/working/` | Relatórios JSON (limpeza, LODs, pesos, assento, colisões, validação) e bakes |

Intermediários `blender/polar_{master,lods,rig,skinned,seated,anim}.blend` ficam como estágios do pipeline. Não alterei scripts nem assets de outros personagens/karts, nem `source/`; não usei git.

Observação: `assets_hd/polar/textures/polar_basecolor_toon.jpg` e `_toon_2k.jpg` (13:33) e `blender/kart_polar_prepared.blend` **não** foram criados por este pipeline; apareceram durante o trabalho e não os toquei.

## 3. Geometria

- Original: 629.192 triângulos, 53 ilhas (blocos com costuras), textura base 4096².
- MASTER: 314.529 vértices, **629.066 triângulos**, 1 ilha, 0 arestas de borda. Removidos 2 detritos (64 e 10 faces), 100 faces degeneradas e 1 aba solta; micro-furos fechados.
- Escala aplicada: **1,62** → altura em pé **1,4889** (nativa 0,9191). Um pouco menor que o Crash (1,50) e bem menor que o Cortex (1,65), compatível com um filhote, mas o suficiente para os braços curtos alcançarem o volante.

| LOD | Triângulos | Vértices no GLB | Tamanho | Faixa pedida |
|---|---|---|---|---|
| LOD0 | 90.000 | 47.792 | 3,8 MB | 60–100k |
| LOD1 | 40.000 | 21.998 | 1,8 MB | 25–45k |
| LOD2 | 15.000 | 8.805 | 0,7 MB | 8–18k |
| LOD3 | 5.600 | 3.640 | 0,3 MB | 3–6k |

Todos os LODs são manifold (0 arestas não-manifold). Decimação ponderada: rosto, orelhas, patas/garras e as articulações (ombros, cotovelos, virilha, joelhos) guardam mais triângulos; cabeça ≈ 22%, mãos ≈ 14–15%, pés ≈ 15% dos triângulos em todos os níveis (`evidence/polar/03_lod_compare.jpg`, `03_lod_wire.jpg`).

## 4. Texturas

Normal 4k e AO 2k assados do MASTER para o LOD0. ORM e FX gerados por 16 classes de material separadas por cor + posição 3D: pelo, pelo escuro (sobrancelhas), colete, frisos do colete, luva, jeans, frisos de borracha, tênis, sola, metal (zíper, fivela, medalha), olho, dentes, focinho, boca, pele (interior das orelhas, almofadas das patas) e garras. O pelo é o que tem mais sheen (FX R) e rugosidade alta; olhos e focinho têm clearcoat; jeans é fosco. Conferido em `05_texturas_pbr_vs_master.jpg` e `05_texturas_canais.jpg`. Depois da primeira prévia reduzi o clearcoat de luvas, colete e tênis, que estavam brilhantes demais; a folha em `evidence/` foi regerada com os mapas finais e conferida.

## 5. Esqueleto e pesos

46 juntas (limite 96), no máximo 4 influências por vértice, somas = 1. Conjunto básico com os mesmos nomes do Crash/Cortex (root, pelvis, spine, chest, neck, head, clavicle, upperarm, forearm, hand, grip, thigh, shin, foot, toe). Próprias do Polar:

- `ear_l` / `ear_r`: orelhas redondas, com movimento secundário em todos os clipes (atraso, tiques rápidos assimétricos, caídas na derrota).
- `hair`: tufo de pelo no alto da cabeça.
- `jaw`: mandíbula. A boca do modelo é esculpida entreaberta; a junta abre até ~16° e fecha até ~6°. Usada para expressão (boca aberta em turbo/pulo/vitória, fechada na derrota).
- `brow_l` / `brow_r`: sobrancelhas (translação).
- Dedos: `thumb`, `index`, `middle`, `ring` (2 ossos cada). A pata tem **3 dedos grossos + polegar**, não 4; não há `pinky`.
- **Sem rabo:** o modelo não tem rabo visível (a calça cobre), então não há osso de rabo.
- Sem ossos de olho (olhos esculpidos na malha única).

Anatomia: braços e pernas curtos (braço 0,10 + antebraço 0,10; coxa 0,10 + canela 0,09 em unidades nativas), pescoço curto escondido pela gola. Pesos: bone heat no LOD0, cabeça rígida por classe de material, tênis rígidos, colete preso ao tronco (o braço puxa só 35% da cava), difusão larga em ombros/axilas e virilha para as dobras ficarem suaves e manterem volume. Teste de amplitude em `evidence/polar/07_rom_LOD1.jpg` (conferido: braços à frente/acima, sentado 90/90, cabeça, punhos, mandíbula e orelhas).

## 6. Animações

20 clipes, 30 fps, nomes exatos: `sit_idle` (60), `steer_left/right`, `accel`, `brake`, `drift_left/right`, `jump`, `fall` (poses de 1 quadro, 2 chaves), `turbo` (30), `land` (12), `hit` (20), `spin` (30), `recover` (20), `victory` (60), `defeat` (60), `present` (90), `stand_idle` (60), `stand_victory` (90), `stand_defeat` (60). Loops fecham (validado).

Adaptações ao Polar:

- **Alcance do volante:** os braços não chegavam às pegas com o tronco reclinado (faltavam até 12 cm). O script passou a ter um "assistente de alcance" que, quadro a quadro, inclina coluna/peito, avança a clavícula do lado que falta e gira o peito até a mão chegar; a cabeça compensa para continuar olhando à frente. Erro final de IK das mãos < 1 mm em todos os clipes. O resultado é um urso debruçado sobre o volante.
- **Batente do volante: 65°** (Crash/Cortex usam 80°). Com 80° a mão de cima ficava fora de alcance sem dobrar demais o tronco. O valor está em `steering.full_lock_deg`; **o motor precisa ler esse campo** em vez de assumir 80.
- **Pés:** o tênis (0,39 de comprimento) é maior que o espaço livre do assoalho, então o calcanhar fica logo à frente da almofada e a sola inclinada 28° com a ponta para cima, na direção dos pedais; joelhos abertos.
- Vitória com as patas ao lado da cabeça, boca aberta; derrota com orelhas caídas e boca fechada; aceno no `present`.

Conferi as folhas de contato dos clipes na passagem com o kart01 (todos) e, com o `kart_polar`, revi em 6 ângulos `sit_idle` e `steer_right`, mais a folha de reimportação (`sit_idle`, `victory`, `steer_left`, `stand_victory`). As folhas dos demais clipes foram regeneradas sobre o `kart_polar` mas **não as reabri uma a uma**. Os mp4 foram gerados e não assistidos.

## 7. `polar_rig.json`

Mesmas chaves do `cortex_rig.json`. Diferenças de conteúdo:

- `optional_bones`: `jaw`, `ear_l`, `ear_r` verdadeiros; `hair_l`/`hair_r` falsos; entra `tail: false` e `tail_note`; `fingers` tem 4 nomes (sem `pinky`).
- `steering.full_lock_deg`: 65.

Valores principais (espaço glTF do kart): `character_scale_applied` 1,62; `standing_height` 1,4889; `steering.wheel_center` (0, 0,58405, 0,27866); `grip_rest_l/r` (±0,15568, 0,62845, 0,27518); `full_lock_deg` 65; `joint_count` 46.

## 8. Validação

- `11_validate.py`: `ERRORS []`; os 4 LODs, o `anims` e o `view` têm o mesmo esqueleto; 20 animações com os nomes esperados.
- Reimportação do LOD1 + clipes em cena limpa: diferença máxima para o .blend de 2,5e-6.
- Repouso exportado × bake: diferença máxima 1,2e-7.
- `polar_view.glb` reimportado e renderizado (`12_view_glb_reimport.jpg`, conferido): texturas e clipes (`present`, `stand_victory`) corretos.

## 9. Defeitos conhecidos (kart_polar)

1. **Postura debruçada.** Para alcançar o volante o tronco fica bem inclinado à frente em todos os clipes sentados, mais ainda em `steer_*`. É consequência direta dos braços curtos.
2. **Pernas muito dobradas, joelhos altos e abertos.** Com o assoalho do `kart_polar` (y = 0,176) os pés ficam altos e perto do banco; a pose é de "sapo". A coluna de direção passa entre as pernas.
3. **Coxas × banco: ~30–35 mm** de penetração nas laterais do banco em todos os clipes sentados (quadril mais largo que o vão de 0,258).
4. **Pés × carroceria: ~20 mm** nas bordas externas dos tênis; `toe_l` acusa ~46 mm de forma constante, só no pé esquerdo — não investiguei essa assimetria no `kart_polar` (no kart01 um caso parecido era a ponta do pé encostando no bloco do pedal).
5. **Mãos × volante:** o teste acusa 37–49 mm em `thumb1_l`, `index2_r` e, em `brake`/`land`/`defeat`, no `spine`. Parte é falso positivo conhecido nos raios do volante; **não separei o que é real**, e esses números pioraram em relação ao kart01 (lá eram ≤ 20 mm). Nas imagens de `sit_idle`/`steer_right` as patas fecham sobre o aro sem defeito evidente, mas o tronco pode estar encostando no volante nas poses mais inclinadas.
6. **Dedos:** os 3 dedos dobram com mistura suave entre eles; o fechamento em torno do aro é aproximado.
7. **Mandíbula:** ao fechar (ângulo negativo) o lábio superior acompanha um pouco; por isso o fechamento foi limitado a 6°.
8. **Cinto** classificado como jeans (não como couro) nos mapas de material.

## 10. Reprodução

```
bash blender/scripts/polar/run_pipeline.sh            # tudo, a partir do GLB original
bash blender/scripts/polar/run_pipeline.sh 08         # só assento + animações + exports (kart_polar se pronto; senão kart01)
bash blender/scripts/polar/run_pipeline.sh 08 <kart_rig.json>
```

Ajustes finos por variável de ambiente nas etapas 08/09: `CHAR_SCALE` (1,62), `PEL_DY` (−0,09), `PEL_DZ` (0,04), `FOOT_X` (0,118), `FOOT_YAW` (4), `FOOT_PITCH` (−28), `LEG_EXT` (0,90), `FULL_LOCK` (65), `HEEL_GAP` (0,008). O script apaga o `READY` no início e só o recria se a validação passar. A etapa 08→12 levou ~7 min com a máquina livre e mais de 10 min com ela carregada.
