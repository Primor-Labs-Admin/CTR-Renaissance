# Arquitetura gráfica — CTR Renaissance

## O que existe no jogo original (CTR Native 0.1.0-beta.7.1)
- **Backend:** OpenGL 3.3 via SDL3, executável de 32 bits. O jogo não desenha 3D: ele emula a GPU do PS1.
  O código do jogo projeta os vértices (GTE emulado), monta primitivas 2D e as enfileira numa tabela de
  ordenação (OT). `platform/native_renderer.c` desenha essas primitivas num alvo do tamanho do PSX.
- **Profundidade:** não há buffer de profundidade; a oclusão é a ordem de pintura da OT.
- **Câmera/projeção:** matriz de vista e distância de projeção por jogador em `PushBuffer`; tela dividida =
  um `PushBuffer` e uma janela de recorte por jogador.
- **Instâncias:** `struct Instance` (matriz, escala, modelo, flags) + `InstDrawPerPlayer`; desenhadas por
  `RenderBucket_Execute`. Cenário: `game/RenderLevel/DrawLevel_Native*.c` (quadblocks → primitivas).

## Camada Renaissance (extensão localizada, sem reescrever o motor)
```
simulação (intocada) ──► estado visual lido (Instance, Driver, PushBuffer) ──► representação HD
                          ren_game.c (somente leitura)                           ren_hd.c
```
1. **Alvo HD:** só em modo HD o alvo principal passa a ter o tamanho da janela × SSAA, com profundidade.
   Em CLASSIC o alvo e todo o caminho de desenho são os originais.
2. **Substituição por instância:** `RenderBucket_Execute` chama `Ren_Game_TryReplaceInstance`. Se o nome do
   modelo está na tabela de regras (`s_renModelRules`) e o conjunto HD daquele piloto está completo, as
   primitivas clássicas da instância não são emitidas e, no lugar, entra na OT um pacote marcador (`0xB3`)
   na mesma posição. Assim o modelo HD é pintado na ordem certa em relação ao cenário e aos outros objetos.
3. **Desenho do ator HD:** ao encontrar o marcador, o renderizador chama `Ren_DrawMarker`: limpa uma faixa
   privada de profundidade, desenha a sombra projetada, o kart (peças rígidas) e o piloto (skinning, até 96
   juntas), com a câmera e o recorte do jogador correspondente.
4. **Identidade:** pelo modelo da instância (`crash`, `cortex`, `tiny`, `coco`, `ngin`, `dingo`, `polar`,
   `pura`, mais variantes `…dance`, `…lose`, `…select`, `selectkart…`), nunca pelo número do jogador.
5. **Fallback por objeto:** conjunto sem `READY`, arquivo ausente ou corrompido → aquele piloto fica clássico.
   Piloto sem kart próprio usa os buffers do `kart01` (sem duplicar memória).
6. **Animação:** clipe base `sit_idle` + camadas ponderadas por estado lido do jogo (curva, derrapagem, turbo,
   salto, queda, aterrissagem, impacto, giro, recuperação, vitória, derrota, apresentação), molas para cabeça,
   tronco e massa suspensa do kart, IK de dois ossos das mãos nas pegas do volante. Relógio = tempo do jogo.
7. **Materiais:** base color, normal, ORM (AO/rugosidade/metálico) e mapa FX (sheen/clearcoat); luz principal,
   preenchimento, ambiente hemisférico e céu procedural para reflexos.
8. **Pós-processamento (hd_lighting):** brilho suave pela cadeia de mips do quadro, contraste, vibração de
   cor, vinheta.
9. **Recursos:** modelos e texturas carregados uma vez (cache por conjunto), compartilhados por todas as
   instâncias e jogadores; 4 LODs por distância; liberados ao sair.

## Configuração (`renaissance.ini`)
`graphics = classic|hd`, `profile = low|medium|high|ultra|custom`, e interruptores independentes
`hd_characters`, `hd_karts`, `hd_environment`, `hd_npcs`, `hd_textures`, `hd_lighting`, `hd_shadows`,
`hd_particles`, `hd_interface`. Hoje têm efeito: `hd_characters`, `hd_karts`, `hd_shadows`, `hd_lighting`.
Os demais estão reservados para as etapas R05–R08 e ainda não mudam nada.
Como o modelo clássico funde piloto e kart, um piloto sentado só é HD com `hd_characters` e `hd_karts` ligados.

## Limites conhecidos da arquitetura
- O cenário continua sendo primitivas 2D do PS1 sem profundidade: neblina por distância, oclusão de ambiente
  e sombras sobre o cenário exigem um renderizador de cenário próprio (ver `STATUS_ATUAL.md`, Ambientes).
- Efeitos que realimentam o framebuffer (calor, reflexos) leem a VRAM na resolução do PSX.
