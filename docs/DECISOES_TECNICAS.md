# Decisões técnicas

| # | Decisão | Motivo |
|---|---|---|
| 1 | Extensão localizada sobre o renderizador PSX, não reescrita | O jogo é uma emulação de GPU 2D; reescrever arriscaria a simulação |
| 2 | Marcador na OT no lugar das primitivas da instância | Preserva a ordem de pintura do jogo sem buffer de profundidade global |
| 3 | Identificação por nome do modelo da instância | Funciona para jogador, IA, tela dividida, fantasma, pódio, menus |
| 4 | Conjunto piloto+kart só aparece completo e com `READY` | Nunca mostrar personagem invisível, parcial ou duplicado |
| 5 | Kart reserva compartilhado (`kart01`) | Piloto pronto antes do kart próprio não fica bloqueado |
| 6 | Texturas 2K por padrão, 4K só no perfil `ultra` | 16 conjuntos em 4K passariam de 4 GiB de vídeo; em 2K ≈ 1,1 GiB |
| 7 | Sombra = ator achatado no plano do kart, some no ar | Não há profundidade do cenário para um shadow map; a mancha clássica continua |
| 8 | Relógio de animação = tempo do jogo | Pausa, turbo de teste e replays ficam coerentes; nada depende do relógio real |
| 9 | Arnês de teste embutido (`--ren-script` etc.) com piloto automático que só gera botões | Testes reproduzíveis no jogo real sem tocar na simulação |
| 10 | Escala do piloto escolhida por personagem (`character_scale_applied`) | Proporções dos modelos fornecidos são muito diferentes entre si |
| 11 | Massa suspensa do kart (rolagem, mergulho, vibração) só na matriz de desenho | Efeito exclusivamente visual |
| 12 | Brilho (bloom) pela cadeia de mips do próprio quadro | Barato, sem alvos extras; intensidade baixa para não lavar o HUD |
| 13 | Tela de seleção: piloto sentado com as duas mãos no volante (clipe de aceno `present` desligado) | O aceno, somado ao IK das mãos e ao giro da plataforma, deixava os braços dobrados para o lado errado; o original também mostra o piloto ao volante |
| 14 | Paleta HD calibrada contra o modelo clássico (`tools/select_compare.sh` mede saturação e brilho lado a lado) | Pedido do produtor: brilho e saturação semelhantes aos modelos antigos |
| 15 | Fumaça do escapamento: deslocamento só no desenho (tabela por partícula), bocas medidas em cada kart (`tools/kart_exhaust.py` → `exhaust` no `rig.json`) | A partícula do jogo fica intacta (simulação idêntica); só o sprite vai para a boca do escapamento HD e é pintado na frente ou atrás do kart inteiro |
| 16 | Apresentação travada no vblank do monitor (`vsync = 1`, GLX_OML_sync_control), com volta automática ao relógio original | O relógio do PS1 dá 29,909 qps; num monitor de 60,00 Hz isso escorrega a cada ~5,4 s (um quadro fica 3 atualizações na tela) — as "travadas". Custo: o jogo corre 0,3% mais rápido em 60 Hz; `vsync = 0` restaura o ritmo original |
| 17 | **Tudo procedural** (decisão do produtor, 22/12): cada modelo da camada HD é construído por código (`source/renaissance/proc/`); os GLBs são só referência de forma e cor e não vão para o jogo. Vale para cenário, props, NPCs, karts e pilotos, inclusive os 8+8 já integrados | Pedido direto do dono do projeto. Consequências: cor por vértice (sem texturas), variação por semente, pacote sem malhas; os conjuntos GLB atuais ficam como comparação/fallback até cada substituto procedural ser aprovado por ele |
| 18 | Medidor `tools/procview` (rasterizador próprio, sem OpenGL): desenha gerador × GLB nas mesmas câmeras e dá IoU de silhueta e distância de cor | "Baseado no GLB" precisa ser verificável e repetível, inclusive por agentes em paralelo |
| 19 | Cenário HD como camada própria (`cena.bin` por pista) desenhada após o céu, com profundidade compartilhada; polígonos PSX testam sem escrever | Permite relevo, mar e props novos atrás e na frente da pista sem tocar na emissão do jogo |
| 20 | Esconder blocos originais pelo shader (vértices marcados → `hdLayer = -1` → `discard`), nunca deixando de emitir | A emissão faz parte do caminho do jogo; esconder só na GPU mantém Classic × HD idênticos |
| 21 | Objetos característicos do jogo (caixas, navio, emblema, totens) só são trocados por desenhos originais do projeto, com forma, cor e símbolo próprios | Não se remodelam desenhos protegidos da franquia; o modo clássico continua mostrando os originais |
| 22 | Blocos de objetos localizados pela textura (hash do pacote de texturas exportado por bloco) | Identificação reproduzível por pista, sem marcar à mão |


23. (23/12) A pista é reconstruída **sobre os próprios blocos** do jogo (mesma forma, mesmo lado visível, relevo só para trás), com materiais PBR próprios escolhidos pela textura original de cada bloco; os objetos característicos ficam os da cópia do jogo.
24. (23/12) Para esconder um bloco também nos pedaços que o jogo cria perto da câmera, a classe vem do bloco em desenho (`Ren_SetCurrentBlock`), não só da posição do vértice.
25. (23/12) As 17 pistas usam as **texturas do próprio jogo ampliadas**, com a luz pintada original, em vez de materiais genéricos (substitui a 23 nesse ponto): cada pista mantém a identidade e o método vale para todas.
26. (23/12) Nada de objetos nem horizontes inventados (revoga a 21): o que é do jogo é aprimorado a partir da cópia do jogador.
27. (23/12) Modelos do jogo sem substituto HD são arredondados na hora de desenhar (`ren_round.c`): curvas que dependem só da aresta, para não abrir frestas; o pacote de desenho do jogo não é alterado, a versão curva fica ao lado dele, achada pelo endereço.
28. (23/12) Figuras 2D (retratos, letras, armas) são reconhecidas pelo conteúdo dos próprios pixels, porque dividem a página de textura com ladrilhos que mudam a cada pista.
