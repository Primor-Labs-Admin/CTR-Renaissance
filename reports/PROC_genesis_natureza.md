# PROC — grupo `genesis_natureza`

Data: 22/12/2026. Arquivo: `source/renaissance/proc/gen_genesis_natureza.c` (prefixo `RenProcGenN_`).
Trabalho interrompido por mudança de prioridade do dono do projeto: **5 de 17 geradores existem**; os outros 12 não
estão no arquivo.

## Resumo

| Situação | Quantos | Quais |
|---|---|---|
| Existe, compila, visto na imagem nos 3 LODs | 5 | rocha_inclinada, paredao_nevado, paredao_granito, rocha_plataforma, ilha_flutuante |
| Pela metade (código escrito, nunca compilado nem visto; **não está no arquivo**) | 5 | pedras empilhadas (NAT-003), pinheiro, abeto, cipreste, pinheiro_retorcido |
| Nem começou (só a referência foi vista e medida) | 7 | vegetacao_mista, samambaia, gramineas, flores_alpinas, arbusto_florido, hera, tufo de capim (NAT-002) |

Os 5 que existem cumprem triângulos e IoU, **não cumprem a meta de cor** e, no olho, **não têm ainda o acabamento
pedido** (ver "O que ficou diferente"). Não considero nenhum deles pronto para o jogo sem mais uma rodada.

## Resultados medidos (seed 1; `tools/procview`)

| id | Referência | Tri LOD0 | Tri LOD1 (% do LOD0) | Tri LOD2 | IoU LOD0 / 1 / 2 | cor LOD0 | piso de cor* |
|---|---|---|---|---|---|---|---|
| gen_rocha_inclinada | 00_rocha_inclinada.glb | 10.232 | 3.254 (32%) | 410 | 0,895 / 0,892 / 0,853 | 0,158 | 0,139 |
| gen_paredao_nevado | 01_paredao_nevado.glb | 9.718 | 3.880 (40%) | 622 | 0,884 / 0,872 / 0,840 | 0,189 | 0,163 |
| gen_paredao_granito | 02_paredao_granito.glb | 8.168 | 3.200 (39%) | 446 | 0,862 / 0,849 / 0,804 | 0,143 | 0,120 |
| gen_rocha_plataforma | 03_rocha_plataforma.glb | 10.198 | 3.644 (36%) | 608 | 0,813 / 0,812 / 0,818 | 0,163 | 0,142 |
| gen_ilha_flutuante | 04_ilha_flutuante.glb | 13.314 | 4.356 (33%) | 590 | 0,806 / 0,806 / 0,806 | 0,120 | 0,112 |

Metas (prop grande): LOD0 ≤ 15 mil, LOD1 ≈ 40%, LOD2 ≤ 1.500, IoU ≥ 0,80, cor ≤ 0,10.

- Triângulos: dentro da meta nos três LODs.
- IoU: ≥ 0,80 em todos, nos três LODs. Com `--seed 7` os valores ficam entre 0,804 e 0,896 (plataforma e ilha estão
  rentes ao limite).
- **cor: nenhum atinge ≤ 0,10** (0,120 a 0,189).
- \* "piso de cor" = erro que sobraria pintando o objeto inteiro de uma cor só (a mediana da referência), medido por
  mim na linha de cima das folhas. Como a textura das referências tem muito contraste (fendas pretas, faces claras),
  esse piso já fica entre 0,11 e 0,16. Ou seja: com cor por vértice, ≤ 0,10 só seria possível acertando onde cada
  mancha clara/escura cai, não só o tom médio. É uma medida minha, feita com um script fora do `procview`; não foi
  conferida por mais ninguém.

Folhas: `evidence/procedural/<id>.png` (LOD0, referência em cima) e `evidence/procedural/<id>_lods.png`
(procedural nos LODs 0, 1 e 2, de cima para baixo).

## Como foi feito

Um único helper para os cinco maciços, `RenProcGenN_RockStack`:

- A forma vem de 6 a 9 anéis superelípticos por objeto (altura, centro, meias-medidas, expoente), medidos da
  referência em fatias horizontais. São 36 a 54 números por objeto; nenhum vértice do GLB foi copiado.
- A superfície é revestida de blocos explícitos (`RenProcGenN_RockTile`): cada bloco tem face clara, chanfro e moldura
  escura no fundo da fenda, com recuo, tombo e tom sorteados. Blocos altos dão colunas (paredões), baixos dão estratos
  (plataforma). Um miolo escuro por dentro fecha as frestas entre fiadas.
- Cobertura por normal (musgo, neve, grama) aplicada depois de calcular as normais.
- Extras por objeto: face de corte lisa atrás (`flatX/flatZ`), juntas inclinadas (`shear`, só na rocha inclinada),
  tampo inclinado (`tiltZ`, ilha), laje de neve separada (paredão nevado).
- LOD: muda o tamanho dos blocos e a subdivisão interna. `seed` muda o desenho dos blocos, os tons e a cobertura; o
  contorno geral não muda.

Orientação das faces: depois da correção do núcleo (faces de costas descartadas) reconferi as cinco folhas; não há
buracos no LOD0. Meus helpers não usam `RenProc_Loft` e já emitiam as faces para fora, não precisei desfazer nada.

