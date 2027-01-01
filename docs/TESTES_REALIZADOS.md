# Testes realizados

## Entrega 10 (01/01)
- `ctest --test-dir build`: **5/5 passaram** (`0.38s`) após upgrade PBR triplanar de `trackTile()`, correção de `glFrontFace` em portas espelhadas, destaque HD nos slots de save da Aventura e blindagem de `GL_TEXTURE0`.
- Reconstrução estanque (zero frestas) executada nas **29 fases** (`lvl00`..`lvl29` exceto `lvl03`) com `esculpir.py` (ancoragem de bordas/T-junctions) e `hub_praia.py` enriquecido (82 props tropicais em `lvl26`).
- Validação visual em jogo (1280×720 HD): *N. Sanity Beach* (`shots/entrega10/hub26_after.png`, `hub26_drive.png`) comparada ao antes (`shots/debug_bugs/hub26.png`), confirmando paredão esquerdo 100% fechado sem frestas, rocha PBR triplanar nítida sem esticamento de UV e estrada com micro-grão e sombra projetada.

## Entrega 9 (01/01)
- `ctest --test-dir build`: **5/5 passaram** (`1.70s`) após adição do canal `uEmissive` em `ren_hd.c`, `ren_scene.c` e `ren_cage.c`.
- Equivalência Classic × HD (`tools/run_equivalence.sh`): **5/5 cenários 100% idênticos quadro a quadro** (41.677 quadros: `race_full_crash` 5182, `race_full_crash_adversario` 5206, `cup_probe` 21500, `vs2p_duas_voltas` 3743, `timetrial_ghost` 6046; zero divergência).
- Validação visual em jogo (1920×1080 / 1280×720 headless HD):
  - *Tiger Temple* (`shots/entrega9/tiger_temple/c6.png`, `folha_b.png`): frasco verde (`beakergreen`) com brilho emissivo verde neon e jatos de chama (`flamejet`) com brilho quente laranja/âmbar no túnel escuro, sem artefatos.
  - Seleção de personagens (`shots/entrega9/select/s4_ngin.png`): olho cibernético vermelho do N. Gin com brilho emissivo nítido preservando o sombreamento metálico do rosto.
  - *Hot Air Skyway* (`shots/entrega9/hot_air_skyway/folha_a.png`, `folha_b.png`) e *Tiny Arena* (`shots/entrega9/tiny_arena/folha_a.png`, `folha_b.png`): conferência geral de iluminação, névoa, lama e estabilidade visual sem regressões.
  - Prévias em vídeo HD (`assets_hd/videos/lvl00.rmj`..`lvl24.rmj`, grade em `shots/entrega9/previas_grid.png`): 25/25 regravadas (18 corridas com 401 quadros, 7 arenas com 420 quadros) e conferidas visualmente sem quadros corrompidos ou telas pretas.

## Entrega 8 (01/01)
- `ctest --test-dir build`: **5/5 passaram** (`0.37s`).
- Validação visual em jogo (1280×720 HD): largada em *Crash Cove* (`shots/entrega8/portico_grid.png`) confirmando o pórtico PBR 2K (`START`, treliça metálica, 4 refletores cromados, ondulação suave nos 25 ossos) e iluminação integrada ao ambiente da fase.

## Entrega 7 (31/12)
- `ctest --test-dir build`: **5/5 passaram** (`1.41s`).
- Validação visual em jogo (1280×720 HD): drift ativo em *Crash Cove* (`shots/entrega7/drift_grid.png`) confirmando faíscas volumétricas saindo dos dois pneus traseiros e realce especular/rim-light na carroceria do kart sem artefatos.
- Reconstrução das 7 arenas de batalha (`lvl18`..`lvl24`) executada com backup `.orig` em todas as fases.

## Entregas 2 a 6 (31/12)
- `ctest --test-dir build`: **5/5 passaram** (`ctr_native_version`, `ctr_visibility_raw_copy_regression`, `ctr_match_unit`, `ctr_particle_renderer_smoke`, `ctr_gte_gpl_shift_regression`).
- Equivalência Classic × HD (`tools/run_equivalence.sh`): **5/5 cenários 100% idênticos quadro a quadro** (41.677 quadros) após as alterações de motor, iluminação, sombras, névoa, turbo volumétrico e correções da Entrega 2.
- Validação visual em jogo (1280×720 / 1920×1080 headless HD):
  - **Chefes na garagem**: Ripper Roo, Papu Papu, Komodo Joe e Pinstripe conferidos com gatilho dedicado.
  - **Pódio clássico PBR e moças do pódio**: pedestais octogonais 2K PBR e braços com IK conferidos sem torção.
  - **Atmosfera global e VFX**: verificados em *Sewer Speedway*, *Mystery Caves*, *Cortex Castle*, *Turbo Track* e *N. Sanity Beach*.
  - **5 Hubs da Aventura** (`lvl25`..`lvl29`) e **17 Pistas de Corrida** (`lvl00`..`lvl17`, exceto `lvl03`): capturas conferidas em *Dingo Canyon*, *Mystery Caves*, *Sewer Speedway* e *Hot Air Skyway* (ajustado plano de nuvens de `lvl07` para `-8500` após inspeção).

