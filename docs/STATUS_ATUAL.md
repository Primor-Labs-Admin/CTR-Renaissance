# Status atual — CTR Renaissance

> A `main` está à frente da versão 0.0.2 baixável. Os modelos, texturas e sons HD novos (`assets_hd/`) não ficam no
> repositório; sem eles, cada item volta sozinho ao visual clássico. A exceção é a voz do Capivara Elétrica, em
> `assets_src/voz_capivara/`.

## 01/01 — Entrega 10: shader PBR triplanar em espaço de mundo nas 29 fases, costuras 100% estanques e correções de interface/hub
- **Shader PBR triplanar em `trackTile()`** (`source/renaissance/ren_hd.c`):
  - Materiais PBR 1024² (`areia`, `grama`, `rocha`, `madeira`, `pedra`, `neve`) agora amostrados em **triplanar no espaço de mundo** em dupla frequência (macro + micro-grão), eliminando o esticamento das UVs originais do PS1 em todas as 29 fases (5 hubs da Aventura, 17 pistas de corrida e 7 arenas de batalha).
  - Transição automática para rocha em encostas íngremes, normal mapping triplanar (*whiteout blend*), iluminação direcional solar + rebote hemisférico céu/solo, especular GGX/Fresnel e sombras PCF no padrão da *Crash Cove*.
- **Escultura 100% estanque (zero frestas)** (`tools/cenario/esculpir.py`):
  - Detecção de arestas abertas / *T-junctions* e quinas vivas com ancoragem automática, eliminando rasgos para o céu e frestas entre paredão e estrada; todas as 29 fases reconstruídas (`hub_praia.py` enriquecido com 82 props tropicais em *N. Sanity Beach*, `hubs_aventura.py`, `pistas_corrida.py`, `arenas_batalha.py`).
- **Correções adicionais**:
  - Porta dupla dos hubs da Aventura (`ren_cage.c`): `glFrontFace` ajustado para instâncias espelhadas (`det < 0`, `scale.x = -1`), igualando a iluminação das duas folhas.
  - Seleção de save da Aventura (`SelectProfile.c`, `ren_ui.c`): destaque HD pulsante dourado/verde no slot selecionado ao navegar com o direcional.
  - Blindagem de estado OpenGL (`native_renderer.c`, `ren_capivara.c`, `ren_menu.c`, `ren_world.c`): proteção contra vazamento de `GL_TEXTURE0` e normal `NaN`.
- **Testes**: `ctest` 5/5 passaram (`0.38s`); inspeção visual antes/depois em *N. Sanity Beach* (`shots/entrega10/hub26_after.png`, `hub26_drive.png`) confirmando fim das frestas no paredão e salto de nitidez PBR.

## 01/01 — Entrega 9: brilho emissivo PBR seletivo em itens, obstáculos e colecionáveis
- **Canal emissivo PBR (`uEmissive`)** (`source/renaissance/ren_hd.c`, `ren_scene.c`, `ren_cage.c`):
  - Adicionado suporte a emissão própria integrada à névoa atmosférica e ao bloom do pós-processamento.
  - Brilho próprio e pulsação suave configurados em `ren_cage.c` para caixas Nitro (verde neon), caixas TNT (vermelho alerta), frascos verdes/vermelhos, cristais (magenta), gemas, relíquias, fichas CTR, chaves, troféus, lanternas/jatos de chama (tremulação quente) e warpballs (ciano elétrico).
- **Auditoria de modelos secundários**: confirmado que os 6 animais/criaturas de pista (`armadillo`, `bear`, `plant`, `seal`, `spider`, `turtle`) já estão presentes e ativos em `assets_hd/atores/*.rcg` com iluminação por fase.
- **Prévias em vídeo atualizadas (25/25)** (`tools/menu/videos_pistas.py` → `assets_hd/videos/lvl00.rmj`..`lvl24.rmj`): todas as 18 pistas de corrida (401 quadros cada) e 7 arenas de batalha (420 quadros cada) regravadas em HD com o visual completo das Entregas 2 a 9 (corrigido caminho de build em `videos_pistas.py` para usar `source/build`).
- **Testes**: `ctest` 5/5 passaram; `tools/run_equivalence.sh` **5/5 cenários 100% idênticos quadro a quadro** (41.677 quadros); validação visual em jogo em *Tiger Temple* (`beakergreen` e `flamejet` emissivos), seleção do *N. Gin* (olho cibernético vermelho emissivo), *Hot Air Skyway*, *Tiny Arena* e grade das 25 prévias (`shots/entrega9/previas_grid.png`).

