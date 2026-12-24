# PROC_kart — kart procedural (grupo `kart`)

**Estado: incompleto. Não há geometria de kart gerada por código.** O trabalho foi interrompido (mudança de
prioridade) quando a fase de medição das referências tinha acabado e a escrita do construtor ia começar.
`source/renaissance/proc/gen_kart.c` contém só dados e a função de rig; nenhum gerador é registrado.

## Tabela pedida (triângulos por LOD, IoU, cor)

| id | LOD0 | LOD1 | LOD2 | LOD3 | IoU | cor |
|---|---|---|---|---|---|---|
| kart_crash, kart_cortex, kart_tiny, kart_coco, kart_ngin, kart_dingo, kart_polar, kart_pura | — | — | — | — | — | — |

Sem valores: não existe malha para contar nem para comparar. Nenhuma folha `evidence/procedural/kart_<id>.png`
nem folha de LODs foi gerada.

## O que ficou pronto
- `RenProcKartParams` e a tabela `g_renProcKartParams[8]` (um registro por kart): rodas, volante, banco, pedais,
  apoio dos pés, bocas de escapamento, extremos em z, aerofólio, asa dianteira, laterais, topo do bico, topo do
  motor e 9 cores medidas. Origem: `<kart>_rig.json` (esquerda/direita simetrizadas), `runtime/<kart>_lod0.glb`
  e `textures/<kart>_basecolor_2k.jpg`.
- `RenProcKartRig` e `RenProcKart_Rig(p, rig)`: centro/raio/largura das 4 rodas, centro e eixo do volante, pegas,
  quadril, normal e inclinação do encosto, plano do assento, pedais e normal, plano de apoio dos pés, bocas de
  escapamento (centro e raio).
- `RenProcKart_Params(id)`: busca o registro pelo id (`kart_crash` … `kart_pura`).
- Compilação: o build completo do procview (`tools/procview/build.sh`, todos os `gen_*.c`) passa sem avisos
  com este arquivo incluído.
- Desenhos de medida das referências (não são folhas do procedural), com grade de 0,1 unidade:
  `evidence/procedural/kart_ref_medidas_crash_lado.png`, `…_crash_topo.png`,
  `…_cortex_tiny_coco_ngin.png`, `…_dingo_polar_pura.png`.

## Rig gerado × rig.json (maior diferença absoluta por grupo, unidades do kart)

| kart | rodas centro | raio | largura | volante centro | eixo | pegas | quadril | encosto ° | pedais | normal pedal | apoio pés y | escape centro | escape raio |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| kart_crash | 0.001 | 0.001 | 0.001 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.001 | 0.031 | 0.000 | 0.002 | 0.000 |
| kart_cortex | 0.003 | 0.001 | 0.005 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.001 | 0.026 | 0.000 | 0.001 | 0.001 |
| kart_tiny | 0.001 | 0.001 | 0.001 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.002 | 0.076 | 0.000 | 0.001 | 0.001 |
| kart_coco | 0.002 | 0.001 | 0.001 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.002 | 0.013 | 0.000 | 0.001 | 0.001 |
| kart_ngin | 0.001 | 0.001 | 0.001 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.001 | 0.022 | 0.000 | 0.001 | 0.001 |
| kart_dingo | 0.001 | 0.001 | 0.001 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.001 | 0.015 | 0.000 | 0.004 | 0.001 |
| kart_polar | 0.002 | 0.001 | 0.001 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.001 | 0.020 | 0.000 | 0.008 | 0.000 |
| kart_pura | 0.001 | 0.000 | 0.001 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.003 | 0.024 | 0.000 | 0.002 | 0.000 |

**Leitura correta desta tabela:** ela só mostra que a tabela de parâmetros reproduz o rig.json. As diferenças
vêm de simetrizar esquerda/direita (e, na normal do pedal, de zerar o componente x). Ela **não** prova que
"o rig bate com a geometria gerada", porque não há geometria: hoje `RenProcKart_Rig` devolve o alvo de projeto.