## ALPHA (24/12)
- ctest 5/5. Equivalência clássico x HD idêntica nos 5 cenários (5182, 5206, 21500, 3743 e 6046 quadros), repetida depois da correção da troca
  de modo; depois dela só mudou a posição do logotipo no menu em 4:3.
- Kart lançado contra 181 objetos de Crash Cove: 4 acusam contato, todos raspões de até 20 unidades além da parede original (antes eram 10, com até 110).
- Som gravado da saída real com o pacote: do título à corrida. Troca de modo em janela: 4 fotos certas.
- Não feito: jogar as outras 17 pistas contra as paredes; desempenho não foi medido de novo.

## Cenário HD de Crash Cove (23/12, R05.11–R05.14)
- Equivalência Classic × HD (`tools/run_equivalence.sh`, 5 cenários) idêntica após cada etapa (R05.11, .12, .13, .14).
- Voltas de avaliação (`tools/volta_pista.sh … hd 0`), 8 capturas cada: mar sem buracos pretos, ilhas, escuna, marco de
  pedra e cápsulas no lugar certo; comparadas com a mesma volta sem cenário (`REN_NO_SCENE=1`).
- Pacote `builds/CTR-Renaissance-R04-linux` regenerado e executado sozinho (ROM ligada só durante o teste): cenário,
  escuna e cápsulas aparecem (antes o pacote não levava `assets_hd/cenarios`).
- Desempenho 1080p na Arc B570 (janela oculta, mesma GPU): clássico 1,7 ms; HD 6,3 ms (P99 10,2 ms).
- **Não feito**: janela visível com vsync e tela cheia reais; aprovação artística (é do produtor).

Todos no jogo real (executável do projeto, janela oculta, entradas roteirizadas pelo arnês). Data: 2026-12-22.

## Homologação individual (`tools/homologar.sh <id>`)
Uma volta completa em Crash Cove como jogador, com os outros pilotos como adversários, em HD e em CLASSIC
com as mesmas entradas. Evidências em `evidence/R04.15/<id>/` (vídeo 1920x1080, 11 capturas, folha, comparações).

| Piloto + kart próprio | Quadros comparados | Simulação Classic × HD |
|---|---|---|
| Crash | 2.829 | idêntica |
| Cortex | 2.853 | idêntica |
| Tiny Tiger | 3.187 | idêntica |
| Coco | 2.877 | idêntica |
| N. Gin | 2.829 | idêntica |
| Dingodile | 3.187 | idêntica |
| Polar | 2.891 | idêntica |
| Pura | 2.915 | idêntica |

"Idêntica" = o registro por quadro (posição, velocidade, ângulo, estado, volta, tempo, gerador aleatório de cada
piloto) é igual byte a byte nos dois modos.

Inspeção visual feita por mim: tela de seleção, grid e um quadro de corrida de cada piloto. Os vídeos não foram
assistidos por inteiro. A aprovação artística é do produtor.

## Equivalência geral (`tools/run_equivalence.sh`, 8 conjuntos HD instalados)
Resultado em `docs/equivalencia_R04.tsv`: corrida completa (5.182 quadros), corrida com Crash adversário (5.206),
Copa de 4 corridas (21.500), VS 2 jogadores (3.743), Time Trial com fantasma (6.046) — todos idênticos.
Esta rodada é anterior à correção de escala/orientação do pódio, que só mexe em desenho.

## Rodada de 22/12 à noite (braços, cor, fumaça, sincronia)
Depois das correções, tudo foi repetido: 8 homologações (mesmos números de quadros da tabela acima, todas idênticas ao
clássico) e os 5 cenários de `tools/run_equivalence.sh` (idênticos; `docs/equivalencia_R04.tsv`).
- Seleção: 8 pilotos vistos lado a lado com o clássico (`tools/select_compare.sh`); braços no volante.
- Cor: pico de brilho HD 80–99 (clássico 84–100); saturação HD 47–73 (clássico 69–80). N. Gin e Polar são os mais baixos.
- Fumaça: vista saindo das bocas do escapamento HD no grid e em corrida (Crash, Coco). Chama do turbo: vista só num
  adversário distante.
- Sincronia (`vsync = 1`): janela oculta, 1.176 quadros, todos com 2 atualizações de 60,006 Hz; pedido de troca chega
  ≈ 3 ms antes do vblank. Não vista em janela visível.

## Outras verificações em jogo
- Garagem da Aventura: Crash, Cortex e Tiny vistos em HD (piloto em pé + kart). Os outros cinco não foram vistos.
- Pódio da Copa: Tiny (1º), Crash e Cortex (derrota) vistos em HD após a correção. Demais pilotos não vistos.
- Tela dividida 2P, Crash como adversário, fantasma do Time Trial: vistos (Crash).
- Pacote `builds/CTR-Renaissance-R04-linux/`: executável do pacote rodou um roteiro e carregou os 8 conjuntos
  (com a imagem do disco ligada temporariamente por atalho, removido em seguida). O lançador por dois cliques
  em si não foi clicado numa sessão gráfica.