## 01/01 — Entrega 8: pórtico de largada HD PBR 2K e iluminação por fase nos atores dinâmicos
- **Pórtico de largada HD PBR (`startbanner.rcg`)** (`tools/atores/portico_largada.py`):
  - Reconstruído do zero preservando os 25 ossos clássicos (`startbanner.rcg.orig`): faixa de corrida xadrez/azul/vermelha com emblema `START` nítido, treliça metálica gunmetal com rebites, cabeceiras laterais e 4 refletores superiores com aros cromados e lentes iluminadas.
  - Texturas PBR 2K completas (`basecolor.jpg`, `normal.png`, `orm.jpg`) em `assets_hd/startbanner/textures/`.
- **Iluminação por fase em todos os atores `.rcg`** (`source/renaissance/ren_cage.c`):
  - Ligado `Ren_EnvLight_ForLevel(item->levelID)` no renderizador de gaiola para que pórticos, caixas, barris, tochas, chefes e pódio acompanhem a paleta solar/ambiente de cada pista.
  - Removido o `castlesign.rcg` corrompido (0 bytes) para evitar falha de carregamento em *Cortex Castle*.
- **Testes**: `ctest` 5/5 passaram (`0.37s`); inspeção visual da largada em *Crash Cove* (`shots/entrega8/portico_grid.png`).

## 31/12 — Entrega 7: 7 arenas de batalha, faíscas volumétricas de drift e rim-light/especular nos karts
- **As 7 arenas de batalha reconstruídas (`lvl18`..`lvl24`)** (`tools/cenario/arenas_batalha.py`):
  - *Skull Rock*, *Nitro Court*, *Parking Lot*, *Rocky Road*, *Lab Basement*, *Rampage Ruins* e *The North Bowl* com escultura estratificada watertight + AO (`esculpir.py`, preservando `cena.bin.orig`), horizonte 360° e montanhas/mesas temáticas nas 6 arenas a céu aberto e props 3D fora do perímetro de batalha.
- **VFX de drift e iluminação de kart** (`source/renaissance/ren_hd.c`):
  - Faíscas volumétricas HD nos pneus traseiros durante o powerslide (`Ren_Hd_DrawDriftSparks`), com intensidade e cor dinâmicas (dourado → laranja quente → azul-branco conforme reserva/turbo).
  - Brilho especular de verniz (*clearcoat*) e *rim-light* tingido pelo céu refinados para destacar a carroceria dos karts em pistas claras e túneis escuros.
- **Testes**: `ctest` 5/5 passaram; validação visual em jogo do drift ativo (`shots/entrega7/drift_grid.png`).

## 31/12 — Entregas 2 a 6: chefes, pódio clássico PBR, atmosfera global, 5 hubs da Aventura e 17 pistas
- **Correções e cenas de chefes/pódio (Entrega 2)**:
  - Lama de *Tiny Arena* (`ren_game.c`, `ren_hd.c`): corrigidos o afundamento do kart e o deslocamento da sombra na lama (`item->inMud` + trava visual de altura).
  - Zênite preto em *Parking Lot* (`MainFrame_RenderFrame.c`): `POLY_F4` do céu movido para dentro de `g_renSkyBegin..g_renSkyEnd`.
  - Fumaça do escapamento (`ren_game.c`, `Particle.c`): emissor recuado e intensidade suavizada para não estourar a traseira do kart.
  - Moças do pódio (`tawna1..4`, `ren_cage.c`): braços torcidos substituídos por IK hierárquica de 2 ossos.
  - Garagens dos chefes (`CS_Camera.c`, `ren_game.c`, `ren_cage.c`): Ripper Roo, Papu Papu, Komodo Joe (compensado pitch de `+61,6°`) e Pinstripe validados em jogo.
  - **Pódio clássico PBR** (`tools/atores/podio_classico.py`): pódio clássico de 3 pedestais octogonais reconstruído com texturas PBR 2K preservando o desenho original.