## O que ficou diferente da referência (visto nas imagens)

1. **Aparência de alvenaria, não de rocha.** As referências são rocha fraturada, irregular, com lajes soltas e
   cascalho no pé. O procedural parece pedra empilhada em fiadas: arrumado demais. A plataforma lembra uma pilha de
   sacos; os paredões lembram três tambores empilhados (só 3 fiadas na altura).
2. **Tampo com desenho concêntrico.** Os blocos do topo são distribuídos em anéis e setores; visto de cima fica um
   padrão de "alvo" artificial, bem visível na plataforma e na rocha inclinada (parece um gorro).
3. **Rocha inclinada:** a referência tem lajes tombadas em diagonal; o meu tem só as juntas inclinadas. A face de
   corte atrás está presente mas sem a rede de trincas.
4. **Paredão nevado:** a neve é uma tampa branca lisa e inteira; na referência é irregular, deixa a borda da rocha à
   mostra e tem manchas de neve nas saliências (as manchas não existem no meu).
5. **Paredão de granito:** o contraforte quebrado da frente virou uma rampa de blocos lisa; falta o entulho.
6. **Ilha flutuante:** a ponta de baixo é um bico fino e regular (a referência é uma estalactite irregular); o tampo
   é um verde chapado, sem tufos.
7. **Fendas claras em vez de escuras na vista de cima:** aparecem filetes claros entre blocos nas vistas de topo. Não
   investiguei a causa.
8. **LOD2:** o desenho dos blocos é outro (blocos 2,1× maiores), então haverá troca visível ao mudar de LOD. Na
   plataforma LOD2 há placas soltas espetadas para fora e pelo menos um furo pequeno visível na terceira vista.
9. **Cor:** tons médios próximos da referência; não ficaram "mais vivos" como o brief sugere, porque estava
   perseguindo a nota de cor.

## Pela metade (não entregue)

Escrevi, mas a edição que colocaria no arquivo falhou e a ordem de parar chegou antes de reaplicar. **Nada disto foi
compilado nem visto**, portanto não há número nem imagem:

- `gen_pedras_empilhadas` (PF-ENV-NAT-003 = monte de pedregulhos com musgo): 6 pedras grandes posicionadas à mão +
  anel de 13 pequenas. O helper `RenProcGenN_Boulder` (poliedro convexo arredondado) **está no arquivo**, mas nenhum
  gerador o chama e ele nunca foi desenhado.
- `gen_pinheiro`, `gen_abeto`: helper de conífera (tronco, raízes, andares de galhos, tufos de miolo + folhas).
- `gen_cipreste`: coluna com "chamas" de folhagem.
- `gen_pinheiro_retorcido`: tronco por espinha de 9 pontos, 6 copas.

Esse código só existe no histórico desta sessão; não gravei em disco.

## Nem começou

`gen_vegetacao_mista`, `gen_samambaia`, `gen_gramineas`, `gen_flores_alpinas`, `gen_arbusto_florido`, `gen_hera` e
o PF-ENV-NAT-002. Feito para eles: só ver a referência e medir caixa e fatias.

Nomes que eu ia dar aos dois PF-ENV: NAT-002 é um tufo de capim cartoon (folhas largas verdes de ponta amarelada) →
`gen_tufo_capim`; NAT-003 é um monte de pedregulhos facetados com musgo → `gen_pedras_empilhadas`.

## Estado do arquivo

- Compila sem avisos com `PROC_ONLY="gen_genesis_natureza.c" tools/procview/build.sh` e também no build completo
  (21 geradores, sem conflito de nomes).
- Contém helpers sem uso, sobras do trabalho interrompido: `RenProcGenN_Boulder`, `RenProcGenN_Worley`,
  `RenProcGenN_Grad*`, `RenProcGenN_Dir`, `RenProcGenN_RandUnit`. O `build.sh` usa `-Wno-unused-function`, então não
  avisam ali; **não testei** com as flags do jogo (`source/build` não foi tocado, conforme o brief).
- Os stubs iniciais dos 12 geradores que faltam foram removidos: `procview --list` mostra só os 5.

## O que faltou no núcleo

- **Cor por face / detalhe de cor independente da malha.** Fenda escura fina só sai gastando vértices (moldura por
  bloco). Um atributo de "linha escura na borda" ou uma segunda cor por vértice ajudaria muito em pedra.
- **Normais duras opcionais** (`RenProc_SmoothNormals` sempre suaviza): pedra facetada exige duplicar vértices à mão.
- **Loft com função de deslocamento por vértice** (callback de posição, como já existe `shade` para cor): reescrevi o
  loft inteiro só para poder recuar blocos.
- `procview`: seria útil imprimir a cor mediana da referência e o piso de cor, para saber se a meta de 0,10 é
  atingível em cada objeto.

## Próximos passos sugeridos (se o trabalho for retomado)

1. Rochas: trocar as fiadas regulares por blocos de altura variável e sobrepor pedregulhos soltos (`Boulder`) no pé e
   nas quinas; tampo em lajes irregulares em vez de anéis.
2. Reaplicar e ver na imagem o bloco das coníferas e das pedras empilhadas.
3. Plantas rasteiras (7 objetos) do zero.
