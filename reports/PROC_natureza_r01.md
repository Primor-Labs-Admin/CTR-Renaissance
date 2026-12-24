# PROC natureza_r01 — relatório

Arquivo: `source/renaissance/proc/gen_natureza_r01.c` (compila sem avisos com
`PROC_ONLY="gen_natureza_r01.c" tools/procview/build.sh`).
Trabalho interrompido por mudança de prioridade do dono do projeto (parar de criar geradores novos).
Medições de 22/12/2026, seed 1, já com o núcleo corrigido (faces para fora, descarte de faces de costas).

## Situação por id

| id | estado | tri LOD0 | tri LOD1 | tri LOD2 | IoU LOD0 / 1 / 2 | cor LOD0 / 1 / 2 |
|---|---|---|---|---|---|---|
| `env_rocha_costeira` | refeito, **cor fora da meta** | 10.500 | 3.816 | 902 | 0,939 / 0,938 / 0,937 | 0,136 / 0,135 / 0,130 |
| `env_torre_observacao` | criado, **cor fora da meta** | 4.628 | 2.092 | 684 | 0,883 / 0,871 / 0,873 | 0,118 / 0,114 / 0,114 |
| `env_palmeira` | **não refinado** (primeira versão, intacta) | 12.122 | 5.171 | 792 | 0,498 / 0,421 / 0,396 | 0,104 / 0,111 / 0,126 |
| `npc_lontra_torcedor` | **não começado** | — | — | — | — | — |

Metas do brief: IoU ≥ 0,80 (sólidos) / ≥ 0,60 (vegetação); cor ≤ 0,10.
Outras seeds (LOD0): rocha seed 2 e 7 → IoU 0,943 / 0,936, cor 0,136 / 0,137; torre seed 2 e 7 →
IoU 0,885 / 0,885, cor 0,125 / 0,117.

Folhas: `evidence/procedural/<id>.png` (LOD0, referência em cima) e `evidence/procedural/<id>_lods.png`
(só o procedural, LOD0/1/2 de cima para baixo) para `env_rocha_costeira`, `env_torre_observacao` e
`env_palmeira`.

## Pronto

### env_torre_observacao (prop grande / construção)
Feito a partir de medidas da referência (posição de cada peça lida em vistas ortogonais da nuvem de pontos):
4 postes abertos para baixo sobre sapatas, travessas baixas, as **duas** escoras da referência (poste
frente-esquerda e poste trás-direita até o meio do deque), deque de 8 pranchas com moldura, guarda-corpo
aberto na frente para a escada, duas tesouras do telhado + terças, chapa ondulada turquesa de uma água
(plano ajustado por mínimos quadrados: cai para +X e um pouco para +Z), escada de 7 degraus, bandeirola
laranja (material FOLIAGE, com vento), cabeças de parafuso no LOD0. Os vãos entre as peças estão abertos nos
três LODs. Visto na imagem nos três LODs.

Diferente da referência:
- Madeira um pouco mais clara e mais amarelada; sem veios, rachaduras nem manchas escuras nas pontas.
- Cor 0,118 (meta 0,10). A pior vista é a de trás (0,143): a referência mostra ali o lado de baixo do
  telhado quase preto; o meu é turquesa escurecido.
- IoU das vistas laterais 0,85–0,88: peças finas deslocadas 1–3 px. Não modelei a leve inclinação do deque
  em X, os blocos de encaixe nos cantos do guarda-corpo, nem as pontas das pranchas que aparecem sob a moldura.
- Telhado sem ferrugem nas bordas nem parafusos; as manchas de ferrugem são poucas e borradas (cor por vértice).
- LOD2: telhado vira placa lisa, deque vira 2 pranchas, terças somem, peças pequenas ficam sem tampas.
- A seed só inclina os postes alguns milímetros, muda tons e a ondulação da bandeira. Variação muito discreta.
- Altura nominal 6,0 m escolhida por mim (guarda-corpo fica com ~0,7 m); não há medida oficial.