- **Atmosfera, iluminação e VFX globais (Entrega 3)**:
  - Paleta de iluminação por fase (`Ren_EnvLight_ForLevel`) + sonda local de cor da pista sob o kart (`driver->underDriver`).
  - Mapa de sombras global `1024×1024` com PCF (`ren_scene.c`, `ren_hd.c`).
  - Shader de água aprimorado (3 camadas de ondas, reflexo Fresnel, especular e espuma) e *turbo pads* com setas neon animadas (`native_renderer.c`).
  - Névoa atmosférica exponencial com atenuação por altura e *sun in-scattering* (`applyAtmos`) cobrindo as 30 fases (`s_renLevelFog[30]`).
  - Chama de turbo volumétrica HD em 3 cascas (`REN_ACTOR_FLAME` em `ren_hd.c` e `ren_game.c`).
  - Ferramenta reutilizável de escultura estratificada watertight e AO procedural (`tools/cenario/esculpir.py`, preservando `cena.bin.orig`).
- **Os 5 mundos da Aventura (Entregas 4 e 5)**:
  - `tools/cenario/hub_praia.py` (`lvl26` N. Sanity Beach) e `tools/cenario/hubs_aventura.py` (`lvl25` Gem Stone Valley, `lvl27` The Lost Ruins, `lvl28` Glacier Park, `lvl29` Citadel City): paredões esculpidos sem frestas, plano 360° até o horizonte, montanhas/ilhas temáticas e props 3D fora das rotas e portais.
- **As 17 pistas de corrida (Entrega 6)**:
  - `tools/cenario/pistas_corrida.py` (`lvl00`..`lvl17`, preservando `lvl03` Crash Cove): escultura watertight + AO em todas as 17 pistas, horizonte 360° com montanhas/mesas temáticas nas 11 pistas abertas e props 3D posicionados com folga rigorosa fora da pista.
- **Testes**: `ctest` 5/5 passaram; `tools/run_equivalence.sh` 5/5 cenários 100% idênticos quadro a quadro (41.677 quadros); inspeção visual em jogo das pistas, chefes, pódio, atmosfera e hubs.
- **Próximo passo (Entrega 7)**: reconstrução temática das 7 arenas de batalha (`lvl18`..`lvl24`), VFX de drift/pórticos e regravação das prévias em vídeo.

## 25/12 (tarde e noite) — 60 quadros, placar, itens e voz da Capivara
- **60 quadros por segundo** (`source/renaissance/ren_quadros.c`): quadros intermediários só no desenho; a simulação segue em 30.
  Há opção de 30 no menu de vídeo.
- **Placar HD** (`ren_hud.c`): corrida, batalha, itens, mapa, semáforo e última volta, também em tela dividida.
- **Itens, troféus e peças de cenário em 3D** (`tools/atores/itens.py`, `icones_itens.py`), portais da Aventura
  (`tools/cenario/portais.py`) e garagens dos chefes (`tools/atores/portao_chefe.py`, `chefes.py`).
- **Capivara Elétrica com voz própria** (`ren_voz.c`), torcida da Crash Cove (`ren_torcida.c`) e boca das máscaras nas falas
  (`tools/atores/boca.py`).
- **Testes**: clássico x HD idêntico nos 17 roteiros. Com 60 quadros, os cenários que terminaram também são idênticos;
  as duas corridas completas a 60 foram interrompidas antes do fim, sem diferença até ali.
- **Ainda em trabalho**: chefes nas cenas da garagem, moças do pódio, mapa da Aventura e as outras pistas.

## Versão ALPHA-2 (noite de 24/12) — `builds/CTR-Renaissance-ALPHA2-linux`
- **Pilotos**: Pinstripe, Papu, Roo, Joe, N. Tropy, Penta e Fake Crash em HD, com kart próprio (corrida, seleção, pódio, retratos).
- **O Capivara Elétrica** (`source/renaissance/ren_capivara.c`): 16º piloto da seleção, classe de aceleração. Liberado ao
  ganhar a chave do Ripper Roo (as cinco primeiras missões da Aventura); saves que já têm a chave também liberam. Só fora da
  Aventura, com um jogador. Usa um bit livre de `gameSave.progress.unlocks` (62).
- **Oxide**: na corrida (casco HD + Oxide HD), nave pequena e cabeças dos dois finais (`tools/atores/oxide_nave.py`).
- **Aku Aku e Uka Uka**: falando e como item de corrida; nave grande (`tools/atores/mascaras_nave.py`). No jogo, os modelos
  do item se chamam `akumouth` e `ukamouth`.
