# PROC — genesis_arquitetura

Data: 22/12/2026. Arquivo: `source/renaissance/proc/gen_genesis_arquitetura.c` (prefixo `RenProcGenA_`).

**Estado: trabalho interrompido por mudança de prioridade.** Dos 19 geradores pedidos, 4 existem e 15 não foram
começados. Nenhum dos 4 atinge a meta de cor (≤ 0,10); por isso nenhum está marcado como pronto.

## Resultado por id

Medido com `tools/procview/ver.sh` (seed 1, tamanho padrão 384), já com o visualizador que descarta faces de costas.

| id | tri LOD0 | tri LOD1 | tri LOD2 | IoU (LOD0) | cor (LOD0) | estado |
|---|---|---|---|---|---|---|
| gen_mureta | 1.820 | 980 | 80 | 0,943 | 0,139 | pela metade |
| gen_pavimento | 1.730 | 994 | 346 | 0,940 | 0,145 | pela metade |
| gen_muralha | 13.890 | 6.696 | 300 | 0,893 | 0,143 | pela metade |
| gen_ponte | 4.346 | 1.980 | 216 | 0,939 | 0,119 | pela metade |

IoU e cor nos outros LODs: mureta 0,941/0,136 e 0,919/0,130; pavimento 0,941/0,147 e 0,929/0,148;
muralha 0,893/0,137 e 0,884/0,132; ponte 0,939/0,118 e 0,938/0,112.

- IoU: os 4 passam da meta (≥ 0,80).
- Cor: os 4 **não** passam (0,12 a 0,145 contra ≤ 0,10).
- Triângulos: todos dentro do teto. LOD1 fica entre 45% e 57% do LOD0 (a meta é ≈ 40%).
- Compilação: `tools/procview/build.sh` sem avisos, sozinho e junto com os outros grupos (24 geradores).

Folhas: `evidence/procedural/gen_<id>.png` (LOD0, referência em cima) e `evidence/procedural/gen_<id>_lods.png`
(linhas = LOD0, LOD1, LOD2 do procedural).

## O que foi visto na imagem e o que não foi

- Vistas por mim: as 4 folhas LOD0 e as folhas de LODs de `gen_muralha` e `gen_ponte`.
- **Não vistas**: as folhas de LODs de `gen_mureta` e `gen_pavimento` (só tenho o número) e a variação por seed
  (rodei seed 7 nos 4 e a nota quase não muda, mas não olhei a imagem).

## Diferenças em relação à referência

- **gen_mureta**: a referência é pedra bruta, com pedras de tamanhos bem diferentes e contorno irregular. O meu
  ainda parece alvenaria de tijolo: fiadas regulares, blocos retangulares. O musgo da capa cobre o topo em
  manchas lisas, sem o salpicado da referência. As lajes da capa têm cantos retos demais.
- **gen_pavimento**: as lajes do miolo saem de uma grade deformada com cantos cortados; ficam parecidas entre si
  e menores que as da referência. A base escura aparece mais grossa que a do GLB. Tons mais lisos e com menos
  variação quente/fria dentro de cada pedra.
- **gen_muralha**: juntas mais marcadas que as da referência (que é quase lisa). A cornija é uma faixa de blocos
  em vez da moldura contínua. Os cunhais não alargam no pé como no GLB, só têm um plinto. O parapeito ficou um
  pouco mais alto. É o IoU mais baixo dos quatro (0,893).
- **gen_ponte**: o tabuleiro é plano (o da referência é levemente abaulado). Os talha-mares são prismas lisos de
  uma cor só e mais salientes que os do GLB. Faltam as manchas escuras de umidade no pé. O arco está centrado
  como na referência (um pouco fora do centro) e espelhado na face de trás.

## Sobre a meta de cor

Depois de igualar a cor média (a média do procedural bate com a da referência em menos de 1% por canal nos 4),
a nota de cor continuou entre 0,12 e 0,145. A referência tem contraste alto dentro de cada face (desvio-padrão
de ~0,15 a 0,17 nos pixels cobertos: sombra e junta escura pintadas na textura). A nota compara pixel a pixel,
então qualquer detalhe que não caia no mesmo lugar conta como erro, mesmo com a cor média certa. Não cheguei a
testar se baixar o contraste dos blocos traz a nota para ≤ 0,10; é o próximo passo natural.

## Helpers prontos no arquivo (para quem continuar)

Todos compilam; os marcados com * foram escritos mas **nunca executados**, porque os geradores que os usariam
não foram começados.

- Faces e blocos: `Quad`, `QuadH`/`TriH` (orientação escolhida por vetor de referência, então não dependem da
  ordem dos pontos), `OBox`, `Box`, `Stone`/`StoneBox` (bloco chanfrado), `Beam`*.
- Alvenaria: `Tiles` (blocos em amarração sobre qualquer superfície, com chanfro, juntas e buracos para arcos),
  `BrickBox`, `MapFrame`, `MapCyl`*, `PolyStone` (laje poligonal), `Merlons`.
- Arcos: `ArchPt`/`ArchTop` (pleno ou ogival), `ArchRing` (aduelas), `ArchWall` (parede com vão, recortável para
  meio-arco de arcada), `Holes`.
- Telhado: `RoofSlope`*, `GableRoof`*, `PyramidRoof`* (telhas por fiada).
- Marcenaria em parede: `FBeam`*, `FRect`*, `FBox`*, `Window`*, `Door`*, `Baluster`*.
- Cor: `WeatherShade` (ruído de tom, musgo em faces para cima, sujeira no pé, ganho por canal para calibrar
  contra a referência), `PickStone`, `HexK`, `HexMix`.

## Não começados (15)

gen_aqueduto, gen_escadaria, gen_casa_alpina, gen_casa_alpina_alta, gen_oficina, gen_arco_musical, gen_barraca,
gen_canal, gen_roda_moinho, gen_fonte, gen_torre_portao, gen_arco_viajantes, gen_torre_celeste, gen_palacio,
gen_entrada_tunel.

Esses ids **não existem no arquivo** (não deixei caixas de enfeite no lugar). Para aqueduto, canal e escadaria
tirei medidas das vistas ortográficas, mas nada foi escrito.

## O que faltou no núcleo

- Uma caixa barata com chanfro. `RenProc_Box` com `bevel > 0` gera um loft de 24 lados por caixa, caro demais
  para blocos de pedra; fiz `Stone` (44 triângulos) no meu arquivo. Serviria aos outros grupos.
- Rotação pronta em `ren_math.h` (matriz de rotação em torno de um eixo); hoje só via `RenM4FromTRS` com
  quatérnio.
- A nota de cor do procview pune detalhe fora de lugar (ver acima). Uma segunda nota comparando a cor média por
  região ajudaria a separar "paleta errada" de "detalhe em outro lugar".

## Arquivos temporários

Em `/tmp/ctr-renaissance/procview_genesis_arquitetura/` ficaram as folhas de trabalho, as vistas ortográficas das
referências (`o2/`) e três scripts de medição só de leitura (`tools/ortho.py`, `pal.py`, `cmp.py`). Os `.ppm`
foram apagados. Nada foi alterado em `assets_hd/` nem em `source/` fora do meu arquivo.
