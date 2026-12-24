# PROC — grupo `tropicais_r03`

Arquivo: `source/renaissance/proc/gen_tropicais_r03.c` (helpers `RenProcTrop_`). Data: 22/12/2026.

**Trabalho interrompido por mudança de prioridade**: dos 6 geradores pedidos, 3 existem e 3 não foram começados.
Nenhum dos 3 existentes cumpre todas as metas do brief (ver tabela).

## Estado

| id | estado | LOD0 | LOD1 | LOD2 | IoU LOD0 / 1 / 2 | cor LOD0 | piso de cor* |
|---|---|---|---|---|---|---|---|
| `env_ponte_corda` | feito, cor fora da meta | 10.152 | 3.704 (36%) | 892 | 0,808 / 0,813 / 0,757 | 0,111 | 0,091 |
| `env_ruina_musgo` | feito, cor fora da meta | 9.344 | 3.430 (37%) | 500 | 0,852 / 0,855 / 0,837 | 0,132 | 0,114 |
| `env_tronco_caido` | pela metade (IoU e cor fora da meta, casca fraca) | 3.054 | 1.073 (35%) | 306 | 0,786 / 0,777 / 0,725 | 0,129 | 0,118 |
| `env_bananeira` | **não começado** | — | — | — | — | — | — |
| `env_arvore_raizes` | **não começado** | — | — | — | — | — | — |
| `env_corais` | **não começado** | — | — | — | — | — | — |

Números de `tools/procview/ver.sh`, seed 1, 512 px, depois da correção do núcleo (faces para fora + descarte de
costas). Metas: IoU ≥ 0,80 (sólidos), cor ≤ 0,10, LOD0 ≤ 15 mil, LOD2 ≤ 1.500 (prop grande).

\* **piso de cor**: erro que a mesma métrica dá para um procedural de cor chapada igual à média da referência
(separando verde / não verde), medido nas folhas. É só a variação interna da textura do GLB (juntas, veios,
sombra pintada). Na ruína e no tronco o piso já é maior que a meta de 0,10; as médias de cor batem
(ruína: ref 130/126/90, proc 129/128/85). Ou seja: nesses dois a meta de cor não é alcançável sem reproduzir
o desenho da textura pixel a pixel.

Para os três não começados só foram vistas as folhas da referência e gravadas as nuvens de medida; os esboços
(caixa cinza) foram **removidos** do arquivo para não registrar geradores falsos.

## Evidência
- `evidence/procedural/env_ponte_corda.png`, `env_ruina_musgo.png`, `env_tronco_caido.png` — folha LOD0.
- `evidence/procedural/<id>_lods.png` — referência / LOD0 / LOD2 (três linhas).

Visto na imagem: LOD0 e LOD2 dos três. **Não visto na imagem**: LOD1 de nenhum (só os números) e a variação por
seed (rodei seed 7 só pela nota: ponte 0,814, ruína 0,852, tronco 0,813).

## Diferenças em relação à referência

**env_ponte_corda**
- Nivelada: o GLB é inclinado ~2,5° (tabuleiro de 0,82 a 0,64 m, postes de 2,00 a 1,78 m); o gerador usa tabuleiro
  plano a 0,71 m e postes de 1,88–2,00 m. É a maior perda de IoU (vista lateral 0,73).
- Madeira lisa: os veios são só cor por vértice e quase não aparecem; sem rachaduras, sem anéis no topo dos postes.
  Aparência mais "limpa" e alaranjada que o GLB.
- Musgo ao pé dos postes cobre mais área e é mais chapado que na referência.
- LOD2: tábuas viram roliças (4 lados) e as amarras viram anéis facetados — silhueta ok, de perto é feio.

**env_ruina_musgo**
- Blocos de cantos muito arredondados e juntas escuras largas: lê como tijolo gordo, não como cantaria rachada.
- Arco: o anel de aduelas existe (7 peças, as 2 últimas escorregadas) mas lê pior que no GLB; a pilastra com
  capitel fica quase escondida atrás dele.
- Musgo dos topos é uma laje verde lisa (sem franja irregular convincente) e cobre mais que a referência,
  principalmente na vista de cima.
- Cipó: um talo só com folhas em coração; a referência tem mais massa de folhas e um segundo ramo no lado oposto.
- Entulho da frente: 10 blocos em posições fixas (a seed só mexe em giro/tombo).
- LOD2: há um bloco do entulho aparecendo aberto (caixa sem fundo vista por baixo/tombada) no canto esquerdo.

**env_tronco_caido**
- Casca: as placas longitudinais praticamente não aparecem (relevo e sulcos escuros fracos para 28 lados); o
  tronco lê como cilindro liso marrom. É o principal defeito.
- Pontas lascadas: só a última volta é deslocada; faltam as lascas compridas e soltas do GLB.
- Musgo em almofadas elípticas lisas; brotos menores e em menor número; orelhas-de-pau são 4 elipsoides.
- LOD2: 306 triângulos, bem abaixo do teto; daria para gastar mais e subir o IoU (0,725).

## Geral
- A seed muda: altura/inclinação dos postes e barriga da corda (ponte); tons, juntas e giro do entulho (ruína);
  curvatura, inclinação do toco e posição do musgo (tronco). O acaso de forma usa hash por chave
  (`RenProcTrop_R`), não `RenProc_Rand`, para os 3 LODs de uma seed terem a mesma forma.
- Compila sem avisos sozinho (`PROC_ONLY`) e junto com os outros grupos (21 geradores).
- Não toquei em `ren_proc.h`, em outros `gen_*.c`, em `assets_hd/` nem em `source/build`.

## O que faltou no núcleo
1. **`shade` roda antes das normais suaves** em Loft/Tube/Blob (o vértice chega com normal provisória). Musgo
   "nas faces de cima" teve de ser um passe próprio depois de emitir (`RenProcTrop_MossPass`).
2. **`RenProc_Rand` avança a cada vértice quando há `colVar`**, então a mesma seed dá formas diferentes em cada
   LOD. Um acaso separado para forma no núcleo resolveria para todos os grupos.
3. **Loft não aceita raio por vértice** (só superelipse): para casca com sulcos e pontas lascadas escrevi um tubo
   próprio (`RenProcTrop_Skin`, raio e deslocamento axial por função, opção de faces para dentro).
4. **Superelipse com poucos lados**: os vértices são uniformes em ângulo, então caixa de cantos vivos exige
   `power` alto (12–14) e 4 lados dá losango. Fiz caixa plana própria para o LOD2.
5. Sem construtor de rotação para `b->xf` (só translação/escala); blocos tombados foram feitos passando o
   referencial à mão.

## Não consegui
- Os três geradores de vegetação/coral (não começados).
- Meta de cor em nenhum dos três; meta de IoU no tronco (LOD0) e no LOD2 da ponte e do tronco.