## Desempenho
`docs/DESEMPENHO.csv`. Em 1920x1080: HD 2,3–2,7 ms por quadro (P99 ≤ 4,5 ms), contra 1,4–1,5 ms no clássico;
bem abaixo de 16,67 ms. Memória de vídeo dos 8 conjuntos em 2K: 1.161 MiB; carga inicial ≈ 2,9 s.
Não medido: uso de CPU/GPU em %, 1% low, tempo de compilação de shaders, perfil `ultra` (4K), 4 jogadores.

## Não testado
Modo batalha, 3–4 jogadores, uso prolongado/vazamento após muitas corridas, alternância Tab repetida com os 8
conjuntos, áudio (não há verificação automática), outras pistas além de Crash Cove e das 4 da Copa.

## 23/12 — R05.04 visual de Crash Cove
- Quatro voltas de avaliação (`tools/volta_crashcove.sh`), comparadas lado a lado: nuvens, karts escuros, névoa,
  luz nas paredes, pacote de texturas, brilho reduzido nos faróis.
- `tools/run_equivalence.sh`: race_full_crash, race_full_crash_adversario, cup_probe, vs2p_duas_voltas,
  timetrial_ghost — todos idênticos. (Uma rodada anterior falhou só porque o /tmp encheu; repetida em disco.)

## 23/12 — R05.05 / R05.06
- Seleção dos 8 pilotos antes/depois (cotovelo da Polar: x 0,260 → 0,372, ombro em 0,309).
- Animações forçadas (vitória, batida, giro, derrota) na seleção; volta em Crash Cove com câmera de trás.
- Equivalência: 5 cenários idênticos após cada mudança.
- Pacote regenerado e testado (com a imagem do jogo ligada só durante o teste).

## 23/12 — R05.17
- Equivalência Clássico × HD: idêntica nos 5 cenários (corrida, adversário, copa, VS 2P, time trial com fantasma).
- Desempenho 1920x1080: Clássico 1,58 ms; HD 7,75 ms médio, P99 10,7 ms.
- Volta em Crash Cove (8 capturas): praia, encostas, deques e pontes reconstruídos.
- **Correção (R05.18):** essa rodada afirmou que não havia sobras da pista antiga; havia, nos pedaços recortados perto da câmera.
- Tela de abertura com o pacote de texturas refeito: faixa do logo correta.

## 23/12 — R05.20 (abertura, menus, retratos, modelos arredondados, 17 pistas)
- Equivalência Clássico × HD: idêntica nos 5 cenários (5.182, 5.206, 21.500, 3.743 e 6.046 quadros).
- Desempenho 1920x1080: HD 5,83 ms médio, P99 9,59 ms, pior quadro 29,1 ms; Clássico 2,01 ms.
- Vistas por mim em capturas: abertura, menus, seleção, lista de pistas e cerca de 27 s de cada uma das 17 pistas.
- Não visto: janela visível no monitor, voltas completas de todas as pistas, modo batalha, 3–4 jogadores.
- **2 jogadores (R05.21)**: descoberto que a pista sumia no HD em tela dividida (blocos escondidos, cenário só na
  câmera 1; defeito presente desde que os blocos passaram a ser escondidos). Corrigido: cada janela desenha o seu cenário;
  conferido lado a lado com o Clássico e equivalência repetida, idêntica. O mesmo código vale para 3 e 4 jogadores, não testados.

## 24/12 — R07 (menus, título, abertura, prévias)
- Equivalência Clássico × HD: idêntica nos 5 cenários (5.182, 5.206, 21.500, 3.743 e 6.046 quadros). ctest 5/5.
- Desempenho 1920x1080: Clássico 1,79 ms; HD 9,76 ms médio, P99 15,4 ms, pior quadro 40,6 ms (outros projetos rodando ao lado).
- Dentro do pacote, 1280x720 widescreen: corrida, pausa, volta da pausa e fim de corrida, em HD e Clássico. Pausa também em 21:9 e 4:3.
- Vistas em folha: prévias das 18 corridas e arenas 18–22 e 24. Não vista: prévia da arena 23 regravada.
- Não visto: telas de copa e aventura; som de ouvido; 3–4 jogadores.

## 25/12 — Poses originais
- Distância média HD x clássico, antes -> depois (unidades do modelo clássico): corrida ombro 27,2 -> 8,1, cotovelo 24,5 -> 10,2,
  mão 13,7 -> 10,8; pódio ombro 50,0 -> 0,0, cotovelo 62,1 -> 2,2, mão 70,8 -> 4,1, cabeça 39,8 -> 3,5; garagem ombro 49,3 -> 0,0,
  cotovelo 63,2 -> 3,6, mão 86,3 -> 3,8, cabeça 43,6 -> 3,8. O ombro é a âncora do ajuste em pé, por isso dá zero.
- Equivalência Clássico x HD: idêntica nos 5 cenários (5.182, 5.206, 3.743, 6.046 e 21.500 quadros).
- Desempenho 1080p, pares sem/com poses: 14,6/14,1 ms e 9,2/9,1 ms. A máquina estava em uso; os valores absolutos oscilam (até 17,4 ms).