- **Garotas do pódio** (`garotas.py`), **tatu e planta carnívora** (`bichos.py`), **portas das garagens dos chefes**
  (`portas.py`) e **Crash dormindo com o kart na abertura** (`crash_dormindo.py`).
- `REN_CAGE_ACTORS` passou de 32 para 96. Conjuntos HD além dos 8 primeiros carregam só quando aparecem.
- **Testes**: equivalência clássico x HD idêntica nos 5 cenários. Volta 1920x1080: 16,3 ms em HD, igual ao código anterior;
  a medida está presa em 60 Hz, então só mostra que não ficou abaixo disso.
- **Ainda no modelo original** (sem GLB): urso, foca, aranha, tartaruga, objetos da Aventura e enfeites de pista;
  `oxidelose`, `oxidespeaker` e as formas cobertas da abertura também.

## Versão ALPHA (24/12) — `builds/CTR-Renaissance-ALPHA-linux`
- **Título**: "Crash Team Racer Renaissance" na janela, no lançador, no atalho, no LEIA-ME e na faixa do título.
- **Menu**: sair do jogo (com confirmação), A confirma e B cancela, logotipo e créditos da Capivara Elétrica. Em janela 4:3 o
  logotipo fica à direita, porque a faixa do título ocupa o canto esquerdo.
- **Abertura**: caixa, pilotos e Oxide em HD, no tempo da original; a tela de texto antiga não aparece mais no modo HD.
- **Colisão em Crash Cove**: `tools/cenario/colisao.py` recua o que passava da parede original; o que fica solto no caminho do
  kart ganha colisor (`colisores.txt`, 30), usado só quando a corrida começa em HD (`source/renaissance/ren_collide.c`).
  Nas outras pistas o relevo só afunda atrás da face original (`ladrilhos.py`), então nada avança sobre a pista.
- **Troca HD para clássico na janela**: a imagem podia congelar no último quadro HD se a troca caísse no meio de um quadro
  (teste de profundidade do cenário ligado). Corrigido em `NativeRenderer_PresentVRAMRect`. O modo sem janela não mostra esse defeito.
- **Gravação de vídeo**: `--ren-dump` grava também o som do misturador (`.s16`) e o tempo de cada quadro (`.idx`).

## Menus novos, título e abertura em HD, prévias das pistas (R07, 24/12)
- **Menus** (`source/renaissance/ren_ui.c`): principal, seleção de pista, pausa, opções, recordes e caixas de aviso no
  estilo da tela de seleção de personagens. Só o desenho muda; linhas, ordem e comandos são os do jogo. No modo clássico
  nada disso aparece.
- **Pausa em widescreen**: o jogo copiava a tela em ladrilhos 4:3; agora a foto da corrida é da janela inteira, desfocada.
- **Personagens das cenas** (`source/renaissance/ren_cage.c`): cada osso do modelo HD segue um grupo de vértices do modelo
  original, quadro a quadro, então a animação é a original. Um arquivo `assets_hd/atores/<modelo do jogo>.rcg` basta para
  trocar um modelo. Feitos: Oxide na nave (`tools/atores/oxide.py`, modelo do usuário), Crash e troféu do título
  (`tools/atores/titulo.py`; no topo do troféu vai o kart HD, como na miniatura do original).
  Os vértices de referência saem do próprio jogo com `REN_CAGEDUMP=<pasta>`.
- **Telas de abertura** (`tools/menu/telas_abertura.py`): os mesmos textos, com letras em alta definição.
- **Prévias das pistas** (`tools/menu/videos_pistas.py <pasta de trabalho> <níveis>`): 18 corridas e 7 arenas gravadas do
  próprio jogo em HD (`REN_RECORD_LEVEL=N` aponta o modo de demonstração para uma pista). Usadas na seleção e nos recordes.
  Quando uma pista mudar de visual, é preciso gravar a prévia dela de novo.

## Abertura, menus, retratos e modelos do jogo em HD (R05.20, 23/12)
- **Retratos**: os 8 pilotos com modelo HD aparecem na seleção, na classificação da corrida e nos demais menus com um
  retrato renderizado do próprio modelo (`tools/retratos.py`, Blender, em `assets_hd/retratos/`). Os outros 8
  (Pinstripe, Papu, Roo, Joe, N. Tropy, Penta, Fake Crash, Oxide) usam o desenho original ampliado, na mesma moldura.