### env_rocha_costeira (tratei como prop grande: metas 15 mil / 1.500)
Refeita: placa de base larga, bloco quase vertical em quatro colunas separadas por juntas em cruz, fiadas de
altura diferente por coluna (juntas horizontais desencontradas), juntas verticais dentro de parte das fiadas,
degrau mais largo embaixo, face da frente recuando para cima, topo inclinado subindo para −Z, laje oval de
capa à esquerda e uma menor à direita, musgo amarelo-esverdeado em tufos achatados sobre o topo (mais densos
na borda de trás-esquerda da laje) com halo oliva por vértice. Visto na imagem nos três LODs.

Diferente da referência / defeitos que vi:
- **Cor 0,136 (meta 0,10).** As faces são lisas e de um tom só; a referência tem juntas bem escuras, filetes
  claros nas quinas e textura pintada. O escurecimento das juntas e o filete claro que programei quase não
  aparecem.
- LOD0 ficou com cara de "pilha de folhas": o sulco de estratificação no meio de cada laje faz parecer o
  dobro de camadas finas. As quinas ainda estão mais moles que as da referência.
- Tufos de musgo parecem pedrinhas verdes facetadas, não manchas; faltam os tufinhos de capim.
- Faltam as trincas diagonais e lascas das faces; o contorno das lajes é regular demais.
- LOD0 e LOD1 consomem a mesma sequência aleatória (corrigi isso no fim), mas **não conferi junta a junta**
  que as fiadas coincidem; o LOD2 funde fiadas de propósito (mesma silhueta, juntas diferentes).
- Usei 10,5 mil triângulos no LOD0: acima do teto de prop pequeno (6 mil), dentro do de prop grande.
- A seed muda a posição das juntas, alturas das fiadas, tons e musgo; a silhueta quase não muda.

## Pela metade
Nada ficou a meio caminho no código: rocha e torre estão completas nos três LODs, mas as duas **não atingem
a meta de cor** e a rocha tem os defeitos de acabamento listados acima.

## Não começado
- **`env_palmeira` — refino não feito.** O código é a primeira versão que já estava no arquivo: copa em
  guarda-chuva, IoU 0,50 (meta 0,60), LOD1/LOD2 com silhueta diferente do LOD0 (0,42 / 0,40), base 9 cm
  abaixo de y = 0, altura real 5,0 m contra 6,0 declarados. Só regravei as folhas.
- **`npc_lontra_torcedor` — não existe.** Nenhum código, nenhuma articulação atribuída, nenhum pivô
  documentado. Só medi a referência: caixa 0,647 × 0,934 × 0,442 (L × A × P), de frente para +Z,
  braços abertos para baixo em ~40°.

## O que faltou no núcleo
- `b->shade` é chamada antes de `RenProc_SmoothNormals`: dentro dela a normal dos vértices de
  `Loft/Tube/Lathe` ainda é (0,1,0). Não dá para pintar por orientação (musgo em face para cima, sujeira em
  face para baixo). Contornei recolorindo `b->v[]` depois de emitir, usando o índice do anel.
- `RenProc_Loft` não aceita cor por anel nem deslocamento por vértice; para juntas escuras e faces
  irregulares tive de reescrever posições e cores depois e refazer as normais (inclusive a costura).
- Com faces de costas descartadas, um loft cujos anéis avançam contra `right × up` fica do avesso sem aviso
  (aconteceu com o telhado). Um comentário no cabeçalho ou uma checagem no procview ajudaria.
- Não há primitiva de viga de 4 faces: superelipse com 4 lados vira losango. Fiz `RenProcNat_Beam` usando as
  diagonais da seção como eixos do anel.
- Sem textura, detalhe fino (veio de madeira, mancha de musgo, ferrugem) custa vértices; por isso a nota de
  cor fica longe de 0,10 em referências com textura contrastada.

## Ferramentas e limpeza
Scripts de medição (só leitura dos GLBs) e folhas temporárias ficaram em
`/tmp/ctr-renaissance/procview_natureza_r01/`; não há `.ppm` lá. Nada foi alterado em `assets_hd/`, `ren_proc.h`
ou em arquivos de outros grupos.
