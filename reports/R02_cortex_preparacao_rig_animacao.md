# R02 — Dr. Neo Cortex: preparação, rig e animação (piloto de kart em tempo real)

Data: 22/12/2026 · Ferramentas: Blender 5.3.1 headless + Python (sem rede, sem auto-rigger externo) · Projeto: CTR Renaissance

## 1. Resumo

O modelo Hi3D do Cortex (591 mil triângulos, malha única, pose em A, sem armadura) foi limpo, reduzido a 4 LODs, recebeu texturas PBR, esqueleto de 49 juntas, pesos e os mesmos 20 clipes do Crash. Os GLBs foram exportados no espaço do kart, validados (`ERRORS []`) e reimportados; o `READY` foi criado por último.

**Kart provisório:** o kart do Cortex não existe ainda. Ele está sentado no `kart01` (kart do Crash), lido de `assets_hd/kart01/runtime/kart01_rig.json` + `kart01_lod1.glb`. O `cortex_rig.json` registra `kart_reference.source = "kart01 provisório"`. Para trocar de kart, só a etapa de assento/animação/exportação precisa ser refeita:

```
bash blender/scripts/cortex/run_pipeline.sh 08 assets_hd/kart_cortex/runtime/kart_cortex_rig.json
```

O `<prefixo>_lod1.glb` do mesmo diretório é usado como geometria de referência. Testei a etapa 08 com uma cópia do kart01 renomeada para `kart_cortex_*` (carregou e gravou `kart_source = kart_cortex`); o pipeline completo 08→12 só foi executado com o kart01.

## 2. Arquivos entregues

| Caminho | Conteúdo |
|---|---|
| `assets_hd/cortex/runtime/cortex_lod0.glb` … `cortex_lod3.glb` | Malha com skin, 1 primitiva, mesmo esqueleto de 49 juntas |
| `assets_hd/cortex/runtime/cortex_anims.glb` | Só esqueleto + 20 clipes |
| `assets_hd/cortex/runtime/cortex_view.glb` | LOD0 + texturas embutidas (basecolor 4k, normal 2k, ORM 2k) + 20 clipes |
| `assets_hd/cortex/runtime/cortex_rig.json` | Mesmas chaves do `crash_rig.json` (diferenças na seção 7) |
| `assets_hd/cortex/runtime/READY` | Vazio, criado por último, só se a validação passa |
| `assets_hd/cortex/textures/` | `cortex_basecolor.jpg` (+`_2k`), `cortex_normal.png` (+`_2k`), `cortex_orm.jpg` (+`_2k`), `cortex_fx.jpg` |
| `blender/cortex_prepared.blend` | Coleções MASTER, LOD0..LOD3, RIG, CTRL, REF_KART; 20 ações (reaberto e conferido) |
| `blender/scripts/cortex/` | Pipeline completo; `run_pipeline.sh [etapa] [kart_rig.json]` |
| `evidence/cortex/` | Renders de conferência, folha de contato e mp4 dos 20 clipes |
| `assets_hd/cortex/working/` | Relatórios JSON (limpeza, LODs, pesos, assento, colisões, validação) e bakes |

Intermediários `blender/cortex_{master,lods,rig,skinned,seated,anim}.blend` ficam como estágios do pipeline. Nada em `blender/scripts/crash/`, `assets_hd/crash/` ou `source/` foi alterado; nenhum comando git de escrita foi usado.

## 3. Geometria

- Original: 591.058 triângulos, 1 malha, textura base 4096².
- MASTER: 292.663 vértices, **585.322 triângulos**, 1 ilha, 0 arestas de borda. Três bolhas internas totalmente fechadas foram removidas.
- Escala aplicada: **1,80** → altura em pé **1,6515** (nativa 0,9175, até a ponta do topete). Escolhida para ele caber como o Crash: ombros acima do encosto, mãos no volante, pés no assoalho.

| LOD | Triângulos | Vértices no GLB | Tamanho | Faixa pedida |
|---|---|---|---|---|
| LOD0 | 90.000 | 47.805 | 3,8 MB | 60–100k |
| LOD1 | 40.000 | 22.047 | 1,8 MB | 25–45k |
| LOD2 | 15.000 | 8.929 | 0,7 MB | 8–18k |
| LOD3 | 5.600 | 3.680 | 0,3 MB | 3–6k |

Todos os LODs são manifold. A decimação preserva mais cabeça, mãos e botas (`evidence/cortex/03_lod_compare.jpg`).

## 4. Texturas

Normal 4k e AO 2k assados do MASTER para o LOD0; ORM e FX gerados por 12 classes de material (pele, cabelo, jaleco, friso, couro, camisa, almofada da luva, bota, sola, metal, olho, dente) separadas por cor e por zonas medidas. Conferido em `05_texturas_pbr_vs_master.jpg`: cor e relevo batem com o MASTER.

## 5. Esqueleto e pesos

