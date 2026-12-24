# PROC — props_medievais

Arquivo: `source/renaissance/proc/gen_props_medievais.c` (helpers com prefixo `RenProcProp_`).
Trabalho **interrompido por mudança de prioridade**: 4 dos 9 geradores existem; 5 não foram começados.
Compila sem avisos com `tools/procview/build.sh` (`PROC_ONLY="gen_props_medievais.c"`), já com o núcleo corrigido
(faces para fora, visualizador descartando faces de costas).

## Situação

| id | situação |
|---|---|
| prop_barril | pronto (visto na folha, 3 LODs) |
| prop_caixote | pronto (visto na folha, 3 LODs) |
| prop_poste_lanterna | pronto com ressalvas (ver abaixo) |
| prop_banco | pronto com ressalvas (ver abaixo) — era o objeto em andamento na interrupção |
| prop_carroca | **não começado** (só medidas tiradas; nenhum código) |
| prop_barraca_mercado | **não começado** (só medidas) |
| prop_cesto_macas | **não começado** (só medidas) |
| prop_poco | **não começado** (só medidas) |
| prop_floreira | **não começado** (só medidas) |

Os cinco não começados **não estão registrados** no arquivo (removi as caixas de teste que usei para desenhar a
linha de referência), então não aparecem em `procview --list` nem iriam para o jogo.

## Resultados (seed 1)

| id | triângulos LOD0 / LOD1 / LOD2 | IoU LOD0 / 1 / 2 | cor LOD0 / 1 / 2 |
|---|---|---|---|
| prop_barril | 3.942 / 1.306 / 256 | 0,946 / 0,947 / 0,937 | 0,101 / 0,100 / 0,095 |
| prop_caixote | 4.988 / 1.460 / 360 | 0,949 / 0,945 / 0,920 | 0,108 / 0,104 / 0,102 |
| prop_poste_lanterna | 3.716 / 1.256 / 392 | 0,829 / 0,824 / 0,802 | 0,098 / 0,101 / 0,108 |
| prop_banco | 4.732 / 1.816 / 552 | 0,834 / 0,829 / 0,826 | 0,106 / 0,103 / 0,108 |

Metas: triângulos e IoU (≥ 0,80) cumpridos nos quatro, em todos os LODs. **Cor ≤ 0,10 não foi cumprida**: só o
poste no LOD0 fica abaixo; os outros ficam entre 0,10 e 0,11. A cor média bate com a referência (medi a média por
vista); o que sobra é o detalhe de textura do GLB (riscos, sujeira, sombra pintada), que cor por vértice não
reproduz. LOD1 fica em 27–38% do LOD0 (meta ≈ 40%).

Folhas: `evidence/procedural/prop_<id>.png` (LOD0), `prop_<id>_lod1.png`, `prop_<id>_lod2.png`.

## O que ficou diferente da referência

- **Barril**: o GLB está levemente tombado (tampo inclinado); o gerador é reto. Aros lisos com rebites e uma chapa
  de emenda; faltam os ornamentos em flor-de-lis dos aros. Veio da madeira quase invisível (ver "núcleo").
- **Caixote**: cantoneiras são cubo + línguas retas com ponta em losango (as da referência são recortadas);
  fecho, argolas e dobradiças simplificados; madeira um pouco mais saturada.
- **Poste**: o poste fica em x = z = 0 e a lanterna pende em +x (não centrei pela caixa envolvente, para facilitar
  o posicionamento no cenário). Telhado da lanterna é um cone sextavado liso (a referência tem cúpula com nervuras);
  arcos ogivais dos vidros são duas barras por face; topo do poste mais pontudo que o da referência. Vidro e
  nada mais usa `REN_PM_EMISSIVE`; não há chama modelada dentro.
- **Banco**: o entalhe do espaldar virou seis volutas em relevo + rosácea, e **lê mal** (parecem letras "C"), bem
  abaixo do entalhe da referência. Cabeceiras de pedra sem as juntas/rachaduras e sem o arco sob o braço. No LOD2
  as ripas do encosto viram um painel inteiro.
- Variação por seed: tons de cada tábua/aduela, giro do barril, pedras da base do poste, pequeno giro da lanterna.
  No caixote e no banco a seed só muda tons. Rodei seed 7 nos quatro (notas equivalentes), mas **não olhei a
  imagem das outras seeds**.
- O LOD1 dos quatro foi medido, mas só olhei as imagens de LOD0 e LOD2.

## O que faltou no núcleo

- Uma viga/tábua de faces planas com chanfro: `RenProc_Loft` com superelipse suaviza as normais e a tábua vira
  "tora". Escrevi `RenProcProp_BeamEx` (seção octogonal, normais planas, chanfro escuro). Seria útil no núcleo.
- Caixa orientada (`RenProcProp_OBox`) e toro/arco (`RenProcProp_Ring`): também tive de fazer à mão.
- Veio de madeira: com cor só por vértice, o veio pede muitos vértices por tábua; nos limites de triângulos ele
  quase some. Uma textura procedural pequena ou um ruído no shader resolveria melhor.

## O que não consegui / não foi feito

- Cinco geradores (carroça, barraca, cesto, poço, floreira): nada além das medidas.
- Cor ≤ 0,10 em três dos quatro objetos.
- Nenhum teste dentro do jogo (não era permitido); só o visualizador.