- **Letras, números, armas, minimapas, partículas**: pacote de ícones (`assets_hd/icones/`, 267 imagens). Letras e mapas
  têm o contorno redesenhado liso; desenhos coloridos são ampliados; fumaça e brilho são só suavizados. Cada figura é
  reconhecida pelo conteúdo dos próprios pixels (`Ren_TexPack_LookupIcon`), não pela página.
- **Modelos que continuam os do jogo** (título com Crash e taça, letreiro CTR, caixas, fruta, armas, placas): a mesma
  malha, cores e animação, com as superfícies curvas arredondadas na hora de desenhar (`source/renaissance/ren_round.c`);
  quinas vivas e faces planas ficam retas, então a caixa continua caixa. `REN_NO_ROUND=1` desliga.
- **Profundidade dos modelos do jogo**: caixas e placas agora são escondidas pelo cenário HD que está na frente (antes
  apareciam através de paredões). O jogo amplia a matriz dos modelos próximos (x2, x4); isso é desfeito no cálculo.

## As 17 pistas reconstruídas em HD (R05.19–R05.20, 23/12)
- **Um método para todas** (`tools/cenario/ladrilhos.py`): cada bloco original vira malha HD com a **própria textura do
  jogo** ampliada (Real-ESRGAN, 512², com normal e rugosidade derivadas), grão fino, relevo atrás da face nas encostas
  naturais e a luz pintada pelo jogo, que dá o clima de cada pista. Grama 3D onde o ladrilho é pintado de verde.
  Substitui a receita de materiais genéricos (`--reconstruir`, R05.16–R05.17).
- Água, blocos translúcidos, animados e invisíveis continuam desenhados pelo jogo.
- **Nada inventado**: saíram as cápsulas, cestos, escuna e marcos (R05.13) e também o horizonte de ilhas de Crash Cove,
  picos de Blizzard Bluff e mesas de Hot Air Skyway. O fundo é o do jogo.
- Traçado, colisão e física não mudam. `REN_NO_SCENE=1` desliga o cenário HD.
- O espaço da pista é **+Y para cima**.

## Braços (R05.06, 23/12)
- Cotovelos para fora em todos os pilotos. Causa do defeito: o pulso era posto subtraindo o deslocamento da palma
  medido na pose de repouso (braços abertos para os lados), o que o jogava para dentro da pegada no volante. Agora o
  pulso fica atrás da palma na linha ombro→volante, o polo puxa para fora e a mão gira para a palma cair no aro.
- Conferido na seleção (8 pilotos), na corrida e com `REN_FORCE_LAYER=hit|spin|victory|defeat` (vitória com braços
  erguidos e abertos; giro e derrota com mãos no volante e cotovelos abertos).
- Ajuste fino sem recompilar: `REN_IK_POLE="fora,baixo,trás"` (padrão 1.0,0.30,0.15).

## Areia (R05.05)
- Grão de areia suave em duas escalas + ondulações leves (antes: blocos que pareciam pixels).

## Visual de Crash Cove (R05.04, 23/12)
- Shader de cenário com classes: céu com nuvens em movimento, água com ondas e brilhos, névoa de distância
  (calibrada para a profundidade real da pista, até ~16.000), detalhe fino por material (grama, areia, rocha) e luz
  direcional só nas paredes.
- Karts: cinzas do chassi e metal puxados para perto do preto (`kartDark`); partes pintadas mantêm a cor.
- Pós-processo: redução exata 2x2, nitidez adaptativa (CAS), brilho só nos pontos mais claros, contraste, vibração,
  tons quentes/frios, vinheta. Valores em `g_renLook` (`ren_game.c`); teste rápido com `REN_LOOK="glow=0.2,..."`.
- Pacote de texturas HD: `REN_TEXDUMP=<pasta>` extrai os retângulos usados; `tools/texpack/ampliar.py` amplia 4x
  com Real-ESRGAN (local, na placa) e grava `assets_hd/texturas/` + `indice.txt`. Fica fora do git porque é derivado
  dos dados do jogo de quem joga. Crash Cove: 626 imagens, 21 MB.
- Volta de avaliação: `tools/volta_crashcove.sh <pasta>` (8 capturas + folhas de contato).
- Equivalência clássico × HD: 5 cenários idênticos.