49 juntas (limite 96), no máximo 4 influências por vértice, somas = 1. O conjunto básico tem os mesmos nomes do Crash. Opcionais do Cortex:

- `hair` = topete; `hair_l` / `hair_r` = tufos laterais (fazem o papel das orelhas do Crash nas animações); `brow_l` / `brow_r`.
- Dedos: `thumb`, `index`, `middle`, `ring`, `pinky` (2 ossos cada). A luva tem os 4 dedos colados; os pesos se misturam pela largura da mão.
- Sem `jaw`, olhos ou orelhas: boca e olhos são esculpidos na malha única.

Pesos: bone heat no LOD0, cabeça rígida por classe de material, botas rígidas, e uma regra própria para a saia do jaleco (pelve em cima, divisão coxa esquerda/direita abaixo, painel traseiro com parte da pelve) para ela acompanhar as pernas ao sentar. Teste de amplitude em `07_rom_LOD1.jpg`.

## 6. Animações

20 clipes, nomes idênticos aos do Crash, 30 fps: `sit_idle` (60), `steer_left/right`, `accel`, `brake`, `drift_left/right`, `jump`, `fall` (poses de 1 quadro, 2 chaves), `turbo` (30), `land` (12), `hit` (20), `spin` (30), `recover` (20), `victory` (60), `defeat` (60), `present` (90), `stand_idle` (60), `stand_victory` (90), `stand_defeat` (60).

Adaptações ao Cortex: a cabeça é enorme e os braços são curtos, então em `victory`/`stand_victory` os punhos sobem ao lado da cabeça, não acima dela; as inclinações de cabeça em `defeat` foram reduzidas.

Conferi as folhas de contato de todos os 20 clipes. Os mp4 foram gerados, mas não os assisti (só os quadros das folhas).

## 7. `cortex_rig.json`

Mesmas chaves do `crash_rig.json`, com estas diferenças:

- `kart_reference`: sai `kart_blend` e `kart_ready_flag`; entram `kart_rig_json` e `kart_lod1_glb`.
- `optional_bones`: entram `hair_l`, `hair_r`, `hair_note`.

Valores principais (espaço glTF do kart): `standing_height` 1,6515; `steering.wheel_center` (0, 0,5776, 0,2587); `wheel_axis_toward_driver` (0, 0,4621, −0,8868); `grip_rest_l/r` (±0,1613, 0,6245, 0,2557); `full_lock_deg` 80; `pelvis_seat_point` (0, 0,3884, −0,1179).

## 8. Validação

- `11_validate.py`: `ERRORS []`; os 4 LODs têm o mesmo esqueleto; reimportação do LOD1 + clipes difere do .blend em no máximo 8e-6.
- Repouso exportado × bake: diferença máxima 6e-8.
- `cortex_view.glb` reimportado e renderizado (`12_view_glb_reimport.jpg`): texturas e clipes corretos.

## 9. Defeitos conhecidos

1. **Jaleco e coxas atravessam as laterais do banco.** O jaleco na altura do quadril é mais largo que o vão entre os apoios do banco do kart01 (0,267). O teste de colisão mede ~50 mm em todos os clipes sentados; é visível de lado e por trás. Deve mudar com o kart próprio.
2. **Botas afundam ~12–19 mm no assoalho** e a pelve ~5 mm no assento (até ~20 mm em `land` e `defeat`).
3. **Mãos × volante:** o teste acusa 30–50 mm em alguns dedos (`steer_*`, `drift_*`, `spin`, `sit_idle`). Parte é falso positivo conhecido nos raios do volante; não separei o que é real. Nas imagens os punhos fecham sobre o aro sem defeito evidente.
4. **`victory`: alvo de mão inalcançável por 28 mm** (braço curto totalmente esticado). Sem efeito visual percebido.
5. **Luvas brilhantes demais** no material PBR em comparação com o MASTER.
6. **Dedos fundidos:** os 4 dedos dobram como um bloco com mistura suave; não há separação real entre eles.
7. **Cabeça muito grande para o kart01:** tapa boa parte do kart em vista superior e traseira. É proporção do personagem, não erro de escala.
8. **LOD3:** pequenas costuras de textura visíveis de perto nas pernas.

## 10. Reprodução

```
bash blender/scripts/cortex/run_pipeline.sh            # tudo, a partir do GLB original
bash blender/scripts/cortex/run_pipeline.sh 08         # só assento + animações + exports (kart01)
bash blender/scripts/cortex/run_pipeline.sh 08 <kart_rig.json>
```

Ajustes finos por variável de ambiente nas etapas 08/09: `CHAR_SCALE` (1,80), `PEL_DY`, `PEL_DZ`, `FOOT_X` (0,105), `FOOT_YAW` (5), `FOOT_PITCH` (0), `LEG_EXT` (0,90). O script apaga o `READY` no início e só o recria se a validação passar.