## O que ficou pela metade
- **Pintura:** as cores da tabela são medianas da textura envelhecida, sem avivar. Só estão as que a medição
  automática pegou com segurança (carenagem, faixa da lateral, aerofólio e faixa central, placa do aerofólio,
  aro, banco, pneu, escapamento). Faltam faixa central e filetes do bico, numeração/emblema e ponta da asa
  dianteira: a mediana do topo do bico saiu contaminada pelo número (no Dingodile saiu quase preta) e foi
  descartada. Valores suspeitos que ficaram na tabela: `wingStripe` do Coco (`0x7b306a`, parece a cor base e
  não a faixa rosa) e do N. Gin (`0x483c23`, mistura do zebrado amarelo/preto).
- **Medidas de carroceria:** `podTopY`, `podX`, `noseTopY`, `fwHalf`, `wingRearZ`, `wingPlaneY` vêm de recortes
  por caixa na nuvem de pontos e não foram conferidos contra um modelo gerado. `blowerTopY` (0,806–0,827)
  é o ponto mais alto de uma região que também pega os suportes do aerofólio; nos desenhos a tomada de ar
  termina perto de 0,75. Tratar como não confiável.
- **Projeto do construtor:** as peças, as medidas-base do kart do Crash e a divisão de orçamento por LOD foram
  decididas, mas só existem como raciocínio desta sessão — nada disso está em código.

## O que falta (tudo o que o pedido descreve como geometria)
- `RenProcKart_Build(b, p, lod)` e os 8 `REN_PROC_GEN` (`kart_crash` … `kart_pura`).
- Todas as peças: rodas (pneu com ombro e sulcos, aro com raios, disco), chassi tubular, bico, asa dianteira,
  laterais, banco, motor, escapamentos, aerofólio, volante e coluna, pedais, suspensão.
- Articulações 0..5, materiais (GLOSSY/METAL/MATTE), função `shade` da pintura.
- LOD0..LOD3 e a conferência dos orçamentos (45 mil / 18 mil / 5 mil / 1.500).
- Folhas do procview, IoU e cor de cada kart, e o `--ref-yaw` certo para os masters (não foi testado para que
  lado fica a frente em `*_Kart_HD_MASTER.glb`).
- Refazer `RenProcKart_Rig` a partir das mesmas contas da geometria quando ela existir.

## Observações sobre o núcleo e a ferramenta
- `tools/procview/build.sh` com `PROC_ONLY` apontando para um arquivo sem nenhuma linha `REN_PROC_GEN` termina
  sem mensagem e sem compilar (o `grep` sem resultado derruba o script por causa do `set -e`/`pipefail`). Por
  isso a compilação deste arquivo foi conferida pelo build completo, não com `PROC_ONLY="gen_kart.c"`.
- Não há compensação manual de orientação de faces em `gen_kart.c` (não há faces). A correção do
  `RenProc_Loft` não exige mudança aqui.
- O jogo lê hoje os nós do kart na ordem body, wheel_fl, wheel_fr, wheel_rl, wheel_rr, steering_wheel
  (`ren_hd.c`); o pedido fixa as articulações como 0 carroceria, 1 volante, 2..5 rodas. Quem integrar precisa
  mapear uma ordem na outra.
- Convenção de unidade: o brief fala em metros; o kart usa "comprimento = 2,0" (anotado no cabeçalho do arquivo).

## Limitações
- Nada foi visto em imagem porque nada é desenhado; nenhum requisito de forma, detalhe ou orçamento foi atendido.
- Os 8 karts continuam dependendo dos GLBs até o construtor existir.
- Nada fora de `gen_kart.c`, `reports/PROC_kart.md` e dos quatro PNGs de medida foi alterado; o jogo não foi
  compilado nem executado.