## Pilotos e karts (R04.01–R04.15)
| Checkpoint | Estado |
|---|---|
| R04.01 Inventário e preservação | Feito. Instalação original intocada; projeto isolado com git. |
| R04.02 Sincronização e validação dos GLBs | Feito. 16 de 16 hashes conferem com `MANIFEST_SHA256_R04.txt`. |
| R04.03 Renderizador modular | Feito (ver `ARQUITETURA_GRAFICA.md`). |
| R04.04 Importação GLB e materiais | Feito. |
| R04.05–R04.07 Crash + kart | Feito e validado em jogo (corrida, IA, tela dividida, seleção, garagem, pódio, fantasma). |
| R04.08–R04.14 Cortex, Tiny, Coco, N. Gin, Dingodile, Polar, Pura | Feitos: piloto + kart próprio em jogo, volta de homologação com simulação idêntica ao clássico. |
| R04.15 Validação geral | Feita nos limites descritos em `TESTES_REALIZADOS.md`; defeitos em `PROBLEMAS_CONHECIDOS.md`. |

Visual cartoon (pedido do produtor em 22/12): texturas recoloridas (`tools/cartoonize_texture.py`, arquivos
`*_basecolor_toon*.jpg`) e sombreamento cartoon, ligados por `cartoon = 1`. Aguardando avaliação dele.

Pacote jogável: `builds/CTR-Renaissance-R04-linux/` (sem imagem de disco nem saves).

Estado por modelo, com contagens reais: `INVENTARIO_MODELOS.json` (gerado por `tools/make_inventory.py`).

## Virada procedural (decisão de 22/12 à noite)
Tudo o que a camada HD mostra passa a ser **geometria gerada por código**; os GLBs viram referência. Estado:
- Núcleo procedural e medidor prontos (`source/renaissance/proc/ren_proc.h`, `tools/procview`). Conferido por imagem: palmeira
  e rocha costeira (primeira versão) ao lado do GLB.
- Em produção: geradores de 55 modelos de cenário/props/NPC e do kart (ver `PROXIMA_ETAPA.md`).
- **Ainda não está no jogo.** O jogo continua mostrando os 8 pilotos + 8 karts vindos de GLB até os substitutos
  procedurais serem integrados e aprovados.

## Motor
Funcionando: 8 conjuntos de piloto registrados, fallback por objeto, kart reserva, perfis gráficos,
interruptores HD, sombra projetada, massa suspensa do kart, pós-processamento, arnês de teste.

## Ambientes (R05) — apenas a base
- Feito: pós-processamento do quadro inteiro em HD (`hd_lighting`).
- Não feito: materiais, vegetação, água, céu, neblina, iluminação do cenário.
- Motivo técnico: o cenário é desenhado como primitivas 2D do PS1 sem profundidade. Para modernizá-lo de
  verdade é preciso um renderizador de cenário próprio, lendo os quadblocks do nível (posições 3D, cores de
  vértice, texturas na VRAM) e desenhando com profundidade real; e dar profundidade aproximada às primitivas
  clássicas restantes para manter a oclusão. O ponto de entrada é `game/RenderLevel/DrawLevel_Native*.c`.
  É o próximo trabalho grande, a começar por Crash Cove.

## NPCs (R06), efeitos (R07), menus e HUD (R08)
Não iniciados. Dependem em parte de substituição de texturas 2D (ainda inexistente) e, para NPCs específicos,
de modelos a pedir (ver `ASSETS_NECESSARIOS.md`).

## 25/12 — Corpo dos pilotos igual ao das animações originais
Os 16 conjuntos HD tocam as animações clássicas quadro a quadro (`source/renaissance/ren_pose.c`, arquivos `runtime/*.pose`,
feitos por `tools/atores/poses_originais/`). Substitui clipes próprios, molas e cinemática inversa na corrida, garagem e pódio.
`REN_NO_POSE=1` volta ao comportamento anterior; `REN_LOG_POSE=<arquivo>` grava as juntas. Tatu e sombrinhas do pódio refeitos.

## 26/12 — Kart da Capivara Elétrica: pneus
Pneus de trás sem a linha do corte nem as lascas (`tools/pneu_sem_emenda.py`: espelha a metade de fora no friso central) e borracha
fosca em vez de metálica (`tools/borracha_fosca.py`). Aplicado no kart da versão de teste; os modelos em si não vêm neste repositório.
